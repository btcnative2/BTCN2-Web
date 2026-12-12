"""Opt-in LAN SHA-256d coordinator; Core owns RandomX and block validation.
Ranges never reassigned within a candidate. Worker telemetry is self-reported.
"""
import hashlib,hmac,ipaddress,json,re,secrets,ssl,struct,threading,time
from pathlib import Path
from http.server import HTTPServer,BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from cpu_v3 import candidate,WorkerError
from asic_multi import Coverage

CHUNK=2**20
LIMIT=2**32
LEASE=180
MAX_WORKERS=64
HEX64=re.compile(r'[0-9a-f]{64}')
NAME=re.compile(r'[A-Za-z0-9_-]{1,32}')
class DistributedError(Exception): pass

def load_config(path):
    try:
        c=json.loads(Path(path).read_text('utf-8-sig')); ip=ipaddress.IPv4Address(c['listen'])
        if not (ip.is_loopback or any(ip in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))):raise ValueError()
        workers=c['workers'];port=c.get('port',3334)
        if type(port)!=int or not 1024<=port<=65535 or not isinstance(workers,dict) or not 1<=len(workers)<=MAX_WORKERS:raise ValueError()
        if any(not NAME.fullmatch(k) or not isinstance(v,str) or not HEX64.fullmatch(v) for k,v in workers.items()) or len(set(workers.values()))!=len(workers):raise ValueError()
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2
        cert=Path(c['cert']);key=Path(c['key'])
        if not cert.is_absolute() or not key.is_absolute():raise ValueError()
        ctx.load_cert_chain(str(cert),str(key))
        return str(ip),port,workers,ctx
    except (OSError,ValueError,KeyError,TypeError,ssl.SSLError):raise DistributedError('Invalid distributed.json; configure private LAN IP, TLS certificate and worker keys.')

class Coordinator:
    def __init__(self,workers):
        self.lock=threading.RLock();self.workers=workers;self.job=None;self.cursor=0;self.leases={};self.solution=None;self.last={};self.seen=set();self.closed=False;self.coverage=Coverage(time.monotonic())
    def activity(self,state):
        with self.lock:self.coverage.set(state,time.monotonic(),float('inf') if state=='job' else None)
    def capacity(self):
        with self.lock:return self.coverage.snapshot(time.monotonic())
    def authorize(self,name,token):
        return name in self.workers and isinstance(token,str) and hmac.compare_digest(self.workers[name],hashlib.sha256(token.encode()).hexdigest())
    def install(self,block,target,tip,height):
        with self.lock:
            fingerprint=block[:76]
            if fingerprint in self.seen:raise WorkerError('Duplicate distributed candidate')
            if len(self.seen)>=100000:raise WorkerError('Session candidate limit')
            self.seen.add(fingerprint);self.job=(secrets.token_hex(16),block,target,tip,height);self.cursor=0;self.leases.clear();self.solution=None;self.activity('job')
    def clear(self):
        with self.lock:self.job=None;self.leases.clear();self.solution=None;self.activity('checking')
    def close(self):
        with self.lock:self.closed=True;self.clear();self.activity('offline')
    def snapshot(self):
        with self.lock:
            now=time.monotonic();rows=[]
            for n in sorted(self.workers):
                v=self.last.get(n,{});online=not self.closed and now-v.get('last',-float('inf'))<LEASE
                rows.append({'name':n,'online':online,'threads_reported':v.get('threads'),'sha_hps_reported':round(v.get('rate',0),1) if online else 0,'attempts_reported':v.get('attempts',0)})
            return rows
    def touch(self,name):
        return self.last.setdefault(name,{'last':time.monotonic(),'rate':0,'attempts':0})
    def get(self,name,threads=None):
        with self.lock:
            now=time.monotonic();v=self.touch(name);v['last']=now
            if threads is not None:v['threads']=threads
            if self.closed or not self.job or self.solution is not None:return None
            for w,l in list(self.leases.items()):
                if l['expiry']<now:del self.leases[w]  # never return ranges to queue
            if name in self.leases:return None  # lost request/restart burns the old range
            if self.cursor>=LIMIT:return None
            jid,b,t,_,height=self.job;start=self.cursor;count=min(CHUNK,LIMIT-start);self.cursor+=count
            p={'job':jid,'lease':secrets.token_hex(16),'header':b[:80].hex(),'target':f'{t:064x}','start':start,'count':count,'height':height}
            self.leases[name]={'payload':p,'expiry':now+LEASE,'issued':now};return p
    def report(self,name,d):
        with self.lock:
            l=self.leases.get(name);now=time.monotonic()
            if self.closed or not self.job or not l or now>l['expiry'] or self.solution is not None:return 'stale'
            p=l['payload']
            if d.get('job')!=p['job'] or d.get('lease')!=p['lease']:return 'stale'
            if set(d)!={'job','lease','attempts','nonce'}:raise DistributedError('Invalid report')
            a=d['attempts'];nonce=d['nonce']
            if type(a)!=int or not 0<=a<=p['count']:raise DistributedError('Invalid attempts')
            if nonce is not None:
                if type(nonce)!=int or not p['start']<=nonce<p['start']+p['count'] or a<1:raise DistributedError('Nonce out of lease')
                _,b,t,_,_=self.job
                header=b[:76]+struct.pack('<I',nonce)
                if int.from_bytes(hashlib.sha256(hashlib.sha256(header).digest()).digest(),'little')>t:raise DistributedError('Invalid proof of work')
                self.solution=nonce
            del self.leases[name];v=self.touch(name);v['last']=now;v['attempts']+=a;v['rate']=a/max(now-l['issued'],.001)
            return 'solution_received' if nonce is not None else 'reported'
    def state(self):
        with self.lock:
            now=time.monotonic()
            for w,l in list(self.leases.items()):
                if l['expiry']<now:del self.leases[w]
            return self.solution,self.cursor>=LIMIT and not self.leases

