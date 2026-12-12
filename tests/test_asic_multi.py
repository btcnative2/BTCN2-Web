import asyncio, hashlib, json, struct, tempfile, threading, time, unittest
from pathlib import Path
from unittest.mock import Mock, patch
from asic_multi import Bridge, Job, Monitor, axe_fields, sha, MASK, lan_ip
from mining_history import Index
import mining_agent as m

TIP='12'*32
# Synthetic block: easy target, non-witness coinbase, one tx. Not a real valid Core block.
def ticket(n=1):
    stamp=int(time.time());cb=struct.pack('<I',2)+b'\x01'+bytes(32)+b'\xff'*4+b'\x0d\x01\x01\x0a'+bytes(10)+b'\xff'*4+b'\x01'+struct.pack('<Q',n)+b'\x01\x51'+bytes(4)
    header=struct.pack('<I',0x20000000)+bytes.fromhex(TIP)[::-1]+sha(cb)+struct.pack('<III',stamp,0x207fffff,0)
    return {'status':'work_ready','ticket_version':3,'height':18925,'coinbase_hex':cb.hex(),'txids':[sha(cb)[::-1].hex()],'block_hex':(header+b'\x01'+cb).hex()}

class JobTests(unittest.TestCase):
    def test_rolling_and_pow(self):
        j=Job(ticket(),TIP,18925,64);n=j.notify()['params'];self.assertEqual(bytes.fromhex(n[2]+'00'*10+n[3]),j.cb)
        solved=None
        for i in range(100):
            try:solved=j.solve(['worker',j.id,'1234',f'{j.anchor:08x}',f'{i:08x}','00002000'],MASK)
            except ValueError:continue
            if solved:break
        self.assertIsNotNone(solved);self.assertEqual(solved[j.raw_offset:j.raw_offset+2],b'\x12\x34');self.assertEqual(solved[4:36],j.header[4:36]);self.assertEqual(int.from_bytes(solved[:4],'little'),0x20002000);self.assertLessEqual(int.from_bytes(sha(solved[:80]),'little'),j.target)
        with self.assertRaises(ValueError):j.solve(['worker',j.id,'1234',f'{j.anchor:08x}',f'{i:08x}','00002000'],MASK)
        with self.assertRaises(ValueError):j.solve(['worker',j.id,'1234',f'{j.anchor+16:08x}','00000000'],MASK)
        with self.assertRaises(ValueError):j.solve(['worker',j.id,'1234',f'{j.anchor:08x}','00000000','00000001'],MASK)
    def test_merkle_invalid(self):
        d=ticket();d['txids']=['00'*32]
        with self.assertRaises(ValueError):Job(d,TIP,18925,64)
    def test_monitor(self):
        a=Monitor();a.add('a','one','127.0.0.1','test');self.assertIsNone(a.snapshot()[0]['share_hps']);a.share('a',2);a.share('a');r=a.snapshot()[0];self.assertGreater(r['share_hps'],0);self.assertEqual((r['accepted'],r['rejected']),(1,1));a.change('a',online=False);self.assertIsNone(a.snapshot()[0]['share_hps'])
    def test_axe_fields(self):
        a=axe_fields({'hashRate':1250.5,'power':18.3,'temp':51,'fanrpm':4000,'deviceModel':'Gamma'});self.assertEqual(a['device_hps'],1250500000000);self.assertEqual(a['power_w'],18.3);self.assertEqual(a['model'],'Gamma');self.assertIsNone(axe_fields({'power':'unknown'})['power_w']);self.assertIsNone(axe_fields({'power':float('nan')})['power_w'])
        with self.assertRaises(ValueError):lan_ip('8.8.8.8')
    def test_history_worker(self):
        with tempfile.TemporaryDirectory() as t:
            i=Index(Path(t)/'history.sqlite',Mock());i.record(TIP,'asic_multi','asic-01');self.assertEqual(i.attribution(TIP)['worker'],'asic-01');self.assertIsNone(Index(i.path,Mock(),True).attribution(TIP))
    def test_single_character_password(self):
        with tempfile.TemporaryDirectory() as t:
            cookie=Path(t)/'.cookie';cookie.touch();agent=m.Agent(Mock(),cookie,19431);agent.enable()
            with patch.object(agent,'readiness',side_effect=m.MiningError('ready sentinel')):
                with self.assertRaisesRegex(m.MiningError,'ready sentinel'):agent.start('btn21q'+'a'*35,'x')
                with self.assertRaisesRegex(m.MiningError,'1–80'):agent.start('btn21q'+'a'*35,'')

