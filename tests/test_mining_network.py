import unittest,tempfile,sys
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mining_network import Publisher,payload,reports
import server
TIP='a'*64;ID='02'+'1'*64;OTHER='03'+'2'*64
CHAIN={'blocks':18923,'bestblockhash':TIP}
def report(node=ID,stamp=100,age=0,**kw):return dict(node_id=node,name='Miner 1',mode='hybrid',running=True,height=18924,parent=TIP,rx_hps=2,sha_hps=1000,timestamp=stamp,age=age,**kw)
class Tests(unittest.TestCase):
 def test_dedup_stale_and_tip(self):
  r=report(stamp=101);r['parent']='b'*64
  s=reports({'node_id':ID,'reports':[report(),r,report(OTHER,age=90)]},TIP)
  self.assertEqual(len(s),2);self.assertEqual(s[0]['chain_status'],'different tip');self.assertTrue(s[0]['local']);self.assertEqual(s[1]['status'],'stale')
 def test_expiry_bad_id(self):
  self.assertEqual(reports({'reports':[report('invalid'),report(age=180)]},TIP),[])
 def test_unknown_rate(self):
  r=report();r['sha_hps']=-1
  self.assertIsNone(reports({'reports':[r]},TIP)[0]['sha_hps'])
 def test_hybrid(self):
  self.assertEqual(payload({'running':True,'mode':'cpu','hybrid_effective':(4,1,False),'stats':{'rx_hps':2.1,'sha_hps':100}},CHAIN,'Mine'),['Mine','hybrid',True,18924,TIP,2,100])
 def test_lan_no_double_count(self):
  a={'running':True,'mode':'distributed','stats':{'sha_hps':5000},'workers':[{'online':True,'sha_hps_reported':200},{'online':True,'sha_hps_reported':300},{'online':False,'sha_hps_reported':999}]}
  self.assertEqual(payload(a,CHAIN,'Mine')[-1],500)
 def test_asic_no_double_count(self):
  a={'running':True,'mode':'asic_multi','stats':{'sha_hps':5000},'asic_devices':[{'online':True,'share_hps':500},{'online':False,'share_hps':999}]}
  self.assertEqual(payload(a,CHAIN,'Mine')[-1],500)
  a['mode']='asic';self.assertEqual(payload(a,CHAIN,'Mine')[-2:],[-1,-1])
 def test_settings_and_heartbeat(self):
  import threading,json
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'config.json';path.write_text(json.dumps({'enabled':False,'name':'Miner A'}))
   agent=Mock();agent.lock=threading.RLock();agent.status.return_value={'running':True,'mode':'cpu','stats':{'sha_hps':5}}
   def call(m,*a):
    if m=='getblockchaininfo':return CHAIN
    if m=='setminingheartbeat':return {'node_id':ID,'reports':[dict(node_id=ID,name=a[0],mode=a[1],running=a[2],height=a[3],parent=a[4],rx_hps=a[5],sha_hps=a[6],timestamp=100,age=0)]}
    raise AssertionError(m)
   rpc=Mock(side_effect=call);p=Publisher(rpc,lambda:agent,path)
   self.assertTrue(p.settings['enabled']);p.tick();self.assertTrue(p.last[2]);self.assertEqual(rpc.call_count,2);p.tick();self.assertEqual(rpc.call_count,3)
   with self.assertRaises(ValueError):p.configure({'enabled':False,'name':'Miner A'})
   p.configure({'name':'Miner B'});p.tick();self.assertEqual(p.last[0],'Miner B')
   agent.status.return_value={'running':False};p.tick();self.assertFalse(p.last[2]);self.assertEqual(p.last[-2:],[0,0]);n=rpc.call_count;p.tick();self.assertEqual(rpc.call_count,n)
   self.assertTrue(Publisher(rpc,lambda:agent,path).settings['enabled'])
 def test_invalid_name(self):
  with self.assertRaises(ValueError):Publisher.validate({'enabled':True,'name':'<script>'})
 def test_old_core_public(self):
  def rpc(m,*a):
   if m=='getpeerinfo':return []
   if m=='getnetworkinfo':return {'connections':0}
   if m=='getminingnetwork':raise server.RPCError(-32601)
   if m=='getblockchaininfo':return CHAIN
   raise AssertionError(m)
  with patch.object(server,'rpc',side_effect=rpc):
   x=server.network_activity(True);self.assertFalse(x['relay_supported']);self.assertEqual(x['reports'],[]);self.assertIsNone(x['local']);self.assertNotIn('settings',x)
 def test_public_no_local_flag(self):
  def rpc(m,*a):return {'getpeerinfo':[],'getnetworkinfo':{'connections':1},'getminingnetwork':{'node_id':ID,'reports':[report()]},'getblockchaininfo':CHAIN}[m]
  with patch.object(server,'rpc',side_effect=rpc):
   x=server.network_activity(True);self.assertTrue(x['relay_supported']);self.assertNotIn('local',x['reports'][0]);self.assertNotIn('node_id',x);self.assertNotIn('settings',x)
if __name__=='__main__':unittest.main()
