"""Local, resumable active-chain index. Reward recipients are not miner identities.
No wallet RPCs or public mining-control endpoints. One bounded background indexer.
"""
import hashlib, json, os, re, secrets, sqlite3, threading, time
from pathlib import Path
from contextlib import contextmanager
from decimal import Decimal
from cpu_v3 import GENESIS
HEX=re.compile(r'^[0-9a-f]{64}$')
PERIODS={'24h':86400,'7d':604800,'30d':2592000,'all':None}

def path_for(cookie, public=False):
    root=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'BTCN2-Web'
    tag=hashlib.sha256(str(Path(cookie).resolve()).encode()).hexdigest()[:16]
    return root/('history-'+('public-' if public else 'local-')+tag+'.sqlite3')

def payout(block):
    tx=block.get('tx') or []
    if not tx or not isinstance(tx[0],dict) or not any('coinbase' in v for v in tx[0].get('vin',[])):
        return 'unknown',[],0
    amounts={}; unaddressed=False; total=0
    for out in tx[0].get('vout',[]):
        value=int(Decimal(str(out.get('value',0)))*100000000)
        if value<=0:continue
        total+=value; s=out.get('scriptPubKey') or {}; a=[s['address']] if isinstance(s.get('address'),str) else s.get('addresses',[])
        if not isinstance(a,list) or len(a)!=1 or not isinstance(a[0],str) or not a[0]:unaddressed=True;continue
        amounts[a[0]]=amounts.get(a[0],0)+value
    kind=next(iter(amounts)) if len(amounts)==1 and not unaddressed else 'multiple' if len(amounts)>1 or (amounts and unaddressed) else 'unknown'
    return kind,[{'address':a,'base_units':v} for a,v in sorted(amounts.items())],total

