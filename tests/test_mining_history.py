import tempfile,unittest,time
from pathlib import Path
from unittest.mock import patch
from mining_history import Index,payout,GENESIS
import server

def h(i,branch=0):return GENESIS if not i else f'{i+1000*branch:064x}'
class Chain:
 def __init__(self):self.tip=4;self.fork=False
 def hash(self,i):return h(i,1 if self.fork and i>=3 else 0)
 def rpc(self,m,*a):
  if m=='getblockchaininfo':return {'chain':'main','blocks':self.tip,'bestblockhash':self.hash(self.tip)}
  if m=='getblockhash':return self.hash(a[0])
  if m=='getblock':
   i=next(i for i in range(self.tip+1) if self.hash(i)==a[0]);return {'height':i,'hash':a[0],'previousblockhash':self.hash(i-1) if i else None,'time':int(time.time()),'tx':[{'vin':[{'coinbase':'00'}],'vout':[{'value':50,'scriptPubKey':{'address':'address-A' if i%2 else 'address-B'}}]}]}
  raise AssertionError(m)
class IndexTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'test.sqlite3';self.chain=Chain();self.index=Index(self.path,self.chain.rpc)
 def tearDown(self):self.tmp.cleanup()
 def test_index_and_restart(self):
  self.index.step(2);self.assertEqual(self.index.query(start=False)['coverage']['indexed'],2)
  new=Index(self.path,self.chain.rpc);new.step(8);d=new.query(start=False);self.assertEqual(d['coverage']['indexed'],5);self.assertEqual(d['coverage']['oldest'],0);self.assertEqual(d['leaderboard'][0]['blocks'],3)
  self.assertEqual(new.query(recipient='address-A',start=False)['profile']['blocks'],2)
 def test_reorg(self):
  self.index.step(8);self.index.record(h(4),'cpu');self.chain.fork=True;self.index.step(8);d=self.index.query(start=False);self.assertEqual(d['coverage']['indexed'],5);self.assertEqual(d['rows'][0]['hash'],h(4,1));self.assertEqual(d['local_blocks'],0)
 def test_local_identity_and_profile(self):
  self.index.record(h(4),'distributed');self.index.step(8);identity=self.index.miner_id();new=Index(self.path,self.chain.rpc);self.assertEqual(new.miner_id(),identity);self.assertEqual(new.attribution(h(4))['mode'],'distributed');d=new.query(recipient=identity,start=False);self.assertEqual(d['profile']['blocks'],1);self.assertEqual(d['rows'][0]['miner']['miner_id'],identity)
 def test_public_no_identity(self):
  self.index.record(h(4),'cpu');self.index.step(8);pub=Index(self.path,self.chain.rpc,True);self.assertIsNone(pub.attribution(h(4)));self.assertEqual(pub.query(start=False)['local_blocks'],0);self.assertTrue(all(r['miner'] is None for r in pub.query(start=False)['rows']))
 def test_payout_multi(self):
  b=self.chain.rpc('getblock',h(4),2);b['tx'][0]['vout'].append({'value':1.23456789,'scriptPubKey':{'address':'second'}});key,out,total=payout(b);self.assertEqual(key,'multiple');self.assertEqual(total,5123456789);self.assertEqual(len(out),2)
 def test_peer_redaction(self):
  peer={'id':2,'addr':'secret','network':'onion','synced_blocks':4,'inbound':True}
  with patch.object(server,'rpc',return_value=[peer]),patch.object(server,'safe',return_value={'connections':1}),patch.object(server,'history_index',return_value=self.index):
   data=server.network_activity();self.assertNotIn('addr',data['peers'][0]);self.assertEqual(data['peers'][0]['mining'],'unknown');self.assertIsNone(server.network_activity(True)['local'])
 def test_acceptance_hook(self):
  from mining_agent import Agent
  a=Agent(self.chain.rpc,self.path,19431,on_mined=self.index.record);a.mode='cpu';a._log('Block accepted on local active chain: '+h(3));self.assertEqual(self.index.attribution(h(3))['mode'],'cpu');a._log('Submitted; active-chain inclusion not confirmed.');self.assertIsNone(self.index.attribution(h(2)))
 def test_invalid_filter(self):
  with self.assertRaises(ValueError):self.index.query('bad',start=False)
  with self.assertRaises(ValueError):self.index.query(offset=-1,start=False)