class LANServer(ThreadingMixIn,HTTPServer):
    daemon_threads=True;allow_reuse_address=True;request_queue_size=32
    def __init__(self,addr,coord,ctx):
        self.coord=coord;self.ctx=ctx;self.slots=threading.BoundedSemaphore(24);super().__init__(addr,LANHandler)
    def process_request(self,request,addr):
        if not self.slots.acquire(False):self.shutdown_request(request);return
        try:super().process_request(request,addr)
        except BaseException:self.slots.release();raise
    def process_request_thread(self,request,addr):
        try:
            request.settimeout(5)
            with self.ctx.wrap_socket(request,server_side=True) as s:self.finish_request(s,addr)
        except (OSError,ssl.SSLError):pass
        finally:self.shutdown_request(request);self.slots.release()

class LANHandler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,code,obj):
        b=json.dumps(obj).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_POST(self):
        if self.headers.get('Origin') is not None or self.headers.get('Sec-Fetch-Site') is not None:return self.reply(403,{'error':'Native workers only'})
        if self.path not in ('/work','/report'):return self.reply(404,{'error':'Unknown endpoint'})
        name=self.headers.get('X-Worker','');token=self.headers.get('Authorization','');c=self.server.coord
        try:
            n=int(self.headers.get('Content-Length','0'))
            if self.headers.get('Transfer-Encoding') or not 0<n<=1024 or self.headers.get('Content-Type')!='application/json':raise ValueError()
            raw=self.rfile.read(n)
            if not token.startswith('Bearer ') or not c.authorize(name,token[7:]):return self.reply(403,{'error':'Unauthorized worker'})
            d=json.loads(raw)
            if not isinstance(d,dict):raise ValueError()
            if self.path=='/work':
                if set(d)-{'threads'} or ('threads' in d and (type(d['threads']) is not int or not 1<=d['threads']<=61)):raise ValueError()
                return self.reply(200,{'data':c.get(name,d.get('threads'))})
            return self.reply(200,{'data':c.report(name,d)})
        except (ValueError,DistributedError,TypeError):return self.reply(400,{'error':'Invalid worker request'})


def run(rpc,ready,address,stop,update,log,coord):
    cursor=secrets.randbelow((1<<63)-1000000)
    while not stop.is_set():
        coord.activity('checking');info=ready();tip=info['bestblockhash'];height=info['blocks']+1
        coord.activity('waiting_ticket');t=time.monotonic();r=rpc('dnacapacitymine',address,32,1,cursor,True)
        a=r.get('rx_attempts');n=r.get('next_rx_nonce');tickets=r.get('rx_tickets_found')
        if type(a)!=int or not 1<=a<=32 or type(n)!=int or n!=cursor+a or type(tickets)!=int or not 0<=tickets<=1:raise WorkerError('Invalid ticket counters')
        cursor=n;update(rx_attempts=a,rx_hps=a/max(time.monotonic()-t,.001),tickets=tickets)
        if stop.is_set():break
        if r.get('status')=='budget_exhausted':continue
        coord.activity('checking');b,target=candidate(r,tip,height)
        if rpc('getbestblockhash')!=tip:continue
        coord.install(b,target,tip,height);log('LAN ticket ready for height %d.'%height)
        try:
            last_ready=time.monotonic()
            while not stop.wait(1):
                if rpc('getbestblockhash')!=tip:break
                if time.monotonic()-last_ready>=10:
                    if ready()['bestblockhash']!=tip:break
                    last_ready=time.monotonic()
                nonce,exhausted=coord.state()
                if nonce is not None:
                    if stop.is_set() or ready()['bestblockhash']!=tip:break
                    coord.activity('submitting');solved=b[:76]+struct.pack('<I',nonce)+b[80:]
                    blockhash=hashlib.sha256(hashlib.sha256(solved[:80]).digest()).digest()[::-1].hex()
                    reply=rpc('submitblock',solved.hex())
                    if reply is None and rpc('getblockhash',height)==blockhash:update(blocks=1);log('LAN block accepted on local active chain: '+blockhash)
                    else:update(rejected=1);log('LAN submission not confirmed on local active chain.')
                    break
                if exhausted:break
        finally:coord.clear()
