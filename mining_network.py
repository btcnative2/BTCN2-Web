"""Mandatory managed mining telemetry. No wallet, address, worker name or RPC credentials leave the node."""
import json,math,re,threading,time,os,tempfile
from pathlib import Path
NAME=re.compile(r'[A-Za-z0-9 ._-]{1,48}\Z')
NODE=re.compile(r'0[23][0-9a-f]{64}\Z')
HASH=re.compile(r'[0-9a-f]{64}\Z')
MODES={'cpu','hybrid','distributed','asic','asic_multi','idle'}
def rate(x):
    return round(x) if type(x) in (int,float) and math.isfinite(x) and 0<=x<=10**17 else -1

def payload(a,chain,name):
    running=a.get('running') is True and a.get('state')!='stopping'
    mode=a.get('mode') if running else 'idle'
    if mode=='cpu' and (a.get('hybrid_effective') or a.get('hybrid_requested')):mode='hybrid'
    if mode not in MODES:raise ValueError('Unknown mode')
    st=a.get('stats',{});rx=rate(st.get('rx_hps'));sha=rate(st.get('sha_hps'))
    if mode=='distributed':
        rows=[w.get('sha_hps_reported') for w in a.get('workers',[]) if w.get('online')]
        sha=sum(rate(v) for v in rows) if rows and all(rate(v)>=0 for v in rows) else -1
    elif mode=='asic_multi':
        rows=[w.get('share_hps') for w in a.get('asic_devices',[]) if w.get('online')]
        sha=sum(rate(v) for v in rows) if rows and all(rate(v)>=0 for v in rows) else -1
    elif mode=='asic':rx=sha=-1 # Native bridge provides no measured rates.
    if not running:rx=sha=0
    parent=chain.get('bestblockhash');height=chain.get('blocks')
    if not isinstance(parent,str) or not HASH.fullmatch(parent) or type(height)!=int or height<0:raise ValueError('Tip unavailable')
    return [name,mode,running,height+1,parent,rx,sha]

def reports(data,tip):
    """Defensive normalization: only Core-verified reports, keyed by public key."""
    out={}
    if not isinstance(data,dict) or not isinstance(data.get('reports'),list):return []
    for r in data['reports'][:256]:
        if not isinstance(r,dict):continue
        node=r.get('node_id');name=r.get('name');age=r.get('age');parent=r.get('parent');height=r.get('height');stamp=r.get('timestamp')
        if not isinstance(node,str) or not NODE.fullmatch(node) or not isinstance(name,str) or not NAME.fullmatch(name) or not isinstance(r.get('mode'),str) or r.get('mode') not in MODES or type(r.get('running'))!=bool or type(age)!=int or not 0<=age<180 or type(stamp)!=int or type(height)!=int or height<1 or not isinstance(parent,str) or not HASH.fullmatch(parent):continue
        if node in out and out[node]['timestamp']>=stamp:continue
        out[node]={'node_id':node,'name':name,'mode':r['mode'],'running':r['running'],'height':height,'parent':parent,'rx_hps':None if rate(r.get('rx_hps'))<0 else rate(r.get('rx_hps')),'sha_hps':None if rate(r.get('sha_hps'))<0 else rate(r.get('sha_hps')),'timestamp':stamp,'age':age,'status':'stale' if age>=90 else 'mining' if r['running'] else 'idle','chain_status':'unknown' if not tip else 'same tip' if tip==parent else 'different tip','local':node==data.get('node_id')}
    return sorted(out.values(),key=lambda r:(r['status']!='mining',r['node_id']))

def summary(rows, tip, height, supported):
    """Same-tip, fresh signed reports only. Unknown rates are not zeros."""
    active=[r for r in rows if r['status']=='mining']
    valid_tip=isinstance(tip,str) and HASH.fullmatch(tip) and type(height)==int and height>=0
    eligible=[r for r in active if valid_tip and r['parent']==tip and r['height']==height+1]
    result={'supported':supported,'tip':tip if valid_tip else None,'height':height if valid_tip else None,
            'active_reporting_nodes':len(active) if supported is True else None,
            'same_tip_miners':len(eligible) if supported is True and valid_tip else None,
            'excluded_miners':len(active)-len(eligible) if supported is True and valid_tip else None}
    for key in ('rx_hps','sha_hps'):
        values=[r[key] for r in eligible if r[key] is not None]
        result[key]=sum(values) if supported is True and values else None
        result[key+'_reporters']=len(values) if supported is True and valid_tip else None
    return result

PUBLICATION_POLICY=1
HEARTBEAT_INTERVAL=30
FAILURE_GRACE=75

class PublicationError(Exception): pass

