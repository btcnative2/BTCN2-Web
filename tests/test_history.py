import unittest,sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server as s
import gateway as g

def h(i):return f'{i+1:064x}'
def block(i):
 return {'hash':h(i),'height':i,'time':123,'nTx':1,'size':123,'weight':492,'previousblockhash':h(i-1) if i else None,'tx':[{'vin':[{'coinbase':'00'}],'vout':[{'value':50,'scriptPubKey':{'address':'btn21example'}},{'value':0,'scriptPubKey':{'type':'nulldata'}}]}]}
class HistoryTests(unittest.TestCase):
 def setUp(self):s.SUMMARY_CACHE.clear()
 def tearDown(self):s.SUMMARY_CACHE.clear()
 def rpc(self,m,*a):
  if m=='getblock':return block(int(a[0],16)-1)
  if m=='getblockhash':return h(a[0])
  if m=='getblockchaininfo':return {'chain':'main'}
  raise AssertionError(m)
 def test_payout(self):
  b=block(2);o=b['tx'][0]['vout'];o.extend([{'value':2,'scriptPubKey':{'addresses':['second']}},{'value':1,'scriptPubKey':{'type':'pubkey'}},{'value':3,'scriptPubKey':{'address':'second'}}]);self.assertEqual(s.block_payout(b),{'addresses':['btn21example','second'],'positive_outputs':4,'unaddressed_outputs':1})
 def test_missing_coinbase(self):self.assertIsNone(s.block_payout({'tx':['abc']})['positive_outputs'])
 def test_page_and_genesis(self):
  with patch.object(s,'rpc',side_effect=self.rpc):
   p=s.block_history(h(10));self.assertEqual([x['height'] for x in p['blocks']],list(range(9,1,-1)));self.assertTrue(p['has_more']);self.assertNotIn('tx',p['blocks'][0]);q=s.block_history(h(2));self.assertEqual([x['height'] for x in q['blocks']],[1,0]);self.assertFalse(q['has_more']);self.assertEqual(s.block_history(h(0))['blocks'],[])
 def test_reorg_during_page(self):
  n=0
  def rpc(m,*a):
   nonlocal n
   if m=='getblockhash':
    n+=1
    if n==2:return 'f'*64
   return self.rpc(m,*a)
  with patch.object(s,'rpc',side_effect=rpc),self.assertRaises(s.RPCError) as e:s.block_history(h(10))
  self.assertEqual(e.exception.code,'history_reorg')
 def test_cache_and_cursor(self):
  with patch.object(s,'rpc',side_effect=self.rpc) as rpc:
   s.block_summary(h(1));s.block_summary(h(1));self.assertEqual(rpc.call_count,1)
   with self.assertRaises(ValueError):s.block_history('oops')
 def test_public_gateway(self):
  with patch.object(s,'rpc',side_effect=self.rpc):self.assertEqual(g.query('/api/block-history?q='+h(2),'a'*64)['blocks'][-1]['height'],0)
