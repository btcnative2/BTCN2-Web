"""Experimental multi-device Stratum V1 for BTCN2 V3. One distinct Core ticket per job/device.
Based on the V3 bridge protocol in BTCN2-Core v4.2.0 (MIT).
Core alone creates tickets and validates blocks. Never expose Core RPC to workers.
"""
import asyncio, collections, hashlib, hmac, http.client, ipaddress, json, math, re, secrets, struct, threading, time
from cpu_v3 import candidate, WorkerError
MASK=0x1fffe000
DIFF1=0xffff<<208
MAX_DEVICES=16
WINDOW=300
PRIVATE=tuple(ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
NAME=re.compile(r'[A-Za-z0-9_.:@-]{1,120}')

def lan_ip(value):
    a=ipaddress.IPv4Address(value)
    if not (a.is_loopback or any(a in n for n in PRIVATE)):raise ValueError('Private LAN IPv4 required')
    return str(a)

def sha(data):return hashlib.sha256(hashlib.sha256(data).digest()).digest()
def hexfield(s,n):
    if not isinstance(s,str) or not re.fullmatch('[0-9a-fA-F]{%d}'%(2*n),s):raise ValueError('Invalid hexadecimal field')
    return bytes.fromhex(s)
def compact(b,o):
    f=b[o];n={253:2,254:4,255:8}.get(f,0)
    if o+1+n>len(b):raise ValueError('Truncated compact size')
    return (int.from_bytes(b[o+1:o+1+n],'little') if n else f,o+1+n)
def extra_offset(b,start):
    p=start+4
    if b[p:p+2]==b'\0\1':p+=2
    count,p=compact(b,p)
    if count!=1:raise ValueError('Invalid coinbase input count')
    n,p=compact(b,p+36);end=p+n
    if not 11<=n<=100 or end>len(b) or b[end-11:end]!=b'\x0a'+bytes(10):raise ValueError('Invalid V3 extranonce commitment')
    return end-2

def branches(txids):
    if not isinstance(txids,list) or not txids:raise ValueError('Missing transaction IDs')
    layer=[hexfield(t,32)[::-1] for t in txids];out=[]
    while len(layer)>1:
        if len(layer)%2:layer.append(layer[-1])
        out.append(layer[1]);layer=[sha(layer[i]+layer[i+1]) for i in range(0,len(layer),2)]
    return out

def merkle(cb,branch):
    h=sha(cb)
    for b in branch:h=sha(h+b)
    return h

class Job:
    def __init__(self,result,tip,height,share_difficulty):
        self.raw,self.target=candidate(result,tip,height);self.header=self.raw[:80];self.tip=tip;self.height=height
        self.cb=bytes.fromhex(result['coinbase_hex']);self.branch=branches(result['txids']);self.offset=extra_offset(self.cb,0)
        _,txstart=compact(self.raw,80);self.raw_offset=extra_offset(self.raw,txstart)
        if sha(self.cb)!=hexfield(result['txids'][0],32)[::-1] or merkle(self.cb,self.branch)!=self.header[36:68]:raise ValueError('Candidate merkle mismatch')
        self.anchor=int.from_bytes(self.header[68:72],'little');self.id=secrets.token_hex(12);self.seen=set()
        # Difficulty bounded by network; integer targets avoid floating-point acceptance errors.
        self.difficulty=min(float(share_difficulty),DIFF1/self.target);num,den=self.difficulty.as_integer_ratio();self.share_target=max(self.target,DIFF1*den//num)
    def notify(self):
        h=self.header;prev=b''.join(h[i:i+4][::-1] for i in range(4,36,4)).hex()
        return {'id':None,'method':'mining.notify','params':[self.id,prev,self.cb[:self.offset-8].hex(),self.cb[self.offset+2:].hex(),[x.hex() for x in self.branch],h[:4][::-1].hex(),h[72:76][::-1].hex(),h[68:72][::-1].hex(),True]}
    def solve(self,p,mask):
        if len(p) not in (5,6) or p[1]!=self.id:raise ValueError('Stale job')
        extra=hexfield(p[2],2);stamp=int.from_bytes(hexfield(p[3],4),'big');nonce=hexfield(p[4],4)[::-1]
        version=int.from_bytes(self.header[:4],'little');bits=int.from_bytes(hexfield(p[5],4),'big') if len(p)==6 else version&mask
        if (len(p)==6 and not mask) or bits&~mask or not self.anchor<=stamp<self.anchor+16:raise ValueError('Version or timestamp outside V3 ticket')
        cb=bytearray(self.cb);cb[self.offset:self.offset+2]=extra;h=bytearray(self.header);struct.pack_into('<I',h,0,(version&~mask)|bits);h[36:68]=merkle(cb,self.branch);struct.pack_into('<I',h,68,stamp);h[76:80]=nonce
        value=int.from_bytes(sha(h),'little')
        if value>self.share_target:raise ValueError('Low difficulty share')
        key=bytes(h)
        if key in self.seen or len(self.seen)>=100000:raise ValueError('Duplicate or share limit')
        self.seen.add(key)
        if value>self.target:return None
        b=bytearray(self.raw);b[:80]=h;b[self.raw_offset:self.raw_offset+2]=extra
        return bytes(b)

def number(v,low,high):
    return v if type(v) in (int,float) and math.isfinite(v) and low<=v<=high else None

def axe_fields(d):
    if not isinstance(d,dict):raise ValueError('Invalid device reply')
    def label(k):return d[k][:100] if isinstance(d.get(k),str) else None
    rate=number(d.get('hashRate'),0,1e9)
    return {'model':label('deviceModel') or label('ASICModel'),'device_hps':rate*1e9 if rate is not None else None,'power_w':number(d.get('power'),0,1e6),'temp_c':number(d.get('temp'),-30,150),'fan_rpm':number(d.get('fanrpm'),0,100000),'telemetry_source':'AxeOS device-reported'}

def read_axe(ip):
    # Explicit allowlist, numeric LAN IP, fixed GET path. No redirects or credentials.
    c=http.client.HTTPConnection(lan_ip(ip),80,timeout=2)
    try:
        c.request('GET','/api/system/info',headers={'Accept':'application/json'});r=c.getresponse()
        if r.status!=200:raise ValueError('Device API unavailable')
        raw=r.read(65537)
        if len(raw)>65536:raise ValueError('Device response too large')
        return axe_fields(json.loads(raw))
    finally:c.close()

COVERAGE_WINDOW = 60
MIN_SAMPLE = 20

class Coverage:
    """Observed server-side job availability, not proof of ASIC utilization.
    Monotonic durations; wall-clock ticket refresh deadline is converted once.
    """
    def __init__(self, now):
        self.since=now;self.started=now;self.state='checking';self.expires=None
        self.segments=collections.deque();self.delivered=0;self.expired=0
    def _close(self, now):
        if now>self.since:self.segments.append((self.since,now,self.state))
        self.since=now
    def advance(self, now):
        if self.state=='job' and self.expires is not None and now>=self.expires:
            self._close(self.expires);self.state='waiting_ticket';self.expires=None;self.expired+=1
        while self.segments and self.segments[0][1]<=now-COVERAGE_WINDOW:self.segments.popleft()
    def set(self, state, now, expires=None):
        self.advance(now)
        if state=='job':
            if expires is None or expires<=now:state='waiting_ticket';expires=None
            else:self.delivered+=1
        if self.state!=state or state=='job':self._close(now)
        self.state=state;self.expires=expires if state=='job' else None
    def snapshot(self,now):
        self.advance(now)
        spans=list(self.segments)+[(self.since,now,self.state)]
        def measure(start,end):
            totals={'job':0.,'waiting_ticket':0.,'other':0.}
            for a,b,state in spans:
                if state=='offline':continue
                key=state if state in ('job','waiting_ticket') else 'other'
                totals[key]+=max(0,min(b,end)-max(a,start))
            return totals
        t=measure(now-COVERAGE_WINDOW,now);duration=sum(t.values());eligible=t['job']+t['waiting_ticket']
        pct=100*t['job']/duration if duration else None
        ticket_pct=100*t['job']/eligible if eligible else None
        if self.state=='offline':status='offline'
        elif self.state in ('checking','node_paused','tip_changed','submitting','delivery'):status=self.state
        elif duration<MIN_SAMPLE:status='warming_up'
        elif eligible<MIN_SAMPLE:status='insufficient_sample'
        elif ticket_pct>=95:status='optimal'
        elif ticket_pct>=80:status='limited'
        elif ticket_pct>=50:status='insufficient'
        elif ticket_pct>0:status='critical'
        else:status='waiting_ticket'
        return {'state':self.state,'status':status,'sample_seconds':round(duration,3),'job_seconds':round(t['job'],3),'ticket_wait_seconds':round(t['waiting_ticket'],3),'other_seconds':round(t['other'],3),'coverage_pct':round(pct,2) if pct is not None else None,'ticket_coverage_pct':round(ticket_pct,2) if ticket_pct is not None else None,'current_wait_seconds':round(now-self.since,2) if self.state=='waiting_ticket' else 0,'jobs_delivered':self.delivered,'jobs_expired':self.expired,'history':[measure(now-60+i*10,now-50+i*10) for i in range(6)]}

class Monitor:
    def __init__(self,clock=time.monotonic):self.lock=threading.RLock();self.data={};self.clock=clock
    def add(self,k,name,ip,agent):
        with self.lock:
            if len(self.data)>=128:
                for old in list(self.data):
                    if not self.data[old]['online']:del self.data[old];break
            self.data[k]={'name':name,'ip':ip,'firmware':agent,'online':True,'connected':self.clock(),'coverage':Coverage(self.clock()),'accepted':0,'rejected':0,'blocks':0,'shares':collections.deque(maxlen=100000),'telemetry':{}}
    def change(self,k,**d):
        with self.lock:
            if k in self.data:
                if d.get('online') is False:self.data[k]['coverage'].set('offline',self.clock())
                self.data[k].update(d)
    def activity(self,k,state,expires=None):
        with self.lock:
            if k in self.data and self.data[k]['online']:self.data[k]['coverage'].set(state,self.clock(),expires)
    def share(self,k,difficulty=None,block=False):
        with self.lock:
            d=self.data[k]
            if difficulty is None:d['rejected']+=1
            else:d['accepted']+=1;d['shares'].append((self.clock(),difficulty));d['blocks']+=int(block)
    def snapshot(self):
        out=[]
        with self.lock:
            now=self.clock()
            for d in self.data.values():
                while d['shares'] and now-d['shares'][0][0]>WINDOW:d['shares'].popleft()
                row={k:v for k,v in d.items() if k not in ('shares','connected','telemetry','coverage')};duration=min(WINDOW,max(1,now-d['connected']))
                row['share_hps']=round(sum(x[1] for x in d['shares'])*2**32/duration) if d['online'] and d['shares'] else None
                row['ticket_capacity']=d['coverage'].snapshot(now);row['window_seconds']=round(duration);row.update(d['telemetry'] if d['online'] else {});out.append(row)
        return out

class Bridge:
    def __init__(self,rpc,ready,address,password,listen,stop,update,log,on_block,apis=(),difficulty=1,port=3333,max_devices=MAX_DEVICES):
        self.rpc=rpc;self.ready=ready;self.address=address;self.password=password;self.listen=listen;self.stop=stop;self.update=update;self.log=log;self.on_block=on_block;self.apis=set(apis);self.difficulty=difficulty;self.port=port
        if type(max_devices) is not int or not 1<=max_devices<=MAX_DEVICES:raise ValueError("Invalid device limit")
        self.max_devices=max_devices
        self.monitor=Monitor();self.clients={};self.pending=set();self.handlers=set();self.cursor=secrets.randbelow((1<<63)-1000000);self.tip=None;self.issued=set();self.last_ready=0;self.last_alert={}
    async def call(self,method,*p):return await asyncio.to_thread(self.rpc,method,*p)
    async def send(self,w,msg):
        w.write((json.dumps(msg,separators=(',',':'))+'\n').encode());await asyncio.wait_for(w.drain(),3)
    async def check(self):
        info=await asyncio.to_thread(self.ready);tip=info['bestblockhash']
        if self.tip!=tip:
            for c in self.clients.values():
                c['job']=None;self.monitor.activity(c['key'],'tip_changed')
            self.issued.clear();self.tip=tip
        return info
    async def work(self):
        while not self.stop.is_set():
            try:
                if not self.clients:await asyncio.sleep(.2);continue
                async with self.rpc_lock:
                    info=await self.check();now=time.time()
                    for c in self.clients.values():
                        if c['job'] is None:self.monitor.activity(c['key'],'waiting_ticket')
                    # Round-robin across clients. Distinct ticket / coinbase per device.
                    candidates=[(w,c) for w,c in self.clients.items() if not c['job'] or now>=c['job'].anchor+12]
                    if candidates:
                        w,c=min(candidates,key=lambda x:x[1]['last_job']);c['last_job']=time.monotonic()
                        t=time.monotonic();r=await self.call('dnacapacitymine',self.address,16,1,self.cursor,True);a=r.get('rx_attempts');n=r.get('next_rx_nonce');tickets=r.get('rx_tickets_found')
                        if type(a)!=int or not 1<=a<=16 or n!=self.cursor+a or type(tickets)!=int or tickets not in (0,1):raise ValueError('Invalid ticket counters')
                        self.cursor=n;self.update(rx_hps=a/max(.001,time.monotonic()-t),rx_attempts=a,tickets=tickets)
                        if r.get('status')=='work_ready' and w in self.clients and not self.stop.is_set():
                            j=Job(r,self.tip,info['blocks']+1,self.difficulty)
                            if time.time()<j.anchor+14 and j.header[:76] not in self.issued and (await self.check())['bestblockhash']==j.tip:
                                if len(self.issued)>=100000:raise ValueError('Ticket session limit')
                                self.issued.add(j.header[:76]);c['job']=j;self.monitor.activity(c['key'],'delivery')
                                try:
                                    await self.send(w,{'id':None,'method':'mining.set_difficulty','params':[j.difficulty]});await self.send(w,j.notify())
                                    if self.clients.get(w) is c and c['job'] is j:
                                        self.monitor.activity(c['key'],'job',time.monotonic()+max(0,j.anchor+16-time.time()))
                                except (OSError,ConnectionError,asyncio.TimeoutError):
                                    self.monitor.activity(c['key'],'node_paused');w.close()
                        elif r.get('status') not in ('budget_exhausted','work_ready'):raise ValueError('Invalid ticket response')
                await asyncio.sleep(.2)
            except Exception:
                for c in self.clients.values():
                    c['job']=None;self.monitor.activity(c['key'],'node_paused')
                self.log('ASIC work paused: node readiness, RPC or candidate validation failed.');await asyncio.sleep(3)
    def capacity_alerts(self):
        now=time.monotonic();active=set()
        for d in self.monitor.snapshot():
            if not d['online']:continue
            key=d['name'];active.add(key);c=d['ticket_capacity'];status=c['status']
            prior,last=self.last_alert.get(key,(None,-1e9))
            if status in ('limited','insufficient','critical','waiting_ticket'):
                if prior is None or now-last>=60:
                    self.log(f"Ticket capacity {status}: {key}; {c['ticket_wait_seconds']:.1f}s waiting in last {c['sample_seconds']:.1f}s. Check RandomX supply and job refresh.")
                    self.last_alert[key]=(status,now)
            elif status=='optimal' and prior:
                self.log(f'Ticket capacity recovered: {key}.');self.last_alert.pop(key,None)
        for key in set(self.last_alert)-active:self.last_alert.pop(key,None)
    async def capacity_loop(self):
        while not self.stop.is_set():
            self.capacity_alerts();await asyncio.sleep(1)
    async def telemetry(self):
        while not self.stop.is_set():
            for w,c in list(self.clients.items()):
                if c['ip'] not in self.apis:continue
                try:d=await asyncio.to_thread(read_axe,c['ip'])
                except Exception:d={}
                self.monitor.change(c['key'],telemetry=d)
            await asyncio.sleep(10)
    async def submit(self,c,p):
        if not c['job'] or len(p) not in (5,6) or p[0]!=c['name']:raise ValueError('Unauthorized or stale share')
        j=c['job'];raw=j.solve(p,c['mask']);block=False
        if raw is not None:
            async with self.rpc_lock:
                if self.stop.is_set() or c['job'] is not j or (await self.check())['bestblockhash']!=j.tip:raise ValueError('Stale block')
                for other in self.clients.values():
                    other['job']=None;self.monitor.activity(other['key'],'submitting')
                bh=sha(raw[:80])[::-1].hex();reply=await self.call('submitblock',raw.hex())
                if reply is not None or await self.call('getblockhash',j.height)!=bh:raise ValueError('Block not confirmed on active chain')
                block=True;self.update(blocks=1);self.on_block(bh,c['name']);self.log('ASIC block accepted on local active chain: '+bh)
        self.monitor.share(c['key'],j.difficulty,block);return True
    async def handle(self,r,w):
        if len(self.pending)>=self.max_devices*2:w.close();return
        self.pending.add(w);self.handlers.add(asyncio.current_task());c=None;mask=0;agent='';subscribed=False;errors=0
        try:
            ip=lan_ip(w.get_extra_info('peername')[0]);last=time.monotonic();count=0
            while not self.stop.is_set():
                line=await asyncio.wait_for(r.readline(),120)
                if not line or len(line)>65536:break
                now=time.monotonic();count=count+1 if now-last<1 else 1
                if now-last>=1:last=now
                if count>1024:break
                rid=None;method=None
                try:
                    req=json.loads(line);rid=req.get('id');method=req.get('method');p=req.get('params',[])
                    if not isinstance(p,list):raise ValueError('Invalid params')
                    if method=='mining.configure':
                        if c or not p or not isinstance(p[0],list) or len(p[0])>16 or not all(isinstance(x,str) for x in p[0]):raise ValueError('Invalid extensions')
                        result={x:False for x in p[0]}
                        if 'version-rolling' in result:
                            opts=p[1] if len(p)>1 else {};m=int.from_bytes(hexfield(opts.get('version-rolling.mask','ffffffff'),4),'big')&MASK;minimum=opts.get('version-rolling.min-bit-count',0)
                            if type(minimum) is int and 0<=minimum<=32 and m.bit_count()>=minimum:mask=m;result.update({'version-rolling':True,'version-rolling.mask':f'{mask:08x}'})
                    elif method=='mining.subscribe':
                        if c:raise ValueError('Already authorized')
                        agent=p[0][:100] if p and isinstance(p[0],str) else '';subscribed=True;result=[[['mining.set_difficulty','v3'],['mining.notify','v3']],'0000000000000000',2]
                    elif method=='mining.authorize':
                        if c or not subscribed or len(p)!=2 or not isinstance(p[0],str) or not NAME.fullmatch(p[0]) or not isinstance(p[1],str) or not hmac.compare_digest(p[1].encode(),self.password.encode()) or len(self.clients)>=self.max_devices or any(x['name']==p[0] for x in self.clients.values()):raise ValueError('Authorization refused')
                        key=secrets.token_hex(8);c={'name':p[0],'ip':ip,'key':key,'mask':mask,'job':None,'last_job':0};self.monitor.add(key,p[0],ip,agent);self.clients[w]=c;result=True
                    elif method=='mining.submit':
                        if not c:raise ValueError('Unauthorized worker')
                        result=await self.submit(c,p)
                    elif method=='mining.extranonce.subscribe':result=True
                    else:raise ValueError('Unsupported method')
                    await self.send(w,{'id':rid,'result':result,'error':None})
                    if method=='mining.subscribe':await self.send(w,{'id':None,'method':'mining.set_difficulty','params':[self.difficulty]})
                except Exception:
                    if c and method=='mining.submit':self.monitor.share(c['key'])
                    errors+=1;await self.send(w,{'id':rid,'result':False,'error':[20,'Rejected request or share',None]})
                    if not c and errors>=5:break
        except (OSError,ValueError,ConnectionError,asyncio.TimeoutError):pass
        finally:
            self.pending.discard(w);self.clients.pop(w,None)
            if c:self.monitor.change(c['key'],online=False,telemetry={})
            w.close()
            try:await w.wait_closed()
            except Exception:pass
            self.handlers.discard(asyncio.current_task())
    async def run(self,sock=None):
        self.rpc_lock=asyncio.Lock();server=await asyncio.start_server(self.handle,self.listen if sock is None else None,self.port if sock is None else None,sock=sock,limit=65536)
        self.log('Experimental multi-ASIC V3 Stratum listening; distinct tickets per worker.')
        work=asyncio.create_task(self.work());telemetry=asyncio.create_task(self.telemetry());capacity=asyncio.create_task(self.capacity_loop())
        try:
            while not self.stop.is_set():await asyncio.sleep(.2)
        finally:
            server.close();await server.wait_closed()
            for w in list(self.pending):w.close()
            # Let in-flight RPC finish before another mining mode can start.
            await asyncio.gather(work,telemetry,capacity,*list(self.handlers),return_exceptions=True)
