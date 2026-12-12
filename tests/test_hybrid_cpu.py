import hashlib, struct, threading, time, unittest
from pathlib import Path
from unittest.mock import Mock, patch
import hybrid_cpu as h
from cpu_v3 import WorkerError
from parallel_sha import cpu_limit
from mining_agent import Agent, MiningError

def raw(tip,marker=1):
    return struct.pack('<I',1)+bytes.fromhex(tip)[::-1]+bytes([marker])*32+struct.pack('<III',100,0x207fffff,0)+b'\x01'

def result(tip,cursor,marker=1):
    return dict(status='work_ready',height=18924,ticket_version=3,block_hex=raw(tip,marker).hex(),rx_attempts=1,rx_tickets_found=1,next_rx_nonce=cursor+1)

class HybridTests(unittest.TestCase):
    def test_budget(self):
        with patch('hybrid_cpu.check_threads',lambda n:n):
            self.assertEqual(h.allocation(6,5,True),(6,5,True))
            self.assertEqual(h.allocation(1,1),(1,1,False))
            for t,r,a in [(6,6,False),(6,0,False),(61,33,False),(6,True,False),(6,1,'true')]:
                with self.assertRaises(WorkerError):h.allocation(t,r,a)
    def test_auto(self):
        self.assertEqual(h.recommend(6,3,.35,0),4)
        self.assertEqual(h.recommend(6,3,.01,.95),2)
        self.assertEqual(h.recommend(6,3,.10,.9),3)
        self.assertEqual(h.recommend(2,1,1,0),1)
        self.assertEqual(h.recommend(6,5,1,0),5)
    def test_auto_shortage_applies_allocation(self):
        class Clock:
            now=0
            def monotonic(self):
                self.now+=1
                return self.now
        tip='ab'*32;stop=threading.Event();applied=[]
        def rpc(method,*args):
            if method=='getbestblockhash':return tip
            if method=='dnacapacitymine':
                time.sleep(.01)
                return dict(status='budget_exhausted',rx_attempts=32,rx_tickets_found=0,next_rx_nonce=args[3]+32)
            raise AssertionError(method)
        def auto(expected,rx):
            applied.append(rx);stop.set()
        with patch.object(h,'time',Clock()):
            h.run(rpc,lambda:dict(bestblockhash=tip,blocks=18923),'test',stop,lambda **_:None,lambda _:None,lambda:(4,1,True),auto,lambda *_:None)
        self.assertEqual(applied,[2])
    def test_auto_surplus_applies_allocation(self):
        class Clock:
            now=0
            def monotonic(self):
                self.now+=1
                return self.now
        tip='ab'*32;stop=threading.Event();applied=[];issued=[0];scans=[0]
        def rpc(method,*args):
            if method=='getbestblockhash':return tip
            if method=='dnacapacitymine':
                issued[0]+=1
                return result(tip,args[3],issued[0])
            raise AssertionError(method)
        class Engine:
            def __init__(self,n):pass
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def scan(self,block,target,pos,count,st):
                scans[0]+=1
                if scans[0]>100:stop.set()
                time.sleep(.01)
                return None,count
        def auto(expected,rx):
            applied.append(rx);stop.set()
        with patch.object(h,'time',Clock()),patch.object(h,'ParallelSHA',Engine):
            h.run(rpc,lambda:dict(bestblockhash=tip,blocks=18923),'test',stop,lambda **_:None,lambda _:None,lambda:(4,3,True),auto,lambda *_:None)
        self.assertEqual(applied,[2])
    def test_fetch_counters_and_tip(self):
        t='ab'*32;rpc=Mock(return_value=result(t,10));n,a,k,rate,work=h.fetch(rpc,'test',t,18924,10,3)
        self.assertEqual((n,a,k),(11,1,1));rpc.assert_called_once_with('dnacapacitymine','test',32,1,10,True,3)
        rpc.return_value=result('cd'*32,10)
        with self.assertRaises(WorkerError):h.fetch(rpc,'test',t,18924,10,3)
        rpc.return_value=result(t,11)
        with self.assertRaises(WorkerError):h.fetch(rpc,'test',t,18924,10,3)
    def test_single_thread_submit(self):
        t='ab'*32;stop=threading.Event();sub=[];calls=[]
        def rpc(method,*args):
            if method=='getbestblockhash':return t
            if method=='dnacapacitymine':calls.append(args);return result(t,args[3])
            if method=='submitblock':sub.append(bytes.fromhex(args[0]));return None
            if method=='getblockhash':return hashlib.sha256(hashlib.sha256(sub[0][:80]).digest()).digest()[::-1].hex()
            raise AssertionError(method)
        def update(**d):
            if d.get('blocks'):stop.set()
        h.run(rpc,lambda:dict(bestblockhash=t,blocks=18923),'test',stop,update,lambda _:None,lambda:(1,1,False),lambda *_:None,lambda *_:None)
        self.assertEqual(len(calls),1);self.assertEqual(len(sub),1);self.assertEqual(sub[0][:76],raw(t)[:76]);self.assertEqual(sub[0][80:],raw(t)[80:])
    @unittest.skipUnless(cpu_limit()>=3,'requires 3 CPU workers')
    def test_parallel_prefetch_and_live_resize(self):
        t='ab'*32;stop=threading.Event();request=[(3,1,False)];prefetch=threading.Event();release=threading.Event();calls=[];applied=[];scans=[]
        def rpc(method,*args):
            if method=='getbestblockhash':return t
            if method=='dnacapacitymine':
                calls.append(args[-1]);i=len(calls)
                if i==2:prefetch.set();release.wait(2)
                return result(t,args[3],i)
            raise AssertionError(method)
        class Engine:
            def __init__(self,n):self.n=n
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def scan(self,b,target,pos,count,st):
                scans.append((self.n,pos))
                if len(scans)==1:
                    self_outer.assertTrue(prefetch.wait(2));request[0]=(3,2,False);release.set()
                else:stop.set()
                return None,count
        self_outer=self
        with patch.object(h,'ParallelSHA',Engine):
            h.run(rpc,lambda:dict(bestblockhash=t,blocks=18923),'test',stop,lambda **_:None,lambda _:None,lambda:request[0],lambda *_:None,lambda a,m,s:applied.append(a) if s=='applied' else None)
        self.assertEqual(applied,[(3,1,False),(3,2,False)]);self.assertEqual(scans,[(2,0),(1,65536)]);self.assertEqual(calls[:2],[1,1])
    def test_reorg_same_height_discards_old_work(self):
        a='ab'*32;b='cd'*32;tip=[a];stop=threading.Event();scans=[];submitted=[]
        def rpc(method,*args):
            if method=='getbestblockhash':return tip[0]
            if method=='dnacapacitymine':return result(tip[0],args[3])
            if method=='submitblock':submitted.append(bytes.fromhex(args[0]));return None
            if method=='getblockhash':return hashlib.sha256(hashlib.sha256(submitted[0][:80]).digest()).digest()[::-1].hex()
            raise AssertionError(method)
        class Engine:
            def __init__(self,n):pass
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def scan(self,block,target,pos,count,st):
                parent=block[4:36][::-1].hex();scans.append((parent,pos))
                if parent==a:tip[0]=b
                # Candidate target is deliberately easy. Fake solution suffices for submit guard.
                return 0,1
        def update(**d):
            if d.get('blocks'):stop.set()
        with patch.object(h,'ParallelSHA',Engine):
            h.run(rpc,lambda:dict(bestblockhash=tip[0],blocks=18923),'test',stop,update,lambda _:None,lambda:(1,1,False),lambda *_:None,lambda *_:None)
        self.assertEqual(scans,[(a,0),(b,0)]);self.assertEqual(len(submitted),1);self.assertEqual(submitted[0][4:36][::-1].hex(),b)
    def test_rebalance_guard(self):
        a=Agent(Mock(),Path('/missing'),19431);a.enable()
        with self.assertRaises(MiningError):a.rebalance(1,1,False)
        a.mode='cpu';a.hybrid_requested=(1,1,False)
        with patch.object(a,'_running',return_value=True):
            a.rebalance(1,1,True);self.assertEqual(a.hybrid_requested,(1,1,True))
            a.stopping=True
            with self.assertRaises(MiningError):a.rebalance(1,1,False)
if __name__=='__main__':unittest.main()