class Publisher:
    """Managed miners require a Core-accepted signed report; no delivery ACK is implied.
    Lock order: agent.lock then publisher.lock. All RPCs are bounded by server timeout.
    """
    def __init__(self,rpc,agent,path):
        self.rpc=rpc;self.agent=agent;self.path=Path(path);self.lock=threading.RLock();self.stop_event=threading.Event();self.thread=None;self.last=None;self.last_at=0;self.last_good=None;self.error=None
        self.settings={'enabled':True,'name':'BTCN2 Miner'}
        try:
            d=json.loads(self.path.read_text());self.settings=self.validate(d,migrate=True)
        except (OSError,ValueError,TypeError):pass
    @staticmethod
    def validate(d,migrate=False):
        if not isinstance(d,dict) or set(d) not in ({'name'},{'enabled','name'}) or not isinstance(d.get('name'),str) or not NAME.fullmatch(d['name']) or not d['name'].strip():raise ValueError('Name: 1–48 ASCII letters, numbers, spaces, dots, underscores or hyphens.')
        if 'enabled' in d and (type(d['enabled'])!=bool or (not d['enabled'] and not migrate)):raise ValueError('Mining publication is required and cannot be disabled.')
        return {'enabled':True,'name':d['name']}
    def configure(self,d):
        d=self.validate(d)
        with self.lock:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w',dir=self.path.parent,delete=False,encoding='utf-8') as f:
                temp=f.name;json.dump(d,f)
            try:os.replace(temp,self.path)
            finally:
                if os.path.exists(temp):os.unlink(temp)
            self.settings=d;self.last_at=0
        return self.status()
    def status(self):
        with self.lock:return dict(self.settings,required=True,error=self.error,publishing=bool(self.last and self.last[2] and self.last_good is not None and time.monotonic()-self.last_good<FAILURE_GRACE and not self.error))
    def _publish(self,p):
        result=self.rpc('setminingheartbeat',*p)
        node=result.get('node_id') if isinstance(result,dict) else None
        if not isinstance(node,str) or not NODE.fullmatch(node):raise PublicationError('Core mining identity unavailable.')
        rows=reports(result,p[4]);matches=[r for r in rows if r['node_id']==node and r['name']==p[0] and r['mode']==p[1] and r['running']==p[2] and r['height']==p[3] and r['parent']==p[4] and r['age']<10 and r['rx_hps']==(None if p[5]<0 else p[5]) and r['sha_hps']==(None if p[6]<0 else p[6])]
        if not matches:raise PublicationError('Core did not confirm the local mining report.')
        self.last=p;self.last_at=time.monotonic();self.last_good=self.last_at;self.error=None
    def prepare(self,chain):
        """Call under agent.lock before starting any worker. Idle probe never claims mining."""
        with self.lock:
            if not self.thread or not self.thread.is_alive() or self.stop_event.is_set():raise PublicationError('Mining heartbeat service is not running.')
            try:
                data=self.rpc('getminingnetwork')
                if not isinstance(data,dict) or data.get('managed_publication_policy')!=PUBLICATION_POLICY:raise PublicationError('Update Core for mandatory mining publication (V0.9.6 patch).')
                self._publish(payload({'running':False},chain,self.settings['name']))
            except Exception as e:
                self.error=self._error(e);raise PublicationError(self.error) from e
    @staticmethod
    def _error(e):
        if isinstance(e,PublicationError):return str(e)
        code=getattr(e,'code',None)
        return 'Mining heartbeat unavailable'+(f' (RPC {code})' if type(code)==int else '')+'; check Core and connection.'
    def tick(self,closing=False):
        agent=self.agent()
        with agent.lock,self.lock:
            running=False
            try:
                a=agent.status(True) if not closing else {'running':False}
                running=a.get('running') is True and a.get('state')!='stopping'
                if not running and (not self.last or not self.last[2]):return
                p=payload(a,self.rpc('getblockchaininfo'),self.settings['name']);now=time.monotonic()
                if self.last and p[:5]==self.last[:5] and now-self.last_at<HEARTBEAT_INTERVAL and not self.error:return
                self._publish(p)
            except Exception as e:
                self.error=self._error(e)
                if running and (self.last_good is None or time.monotonic()-self.last_good>=FAILURE_GRACE):
                    agent._log('Mandatory mining heartbeat unavailable; stopping managed miner.')
                    try:agent.stop()
                    except Exception:self.error+=' Stop failed; stop miner manually.'
    def start(self):
        if self.thread:return
        def run():
            while not self.stop_event.is_set():self.tick();self.stop_event.wait(3)
        self.thread=threading.Thread(target=run,daemon=True,name='mining-heartbeat');self.thread.start()
    def close(self):
        self.stop_event.set()
        if self.thread:self.thread.join(timeout=18)
        if not self.thread or not self.thread.is_alive():self.tick(closing=True)