class WireTests(unittest.IsolatedAsyncioTestCase):
    async def test_two_workers_and_block(self):
        import socket
        stop=threading.Event();counter=0;confirmed=None;records=[]
        def ready():return {'bestblockhash':TIP,'blocks':18924}
        def rpc(method,*p):
            nonlocal counter,confirmed
            if method=='dnacapacitymine':
                counter+=1;d=ticket(counter);d.update(rx_attempts=1,next_rx_nonce=p[3]+1,rx_tickets_found=1);return d
            if method=='submitblock':confirmed=sha(bytes.fromhex(p[0])[:80])[::-1].hex();return None
            if method=='getblockhash':return confirmed
            raise AssertionError(method)
        b=Bridge(rpc,ready,'test','x','127.0.0.1',stop,lambda **k:None,lambda s:None,lambda bh,n:records.append((bh,n)),difficulty=64,max_devices=2)
        sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen();sock.setblocking(False);port=sock.getsockname()[1];task=asyncio.create_task(b.run(sock));await asyncio.sleep(.05)
        async def conn(name,pw):
            r,w=await asyncio.open_connection('127.0.0.1',port)
            async def call(i,m,p):
                w.write((json.dumps({'id':i,'method':m,'params':p})+'\n').encode());await w.drain()
                while True:
                    a=json.loads(await asyncio.wait_for(r.readline(),3))
                    if a.get('id')==i:return a
            self.assertTrue((await call(1,'mining.subscribe',['simulator']))['result']);reply=await call(2,'mining.authorize',[name,pw]);return r,w,call,reply
        writers=[]
        try:
            r,w,c,a=await conn('bad','bad');writers.append(w);self.assertFalse(a['result'])
            r1,w1,c1,a1=await conn('asic-01','x');writers.append(w1);self.assertTrue(a1['result'])
            r2,w2,c2,a2=await conn('asic-02','x');writers.append(w2);self.assertTrue(a2['result'])
            r3,w3,c3,a3=await conn('asic-03','x');writers.append(w3);self.assertFalse(a3['result'])
            async def job(r):
                while True:
                    a=json.loads(await asyncio.wait_for(r.readline(),3))
                    if a.get('method')=='mining.notify':return a['params']
            j1,j2=await asyncio.gather(job(r1),job(r2));self.assertNotEqual(j1[0],j2[0]);self.assertNotEqual(j1[3],j2[3]);self.assertEqual(len([d for d in b.monitor.snapshot() if d['online']]),2);self.assertTrue(all(d['ticket_capacity']['jobs_delivered']==1 for d in b.monitor.snapshot() if d['online']))
            self.assertFalse((await c1(3,'mining.submit',['asic-02',j1[0],'0000',j1[7],'00000000']))['result'])
            for n in range(100):
                a=await c1(4+n,'mining.submit',['asic-01',j1[0],'0000',j1[7],f'{n:08x}'])
                if a['result']:break
            self.assertTrue(a['result']);self.assertEqual(records,[(confirmed,'asic-01')]);self.assertEqual(b.monitor.snapshot()[0]['blocks'],1)
        finally:
            for w in writers:w.close()
            stop.set();await asyncio.wait_for(task,12)
        self.assertFalse(any(d['online'] for d in b.monitor.snapshot()))
