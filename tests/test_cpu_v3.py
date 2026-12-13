import sys,unittest,threading,struct,hashlib,tempfile,time
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cpu_v3 as c, mining_agent as m
class CPU(unittest.TestCase):
 def test_bitcoin_genesis_vector(self):
  header=bytes.fromhex('01000000'+'00'*32+'3ba3edfd7a7b12b27ac72c3e67768f617fc81bc3888a51323a9fb8aa4b1e5e4a'+'29ab5f49'+'ffff001d'+'1dac2b7c')
  nonce=struct.unpack_from('<I',header,76)[0]
  self.assertEqual(c.scan(header+b'\x01',c.target_from_bits(0x1d00ffff),nonce,1,threading.Event()),(nonce,1))
  self.assertEqual(hashlib.sha256(hashlib.sha256(header).digest()).digest()[::-1].hex(),'000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f')
 def test_candidate_and_stop(self):
  tip='ab'*32;raw=struct.pack('<I',1)+bytes.fromhex(tip)[::-1]+bytes(32)+struct.pack('<III',100,0x207fffff,0)+b'\x01'
  result={'status':'work_ready','height':18924,'ticket_version':3,'block_hex':raw.hex()}
  self.assertEqual(c.candidate(result,tip,18924)[0],raw)
  with self.assertRaises(c.WorkerError):c.candidate(result,'cd'*32,18924)
  with self.assertRaises(c.WorkerError):c.target_from_bits(0x1d80ffff)
  stop=threading.Event();stop.set();self.assertEqual(c.scan(raw,1,0,100,stop),(None,0))
 def test_fake_rpc_roundtrip(self):
  stop=threading.Event();tip='ab'*32;raw=struct.pack('<I',1)+bytes.fromhex(tip)[::-1]+bytes(32)+struct.pack('<III',100,0x207fffff,0)+b'\x01';submitted=[];events=[]
  def rpc(method,*args):
   if method=='dnacapacitymine':
    self.assertIs(args[4],True);return dict(status='work_ready',height=18924,ticket_version=3,block_hex=raw.hex(),rx_attempts=1,rx_tickets_found=1,next_rx_nonce=args[3]+1)
   if method=='getbestblockhash':return tip
   if method=='submitblock':
    solved=bytes.fromhex(args[0]);self.assertEqual(solved[:76],raw[:76]);self.assertEqual(solved[80:],raw[80:]);submitted.append(solved);return None
   if method=='getblockhash':return hashlib.sha256(hashlib.sha256(submitted[0][:80]).digest()).digest()[::-1].hex()
  def update(**d):
   events.append(d)
   if d.get('blocks'):stop.set()
  c.run(rpc,lambda:dict(bestblockhash=tip,blocks=18923),'test',stop,update,lambda _:None)
  self.assertEqual(len(submitted),1);self.assertTrue(any(x.get('blocks')==1 for x in events))
 def test_stalled_readiness(self):
  with tempfile.TemporaryDirectory() as t:
   cookie=Path(t)/'.cookie';cookie.touch();info=dict(chain='main',blocks=18923,headers=18923,bestblockhash=c.STALL_TIP,initialblockdownload=True,randomx_background_height=18923,randomx_background_remaining=0,capacity_ticket_version_next=3,warnings=[],time=int(time.time())-90000)
   net=dict(connections=2,warnings=[])
   a=m.Agent(lambda method,*args: {'getblockchaininfo':info,'getnetworkinfo':net,'getblockhash':c.GENESIS,'validateaddress':{'isvalid':True}}[method],cookie,19431)
   with self.assertRaises(m.MiningError):a.readiness('test')
   self.assertEqual(a.readiness('test',True),info)
   for field,bad in [('bestblockhash','a'*64),('randomx_background_remaining',1),('headers',18924),('warnings',['bad']),('time',int(time.time()))]:
    old=info[field];info[field]=bad
    with self.assertRaises(m.MiningError):a.readiness('test',True)
    info[field]=old
   info.update(randomx_background_height=0,randomx_background_remaining=18923,randomx_background_required=False)
   self.assertEqual(a.readiness('test',True),info)
   with self.assertRaises(m.MiningError):a.readiness('test',False)
   for flag in (True,None,0,'false'):
    info['randomx_background_required']=flag
    with self.assertRaisesRegex(m.MiningError,'audit'):a.readiness('test',True)
   info['randomx_background_required']=False
   net['warnings']=['bad']
   with self.assertRaises(m.MiningError):a.readiness('test',True)
if __name__=='__main__':unittest.main()
