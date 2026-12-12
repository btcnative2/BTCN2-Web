import hashlib,struct,threading,time,unittest
from unittest.mock import patch
from parallel_sha import ParallelSHA, ranges, cpu_limit, check_threads
from cpu_v3 import WorkerError, target_from_bits, run
from distributed import Coordinator, DistributedError

class ParallelTests(unittest.TestCase):
 def test_partition(self):
  for n in (1,2,3,7,61):
   for start,count in ((0,0),(100,3),(0,262144),(2**32-100,100)):
    a=list(ranges(start,count,n));self.assertEqual(sum(c for _,c in a),count)
    if a:
     self.assertEqual(a[0][0],start);self.assertEqual(a[-1][0]+a[-1][1],start+count)
     self.assertTrue(all(x+c==y for (x,c),(y,_) in zip(a,a[1:])))
  with self.assertRaises(WorkerError):list(ranges(2**32-1,2,2))
 def test_validation(self):
  self.assertEqual(check_threads(1),1)
  for n in (0,-1,True,'2',cpu_limit()+1):
   with self.assertRaises(WorkerError):check_threads(n)
 @unittest.skipUnless(cpu_limit()>=2,'Need two CPU workers')
 def test_parallel_scan_real(self):
  stop=threading.Event();header=bytes(80)
  with ParallelSHA(2) as engine:
   self.assertEqual(engine.scan(header,1,0,200000,stop),(None,200000))
   self.assertEqual(len(engine.pool._processes),2)
   n,c=engine.scan(header,2**256-1,3000,200,stop)
   self.assertEqual(n,3000);self.assertEqual(c,2)
   stop.set();self.assertEqual(engine.scan(header,1,0,100,stop),(None,0))
 @unittest.skipUnless(cpu_limit()>=2,'Need two CPU workers')
 def test_parallel_rpc_roundtrip(self):
  stop=threading.Event();tip='ab'*32;raw=struct.pack('<I',1)+bytes.fromhex(tip)[::-1]+bytes(32)+struct.pack('<III',100,0x207fffff,0)+b'\x01';submitted=[];updates=[]
  def rpc(method,*args):
   if method=='dnacapacitymine':return dict(status='work_ready',height=18924,ticket_version=3,block_hex=raw.hex(),rx_attempts=1,rx_tickets_found=1,next_rx_nonce=args[3]+1)
   if method=='getbestblockhash':return tip
   if method=='submitblock':
    b=bytes.fromhex(args[0]);self.assertEqual(b[:76],raw[:76]);self.assertEqual(b[80:],raw[80:]);self.assertLessEqual(int.from_bytes(hashlib.sha256(hashlib.sha256(b[:80]).digest()).digest(),'little'),target_from_bits(0x207fffff));submitted.append(b);return None
   if method=='getblockhash':return hashlib.sha256(hashlib.sha256(submitted[0][:80]).digest()).digest()[::-1].hex()
  def update(**d):
   updates.append(d)
   if d.get('blocks'):stop.set()
  run(rpc,lambda:dict(bestblockhash=tip,blocks=18923),'test',stop,update,lambda _:None,threads=2)
  self.assertEqual(len(submitted),1);self.assertTrue(any(d.get('blocks')==1 for d in updates))
 def test_lan_parallel_result(self):
  c=Coordinator({'A':'x'});c.install(bytes(81),2**256-1,'0'*64,18924);j=c.get('A')
  d=dict(job=j['job'],lease=j['lease'],attempts=2,nonce=j['start']+100)
  self.assertEqual(c.report('A',d),'solution_received');self.assertEqual(c.state()[0],100)
 def test_lan_reject_zero_attempts(self):
  c=Coordinator({'A':'x'});c.install(bytes(81),2**256-1,'0'*64,18924);j=c.get('A')
  with self.assertRaises(DistributedError):c.report('A',dict(job=j['job'],lease=j['lease'],attempts=0,nonce=j['start']))
