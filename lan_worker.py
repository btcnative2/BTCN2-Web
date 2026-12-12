"""Opt-in standalone SHA-256d LAN worker. No wallet, node RPC, or background install."""
import argparse,getpass,hashlib,http.client,ipaddress,json,ssl,sys,threading,time
from pathlib import Path
from cpu_v3 import target_from_bits,WorkerError
from parallel_sha import ParallelSHA,cpu_limit,check_threads
import struct

def call(cfg,token,path,body):
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT);ctx.check_hostname=False;ctx.verify_mode=ssl.CERT_NONE;ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    c=http.client.HTTPSConnection(cfg['host'],cfg['port'],timeout=10,context=ctx)
    try:
        c.connect()
        if hashlib.sha256(c.sock.getpeercert(binary_form=True)).hexdigest()!=cfg['cert_sha256'].lower():raise ValueError('TLS certificate fingerprint mismatch')
        c.request('POST',path,json.dumps(body),{'Content-Type':'application/json','X-Worker':cfg['worker'],'Authorization':'Bearer '+token})
        r=c.getresponse();raw=r.read(8193)
        if r.status==403:raise ValueError('Worker authorization refused')
        if r.status!=200 or len(raw)>8192:raise OSError('Coordinator rejected request')
        return json.loads(raw)['data']
    finally:c.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('config');p.add_argument('--duty',type=int,default=75);p.add_argument('--threads',type=int,default=1,help='CPU threads (1..%d)'%cpu_limit());p.add_argument('--interactive',action='store_true',help='Choose threads and duty before starting');a=p.parse_args()
    if a.interactive:
        try:
            a.threads=int(input('CPU threads (1..%d, default 1): '%cpu_limit()) or '1');a.duty=int(input('Duty (1..100, default 75): ') or '75')
        except (ValueError,EOFError):p.error('Enter numeric CPU settings')
    if not 1<=a.duty<=100:p.error('duty must be 1..100')
    try:check_threads(a.threads)
    except WorkerError as e:p.error(str(e))
    cfg=json.loads(Path(a.config).read_text('utf-8-sig'));ip=ipaddress.IPv4Address(cfg['host'])
    if not (ip.is_loopback or any(ip in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))):p.error('private LAN IPv4 required')
    token=getpass.getpass('Worker key (keep private): ');stop=threading.Event();print('Explicit LAN worker started. Ctrl+C to stop. %d SHA workers.'%a.threads)
    try:
        with ParallelSHA(a.threads) as engine:
            return work_loop(cfg,token,a,stop,engine)
    except KeyboardInterrupt:stop.set();print("\nWorker stopped.");return 0
    except (ValueError,WorkerError) as e:print(str(e));return 1

def work_loop(cfg,token,a,stop,engine):
    try:
        while True:
            try:
                j=call(cfg,token,'/work',{'threads':a.threads})
                if j is None:time.sleep(2);continue
                b=bytes.fromhex(j['header']);target=int(j['target'],16)
                if len(b)!=80 or target!=target_from_bits(struct.unpack_from('<I',b,72)[0]) or not 0<j['count']<=2**20:raise ValueError('Invalid job')
                start=time.monotonic();nonce,n=engine.scan(b,target,j['start'],j['count'],stop)
                elapsed=time.monotonic()-start
                print('Height %s | %d hashes | %.0f H/s'%(j['height'],n,n/max(elapsed,.001)),flush=True)
                result=call(cfg,token,'/report',{'job':j['job'],'lease':j['lease'],'attempts':n,'nonce':nonce});print(result,flush=True)
                time.sleep(elapsed*(100/a.duty-1))
            except (OSError,http.client.HTTPException):print('Connection lost; retrying in 5 seconds.',flush=True);time.sleep(5)
    except KeyboardInterrupt:print('\nWorker stopped.');return 0
    except ValueError as e:print(str(e));return 1
if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    sys.exit(main())
