import tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from mining_network import Publisher,PublicationError,FAILURE_GRACE
from mining_agent import Agent,MiningError
TIP='a'*64; ID='02'+'1'*64; CHAIN={'blocks':18923,'bestblockhash':TIP}
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.agent=Mock();self.agent.lock=threading.RLock();self.agent.status.return_value={'running':True,'mode':'cpu','stats':{'rx_hps':2,'sha_hps':100}}
  self.rpc=Mock(side_effect=self.call);self.p=Publisher(self.rpc,lambda:self.agent,Path(self.tmp.name)/'network.json');self.p.thread=Mock();self.p.thread.is_alive.return_value=True
 def call(self,m,*a):
  if m=='getblockchaininfo':return CHAIN
  if m=='getminingnetwork':return {'managed_publication_policy':1,'node_id':ID,'reports':[]}
  if m=='setminingheartbeat':return {'node_id':ID,'reports':[dict(node_id=ID,name=a[0],mode=a[1],running=a[2],height=a[3],parent=a[4],rx_hps=a[5],sha_hps=a[6],timestamp=100,age=0)]}
  raise AssertionError(m)
 def test_preflight_then_active(self):
  self.p.prepare(CHAIN);self.assertFalse(self.p.last[2]);self.p.tick();self.assertTrue(self.p.status()['publishing']);self.assertTrue(self.p.last[2])
 def test_old_core_refused(self):
  self.rpc.side_effect=lambda *a:{'reports':[]}
  with self.assertRaisesRegex(PublicationError,'Update Core'):self.p.prepare(CHAIN)
 def test_missing_local_report_refused(self):
  self.rpc.side_effect=lambda m,*a:self.call(m,*a) if m=='getminingnetwork' else {'node_id':ID,'reports':[]}
  with self.assertRaisesRegex(PublicationError,'did not confirm'):self.p.prepare(CHAIN)
 def test_thread_missing_refused(self):
  self.p.thread=None
  with self.assertRaises(PublicationError):self.p.prepare(CHAIN)
 def test_failure_grace_then_stop(self):
  self.p.prepare(CHAIN);self.p.tick();self.rpc.side_effect=OSError('test');self.p.tick();self.agent.stop.assert_not_called();self.p.last_good=time.monotonic()-FAILURE_GRACE-1;self.p.tick();self.agent.stop.assert_called_once()
 def test_recovery_clears_error(self):
  self.p.prepare(CHAIN);self.p.tick();self.rpc.side_effect=OSError('test');self.p.tick();self.assertFalse(self.p.status()['publishing']);self.rpc.side_effect=self.call;self.p.tick();self.assertTrue(self.p.status()['publishing']);self.agent.stop.assert_not_called()
 def test_idle_stop_once(self):
  self.p.prepare(CHAIN);self.p.tick();self.agent.status.return_value={'running':False};self.p.tick();self.assertFalse(self.p.last[2]);count=self.rpc.call_count;self.p.tick();self.assertEqual(count,self.rpc.call_count)
 def test_agent_guard_blocks_every_mode_before_worker(self):
  guard=Mock(side_effect=PublicationError('required'));agent=Agent(Mock(),Path('cookie'),19431,publication_guard=guard);agent.enable()
  with patch.object(agent,'readiness',return_value=CHAIN):
   for mode in ('cpu','asic','asic_multi','distributed'):
    with self.assertRaisesRegex(MiningError,'required'):agent.start('a'*25,'password',mode)
    self.assertFalse(agent._running())
  self.assertEqual(guard.call_count,4)
 def test_no_disable(self):
  with self.assertRaises(ValueError):self.p.configure({'enabled':False,'name':'Test'})
  self.assertTrue(self.p.configure({'name':'Test'})['required'])
if __name__=='__main__':unittest.main()
