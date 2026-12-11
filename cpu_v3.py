"""Experimental CPU SHA256d worker for Core-exported V3 candidates.
Only the 32-bit header nonce changes. Core creates/verifies tickets and submits blocks.
No keys, descriptors, consensus changes, or simulated statistics.
"""
import hashlib, struct, secrets, time

GENESIS='0000004cba78c3e592e47b5d9b2dc974f39e943f9ff1896cd962271c2593effb'
STALL_TIP='0000000000f6ec2cfd4658a2c6473245168fe1b7ffcfeb06b4a36356a106d4ef'
class WorkerError(Exception): pass

def target_from_bits(bits):
    exp=bits>>24; mant=bits&0x007fffff
    if bits&0x00800000 or not mant or not 1<=exp<=34: raise WorkerError('Invalid compact target')
    target=mant << (8*(exp-3)) if exp>=3 else mant >> (8*(3-exp))
    if not 0<target<1<<256: raise WorkerError('Invalid target range')
    return target

def candidate(result,tip,height):
    if result.get('status')!='work_ready' or result.get('ticket_version')!=3 or result.get('height')!=height:
        raise WorkerError('Unexpected V3 candidate')
    raw=result.get('block_hex')
    if not isinstance(raw,str) or not 162<=len(raw)<=8_000_000: raise WorkerError('Invalid block size')
    try: block=bytes.fromhex(raw)
    except ValueError: raise WorkerError('Invalid block encoding')
    if len(block)<81 or block[4:36][::-1].hex()!=tip: raise WorkerError('Candidate parent changed')
    return block,target_from_bits(struct.unpack_from('<I',block,72)[0])

def scan(block,target,start,count,stop):
    """Return (nonce or None, actual attempts), preserving every other byte."""
    if not 0<=start<=2**32 or not 0<=count<=2**32-start: raise WorkerError('Nonce range out of bounds')
    header=bytearray(block[:80]); attempts=0
    for nonce in range(start,start+count):
        if attempts%256==0 and stop.is_set(): break
        struct.pack_into('<I',header,76,nonce)
        digest=hashlib.sha256(hashlib.sha256(header).digest()).digest(); attempts+=1
        if int.from_bytes(digest,'little')<=target: return nonce,attempts
    return None,attempts

def run(rpc,ready,address,stop,update,log,threads=1):
    from parallel_sha import ParallelSHA
    with ParallelSHA(threads) as engine:
        _run(rpc,ready,address,stop,update,log,engine)

def _run(rpc,ready,address,stop,update,log,engine):
    # Bounded batches; fresh randomized RX start on each session; no reuse of
    # exported SHA nonce ranges within a session. Fixed time/version/extranonce.
    cursor=secrets.randbelow((1<<63)-1000000); seen=set()
    while not stop.is_set():
        info=ready(); tip=info['bestblockhash']; height=info['blocks']+1
        update(sha_hps=0)
        t=time.monotonic(); result=rpc('dnacapacitymine',address,32,1,cursor,True)
        elapsed=max(time.monotonic()-t,0.001)
        attempts=result.get('rx_attempts'); nxt=result.get('next_rx_nonce'); tickets=result.get('rx_tickets_found')
        if type(attempts)!=int or not 0<=attempts<=32 or type(nxt)!=int or not cursor<=nxt<=cursor+32 or type(tickets)!=int or not 0<=tickets<=1 or nxt!=cursor+attempts: raise WorkerError('Invalid RandomX counters')
        if not attempts: raise WorkerError('RandomX returned no work')
        cursor=nxt
        update(rx_attempts=attempts,rx_hps=attempts/elapsed,tickets=tickets)
        if stop.is_set(): break
        if result.get('status')=='budget_exhausted': continue
        block,target=candidate(result,tip,height)
        identity=block[:76]
        if identity in seen: raise WorkerError('Duplicate candidate; refusing repeated SHA range')
        if len(seen)>=100000: raise WorkerError('Session candidate limit; restart manually')
        seen.add(identity); log('V3 ticket received for height %d.'%height)
        if rpc('getbestblockhash')!=tip: continue
        # Check tip between small batches; no claims about rolling the full V3 space.
        last_ready=time.monotonic()
        for start in range(0,2**32,262144):
            if stop.is_set(): break
            if rpc('getbestblockhash')!=tip: break
            if time.monotonic()-last_ready>=10:
                ready(); last_ready=time.monotonic()
            t=time.monotonic(); nonce,n=engine.scan(block,target,start,min(262144,2**32-start),stop)
            update(sha_attempts=n,sha_hps=n/max(time.monotonic()-t,0.001))
            if nonce is None: continue
            if stop.is_set(): break
            ready()
            if stop.is_set() or rpc('getbestblockhash')!=tip: break
            if stop.is_set(): break
            solved=block[:76]+struct.pack('<I',nonce)+block[80:]
            blockhash=hashlib.sha256(hashlib.sha256(solved[:80]).digest()).digest()[::-1].hex()
            # Never retry an ambiguous submit automatically. A null result is
            # not enough to assert active-chain inclusion.
            reply=rpc('submitblock',solved.hex())
            if reply is not None: log('Core rejected or did not accept candidate.'); update(rejected=1); break
            if rpc('getblockhash',height)==blockhash:
                update(blocks=1); log('Block accepted on local active chain: '+blockhash)
            else: log('Submitted; active-chain inclusion not confirmed.')
            break
