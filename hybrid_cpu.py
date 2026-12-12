"""Opt-in adaptive CPU mining, bounded prefetch and immutable ticket work.
No consensus changes. Core RPC must advertise rx_threads. Allocation applies at safe boundaries.
"""
import hashlib, struct, secrets, time
from concurrent.futures import ThreadPoolExecutor
from cpu_v3 import candidate, WorkerError
from parallel_sha import ParallelSHA, check_threads

MAX_RX=32

def allocation(total,rx,auto=False):
    check_threads(total)
    if type(rx) is not int or type(auto) is not bool or not (1<=rx<=min(MAX_RX,max(1,total-1))):
        raise WorkerError('Invalid RandomX allocation (1..32, leave one SHA thread).')
    return total,rx,auto

def recommend(total,rx,wait_fraction,ready_fraction):
    if total<3:return rx
    if wait_fraction>.20:return min(rx+1,total-1,MAX_RX)
    if wait_fraction<.05 and ready_fraction>.80:return max(1,rx-1)
    return rx

def fetch(rpc,address,tip,height,cursor,rx):
    t=time.monotonic(); result=rpc('dnacapacitymine',address,32,1,cursor,True,rx)
    elapsed=max(time.monotonic()-t,.001)
    a=result.get('rx_attempts'); n=result.get('next_rx_nonce'); k=result.get('rx_tickets_found')
    if type(a)!=int or not 0<a<=32 or type(n)!=int or n!=cursor+a or type(k)!=int or k not in (0,1):raise WorkerError('Invalid RX counters')
    if result.get('status')=='budget_exhausted' and k==0:work=None
    elif k==1:work=candidate(result,tip,height)
    else:raise WorkerError('Unexpected RX status')
    return n,a,k,a/elapsed,work

def run(rpc,ready,address,stop,update,log,get_alloc,apply_auto,report):
    cursor=secrets.randbelow((1<<63)-1000000); seen=set(); work=None; spare=None; active_tip=None; pos=0; future=None; source_tip=None; engine=None; effective=None
    window=time.monotonic(); wait_time=ready_time=sha_time=0.; rx_rate=0.; last_check=0.; tip=None;height=None
    with ThreadPoolExecutor(max_workers=1) as producer:
        try:
            while not stop.is_set():
                now=time.monotonic(); requested=get_alloc()
                current_tip=rpc('getbestblockhash')
                if current_tip!=tip or now-last_check>=10:
                    info=ready();tip=info['bestblockhash'];height=info['blocks']+1;last_check=now
                if active_tip!=tip:
                    work=None;spare=None;pos=0;active_tip=tip
                # A running RPC cannot be resized/cancelled safely. Finish its bounded batch first.
                if future is not None and (future.done() or requested!=effective or work is None):
                    t=time.monotonic(); waited=not future.done() and work is None
                    try:
                        cursor,a,k,rx_rate,new=future.result()
                    except Exception:
                        if stop.is_set():break
                        if rpc('getbestblockhash')==source_tip:raise
                        new=None; a=k=0;rx_rate=0.;cursor=secrets.randbelow((1<<63)-1000000)
                    if waited:wait_time+=time.monotonic()-t
                    update(rx_attempts=a,tickets=k,rx_hps=rx_rate)
                    future=None
                    if source_tip==rpc('getbestblockhash')==tip and new is not None:
                        identity=new[0][:76]
                        if identity in seen:raise WorkerError('Duplicate candidate; refusing repeated SHA range')
                        if len(seen)>=100000:raise WorkerError('Session candidate limit; restart manually')
                        seen.add(identity)
                        # Hold only one spare candidate; do not discard unfinished active work.
                        spare=new
                    else:spare=None
                if stop.is_set():break
                if requested!=effective and future is None:
                    if engine is not None:engine.__exit__(None,None,None)
                    total,rx,auto=requested; engine=ParallelSHA(max(1,total-rx));engine.__enter__();effective=requested
                    report(effective,{},'applied');window=time.monotonic();wait_time=ready_time=sha_time=0.
                total,rx,auto=effective
                if work is None and spare is not None:
                    if spare[0][4:36][::-1].hex()==tip:work=spare;pos=0
                    spare=None
                if future is None and spare is None and (work is None or total>1):
                    if cursor>(1<<63)-33:raise WorkerError("RX cursor limit; restart manually")
                    source_tip=tip;future=producer.submit(fetch,rpc,address,tip,height,cursor,rx)
                if work is None:
                    update(sha_hps=0);report(effective,None,'waiting_ticket')
                    if time.monotonic()-window>=60:
                        measured=wait_time+sha_time
                        wf=wait_time/measured if measured else 0;rf=ready_time/sha_time if sha_time else 0
                        advice=recommend(total,rx,wf,rf);report(effective,{'wait_pct':round(wf*100,1),'prefetch_pct':round(rf*100,1),'recommended_rx':advice},'waiting_ticket')
                        if auto and advice!=rx:apply_auto(effective,advice)
                        window=time.monotonic();wait_time=ready_time=sha_time=0.
                    continue
                report(effective,None,'mining')
                block,target=work;t=time.monotonic();count=min(65536,2**32-pos)
                nonce,n=engine.scan(block,target,pos,count,stop);dt=max(time.monotonic()-t,.001);sha_time+=dt
                if spare is not None:ready_time+=dt
                update(sha_attempts=n,sha_hps=n/dt);pos+=count
                if stop.is_set():break
                if nonce is not None:
                    ready()
                    if stop.is_set() or rpc('getbestblockhash')!=tip:work=None;continue
                    solved=block[:76]+struct.pack('<I',nonce)+block[80:]
                    h=hashlib.sha256(hashlib.sha256(solved[:80]).digest()).digest()[::-1].hex()
                    reply=rpc('submitblock',solved.hex())
                    if reply is not None:update(rejected=1);log('Core rejected candidate.')
                    elif rpc('getblockhash',height)==h:update(blocks=1);log('Block accepted on local active chain: '+h)
                    else:log('Submitted; active-chain inclusion not confirmed.')
                    work=None;pos=0
                elif pos>=2**32:work=None;pos=0
                duration=time.monotonic()-window
                if duration>=60:
                    measured=wait_time+sha_time
                    wf=wait_time/measured if measured else 0;rf=ready_time/sha_time if sha_time else 0
                    advice=recommend(total,rx,wf,rf);report(effective,{'wait_pct':round(wf*100,1),'prefetch_pct':round(rf*100,1),'recommended_rx':advice},'mining')
                    if auto and advice!=rx:apply_auto(effective,advice)
                    window=time.monotonic();wait_time=ready_time=sha_time=0.
        finally:
            if engine is not None:engine.__exit__(None,None,None)
            # Executor waits for any outstanding RPC; no automatic retry of ambiguous submissions.