class Index:
    def __init__(self,path,rpc,public=False):
        self.path=Path(path);self.rpc=rpc;self.public=public;self.lock=threading.RLock();self.thread=None;self.last_request=0;self.error=None;self.tip=None;self.checked=0;self.identity=None;self.checking=False
    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(str(self.path),timeout=5);db.row_factory=sqlite3.Row
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript('''CREATE TABLE IF NOT EXISTS blocks(height INTEGER PRIMARY KEY, hash TEXT UNIQUE NOT NULL, parent TEXT, stamp INTEGER NOT NULL, recipient TEXT NOT NULL, outputs TEXT NOT NULL, total INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS blocks_recipient ON blocks(recipient, height); CREATE INDEX IF NOT EXISTS blocks_stamp ON blocks(stamp);
        CREATE TABLE IF NOT EXISTS mined(hash TEXT PRIMARY KEY, mode TEXT NOT NULL, recorded INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);''')
        if not any(r[1]=='worker' for r in db.execute('PRAGMA table_info(mined)')):
            db.execute('ALTER TABLE mined ADD COLUMN worker TEXT');db.commit()
        try:
            with db:yield db
        finally:db.close()
    def miner_id(self):
        if self.public:return None
        with self.lock:
            if self.identity:return self.identity
            with self.connect() as db:
                db.execute('INSERT OR IGNORE INTO meta VALUES(?,?)',('miner_id','N2-'+secrets.token_hex(16)))
                self.identity=db.execute('SELECT v FROM meta WHERE k=?',('miner_id',)).fetchone()[0]
            return self.identity
    def record(self,blockhash,mode,worker=None):
        if self.public or not HEX.fullmatch(blockhash) or mode not in ('cpu','distributed','asic_multi'):return
        with self.lock,self.connect() as db:db.execute('INSERT OR IGNORE INTO mined(hash,mode,recorded,worker) VALUES(?,?,?,?)',(blockhash,mode,int(time.time()),worker[:120] if isinstance(worker,str) else None))
    def attribution(self,blockhash):
        if self.public or not self.path.exists():return None
        with self.lock,self.connect() as db:r=db.execute('SELECT mode,worker FROM mined WHERE hash=?',(blockhash,)).fetchone()
        return {'miner_id':self.miner_id(),'mode':r['mode'],'worker':r['worker'],'source':'local_submission'} if r else None
    def step(self,budget=16):
        self.checking=True
        try:self._step(budget)
        finally:self.checking=False
    def _step(self,budget):
        info=self.rpc('getblockchaininfo');tip=info['blocks'];tiphash=info['bestblockhash']
        if info.get('chain')!='main' or self.rpc('getblockhash',0)!=GENESIS:raise ValueError('History requires official BTCN2 mainnet')
        self.tip=tip
        with self.lock,self.connect() as db:
            hi=db.execute('SELECT height,hash FROM blocks ORDER BY height DESC LIMIT 1').fetchone()
        # Roll back from the top until a common ancestor. Never treat a stale branch as active.
        while hi and (hi['height']>tip or self.rpc('getblockhash',hi['height'])!=hi['hash']):
            with self.lock,self.connect() as db:
                db.execute('DELETE FROM blocks WHERE height=?',(hi['height'],));hi=db.execute('SELECT height,hash FROM blocks ORDER BY height DESC LIMIT 1').fetchone()
            budget-=1
            if budget<=0:raise ValueError('Reorganizing index; retrying')
        with self.lock,self.connect() as db:lo=db.execute('SELECT height,hash,parent FROM blocks ORDER BY height LIMIT 1').fetchone()
        for _ in range(budget):
            if not hi:h=tip;expected=tiphash
            elif hi['height']<tip:h=hi['height']+1;expected=self.rpc('getblockhash',h)
            elif lo['height']>0:h=lo['height']-1;expected=lo['parent']
            else:break
            b=self.rpc('getblock',expected,2)
            if b.get('hash')!=expected or b.get('height')!=h:raise ValueError('Block mismatch')
            parent=b.get('previousblockhash')
            if hi and h==hi['height']+1 and parent!=hi['hash']:raise ValueError('Tip changed')
            if self.rpc('getblockhash',h)!=expected:raise ValueError('Active chain changed')
            recipient,outputs,total=payout(b)
            with self.lock,self.connect() as db:db.execute('INSERT OR REPLACE INTO blocks VALUES(?,?,?,?,?,?,?)',(h,expected,parent,int(b['time']),recipient,json.dumps(outputs),total))
            if not hi or h>hi['height']:hi={'height':h,'hash':expected}
            if not lo or h<lo['height']:lo={'height':h,'hash':expected,'parent':parent}
            # Avoid monopolizing Core RPC while users mine or sync.
            if budget>1:time.sleep(.12)
        if hi and self.rpc('getblockhash',hi['height'])!=hi['hash']:raise ValueError('Active chain changed')
        self.checked=int(time.time());self.error=None
    def ensure(self):
        with self.lock:
            self.last_request=time.monotonic()
            if self.thread and self.thread.is_alive():return
            self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
    def loop(self):
        while True:
            with self.lock:
                if time.monotonic()-self.last_request>=90:
                    self.thread=None;return
            try:self.step();time.sleep(2)
            except Exception:
                self.error='Index paused: node unavailable, pruned data, or chain changing; retrying';time.sleep(5)
    def query(self,period='all',offset=0,recipient='',start=True):
        if period not in PERIODS or type(offset)!=int or not 0<=offset<=10000000 or len(recipient)>120:raise ValueError('Invalid history filter')
        if start:self.ensure()
        local_id=self.miner_id() if recipient.startswith('N2-') and not self.public else None
        cut=0 if PERIODS[period] is None else int(time.time())-PERIODS[period]
        with self.lock,self.connect() as db:
            coverage=dict(db.execute('SELECT count(*) AS indexed,min(height) AS oldest,max(height) AS newest FROM blocks').fetchone())
            counts=dict(db.execute('SELECT count(*) AS blocks, count(DISTINCT CASE WHEN recipient NOT IN (\'unknown\',\'multiple\') THEN recipient END) AS recipients, coalesce(sum(recipient=\'unknown\'),0) AS unknown, coalesce(sum(recipient=\'multiple\'),0) AS multiple FROM blocks WHERE stamp>=?',(cut,)).fetchone())
            leaders=[dict(r) for r in db.execute("SELECT recipient,count(*) AS blocks,sum(total) AS base_units FROM blocks WHERE stamp>=? AND recipient NOT IN ('unknown','multiple') GROUP BY recipient ORDER BY blocks DESC,recipient LIMIT 50",(cut,))]
            where='stamp>=?';args=[cut]
            if recipient.startswith('N2-'):
                if self.public or recipient!=local_id:where+=' AND 1=0'
                else:where+=' AND hash IN (SELECT hash FROM mined)'
            elif recipient:where+=' AND recipient=?';args.append(recipient)
            rows=[dict(r) for r in db.execute('SELECT b.*,m.mode AS local_mode,m.worker AS local_worker FROM blocks b LEFT JOIN mined m USING(hash) WHERE '+where+' ORDER BY height DESC LIMIT 51 OFFSET ?',(*args,offset))]
            profile=dict(db.execute('SELECT count(*) AS blocks,coalesce(sum(total),0) AS base_units FROM blocks WHERE '+where,args).fetchone()) if recipient else None
            local_count=db.execute('SELECT count(*) FROM blocks JOIN mined USING(hash) WHERE stamp>=?',(cut,)).fetchone()[0] if not self.public else 0
        for r in rows:
            mode=r.pop('local_mode');worker=r.pop('local_worker');r['outputs']=json.loads(r['outputs']);r['miner']={'miner_id':self.miner_id(),'mode':mode,'worker':worker,'source':'local_submission'} if mode and not self.public else None
        return {'coverage':coverage,'tip':self.tip,'checked_at':self.checked,'checking':self.checking,'error':self.error,'counts':counts,'leaderboard':leaders,'rows':rows[:50],'has_more':len(rows)>50,'offset':offset,'profile':profile,'recipient':recipient,'local_blocks':local_count}
