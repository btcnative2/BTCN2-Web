from collections import OrderedDict
import os,json,urllib.request,urllib.error,base64,re,threading,time,hmac,secrets
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parent
PUBLIC=ROOT/'public'
from release_identity import VERSION as BACKEND_VERSION, BUILD as BACKEND_BUILD
FRONTEND_VERSION=BACKEND_VERSION
FRONTEND_BUILD=BACKEND_BUILD
INSTANCE_ID=None
LIFECYCLE_TOKEN=None
SHUTTING_DOWN=False
UPDATE_STATUS="Bundled frontend"
COOKIE=Path(os.environ.get('BTCN2_COOKIE',str(Path(os.environ.get('LOCALAPPDATA',str(Path.home()))) / 'BTCNative2-V4.1' / '.cookie')))
PORT=int(os.environ.get('BTCN2_RPC_PORT','19431'))
WEB_PORT=int(os.environ.get('BTCN2_WEB_PORT','19480'))
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))
class RPCError(Exception):
    def __init__(self,code,detail=None): self.code=code; self.detail=detail; super().__init__(str(code))
def rpc(method,*params,timeout=8):
    try: auth=base64.b64encode(COOKIE.read_bytes().strip()).decode()
    except OSError: raise RPCError('cookie_missing')
    req=urllib.request.Request(f'http://127.0.0.1:{PORT}/',json.dumps(dict(jsonrpc='1.0',id='web',method=method,params=params)).encode(),{'Authorization':'Basic '+auth,'Content-Type':'application/json'})
    try:
        with OPENER.open(req,timeout=timeout) as r: j=json.load(r)
    except urllib.error.HTTPError as e:
        if e.code==401: raise RPCError('auth_failed')
        try: j=json.load(e)
        except Exception: raise RPCError('http_'+str(e.code))
    except (OSError,ValueError): raise RPCError('rpc_unreachable')
    if j.get('error'): raise RPCError(j['error'].get('code','rpc_error'),j['error'].get('message'))
    return j['result']
def safe(method,*args):
    try: return rpc(method,*args)
    except Exception: return None
def status():
    b=rpc('getblockchaininfo'); n=safe('getnetworkinfo') or {}; m=safe('getmempoolinfo')
    return {'chain':b,'connections':n.get('connections'),'version':n.get('subversion'),'mempool':m,'hashrate':safe('getnetworkhashps'),'mining_summary': mining_report_snapshot(b)[1]}
# Only immutable block summaries are cached; active-chain membership is checked separately.
SUMMARY_CACHE=OrderedDict()
SUMMARY_LOCK=threading.Lock()
SUMMARY_LIMIT=512

def block_payout(block):
    tx=block.get('tx') or []
    coinbase=tx[0] if tx and isinstance(tx[0],dict) else {}
    if not any('coinbase' in v for v in coinbase.get('vin',[])):
        return {'addresses':[], 'positive_outputs':None, 'unaddressed_outputs':None}
    addresses=[]; positive=0; unaddressed=0
    for output in coinbase.get('vout',[]):
        if not isinstance(output.get('value'),(int,float)) or output['value']<=0:continue
        positive+=1; script=output.get('scriptPubKey') or {}
        candidates=[script['address']] if isinstance(script.get('address'),str) else script.get('addresses',[])
        if not isinstance(candidates,list) or len(candidates)!=1 or not isinstance(candidates[0],str) or not candidates[0]:
            unaddressed+=1;continue
        if candidates[0] not in addresses:addresses.append(candidates[0])
    return {'addresses':addresses,'positive_outputs':positive,'unaddressed_outputs':unaddressed}

def block_summary(block_hash):
    with SUMMARY_LOCK:
        if block_hash in SUMMARY_CACHE:
            SUMMARY_CACHE.move_to_end(block_hash);return SUMMARY_CACHE[block_hash]
    x=rpc('getblock',block_hash,2)
    if x.get('hash')!=block_hash:raise RPCError('block_hash_mismatch')
    result={k:x.get(k) for k in ('hash','height','time','nTx','size','weight','previousblockhash')}
    result['payout']=block_payout(x)
    with SUMMARY_LOCK:
        SUMMARY_CACHE[block_hash]=result;SUMMARY_CACHE.move_to_end(block_hash)
        while len(SUMMARY_CACHE)>SUMMARY_LIMIT:SUMMARY_CACHE.popitem(last=False)
    return result

# Start at the exact parent of a block already displayed. No arbitrary RPC or unbounded range.
HISTORY_SLOTS=threading.BoundedSemaphore(2)
def block_history(before):
    if not isinstance(before,str) or not HEX.fullmatch(before):raise ValueError('Invalid history cursor')
    if not HISTORY_SLOTS.acquire(False):raise RPCError('history_busy')
    try:
        anchor=block_summary(before)
        if rpc('getblockhash',anchor['height'])!=before:raise RPCError('history_reorg')
        cursor=anchor['previousblockhash'];height=anchor['height']-1;blocks=[]
        for _ in range(8):
            if not cursor:break
            b=block_summary(cursor)
            if b['height']!=height:raise RPCError('history_gap')
            blocks.append(b);cursor=b['previousblockhash'];height-=1
        if rpc('getblockhash',anchor['height'])!=before:raise RPCError('history_reorg')
        return {'before':before,'blocks':blocks,'has_more':bool(cursor)}
    finally:HISTORY_SLOTS.release()

lock=threading.Lock(); cached=None; cached_at=0
def live_snapshot(allow_template=True):
    global cached,cached_at
    with lock:
        if cached is not None and time.monotonic()-cached_at<4: return cached
        b=rpc('getblockchaininfo'); tip=b['bestblockhash']; blocks=[]; cursor=tip; errors={}
        for _ in range(8):
            try: x=block_summary(cursor)
            except RPCError as e: errors['blocks']=e.code; break
            blocks.append(x); cursor=x.get('previousblockhash')
            if not cursor: break
        pool=None
        try: pool=rpc('getrawmempool',True)
        except RPCError as e: errors['pool']=e.code
        result={'tip':tip,'height':b['blocks'],'headers':b.get('headers'),'ibd':b.get('initialblockdownload'),'difficulty':b.get('difficulty'),'chain':b.get('chain'),'blocks':blocks,'pool_count':len(pool) if pool is not None else None,'pool':None if pool is None else {k:{f:v.get(f) for f in ('vsize','weight','fees','depends','spentby','time')} for k,v in list(pool.items())[:200]},'template':None,'errors':errors,'timestamp':int(time.time())}
        try:
            if not allow_template: raise RPCError('template_disabled')
            if b.get('initialblockdownload'): raise RPCError('node_syncing')
            t=rpc('getblocktemplate',{'rules':['segwit']})
            if t.get('previousblockhash')!=tip: errors['template']='tip_changed'
            else:
                result['template']={k:t.get(k) for k in ('height','previousblockhash','bits','target','curtime','coinbasevalue','weightlimit','sizelimit')}
                result['template']['transaction_count']=len(t.get('transactions',[]))
                result['template']['transactions']=[{k:x.get(k) for k in ('txid','hash','fee','weight','depends')} for x in t.get('transactions',[])[:200]]
        except RPCError as e: errors['template']=e.code
        if rpc('getbestblockhash')!=tip: raise RPCError('tip_changed')
        cached=result; cached_at=time.monotonic(); return result
from mining_agent import Agent, MiningError, config_path
import stratum_setup
import lan_setup
from mining_history import Index, path_for
HISTORY=None
PUBLIC_HISTORY=None
def history_index(public=False):
    global HISTORY,PUBLIC_HISTORY
    with HISTORY_INIT_LOCK:
        current=PUBLIC_HISTORY if public else HISTORY
        path=path_for(COOKIE,public)
        if current is None or current.path!=path:
            current=Index(path,rpc,public)
            if public:PUBLIC_HISTORY=current
            else:HISTORY=current
        return current
HISTORY_INIT_LOCK=threading.Lock()
def local_attribution(blockhash):
    try:return history_index().attribution(blockhash)
    except Exception:return None
def record_mined(blockhash,mode,worker=None):
    history_index().record(blockhash,mode,worker)
from mining_network import Publisher, reports, summary
PUBLISHER=None

def mining_report_snapshot(chain):
    try:
        data=rpc('getminingnetwork')
        supported=isinstance(data,dict) and isinstance(data.get('reports'),list)
        if not supported:data={};supported=None
    except RPCError as e:
        data={};supported=False if e.code==-32601 else None
    chain=chain if isinstance(chain,dict) else {}
    rows=reports(data,chain.get('bestblockhash'))
    tip=chain.get('bestblockhash');height=chain.get('blocks')
    # Detect tip races; do not present totals for a stale local tip.
    if isinstance(tip,str) and safe('getbestblockhash')!=tip:tip=None;height=None
    return rows,summary(rows,tip,height,supported),data,supported

def network_activity(public=False):
    peers=rpc("getpeerinfo"); net=safe("getnetworkinfo") or {}
    result={"connections":net.get("connections",len(peers)),"peers":[],"local":None,"scope":"selected node connections only"}
    if not public:
        result["peers"]=[{"id":p.get("id"),"network":p.get("network"),"height":p.get("synced_blocks"),"inbound":p.get("inbound"),"mining":"unknown"} for p in peers[:200]]
        a=MINING.status(True);st=a.get("stats",{});workers=a.get("workers",[])
        result["local"]={"miner_id":history_index().miner_id(),"running":a["running"],"mode":a.get("mode"),"sha_hps":st.get("sha_hps"),"rx_hps":st.get("rx_hps"),"workers":sum(bool(w.get("online")) for w in workers),"asic_workers":sum(bool(w.get("online")) for w in a.get("asic_devices",[])),"asic_share_hps":sum(w.get("share_hps") or 0 for w in a.get("asic_devices",[]) if w.get("online")) if a.get("mode")=="asic_multi" else None,"source":"local managed agent only"}
    # Remote data comes only from the Core signature-verifying relay.
    chain=safe('getblockchaininfo') or {}
    result['reports'],result['summary'],data,result['relay_supported']=mining_report_snapshot(chain)
    result['scope']='signed reports observed through compatible P2P peers; not global census'
    if not public:
        result['node_id']=data.get('node_id') or None
        result['settings']=PUBLISHER.status() if PUBLISHER else {'enabled':True,'required':True,'name':'BTCN2 Miner','publishing':False}
    else:
        # Gateway may display already-public remote reports, never private agent data.
        for row in result['reports']:row.pop('local',None)
    return result
MINING=Agent(rpc,COOKIE,PORT,lambda method,*args: rpc(method,*args,timeout=180),on_mined=record_mined)
# One-time launcher grants and per-tab sessions. Never expose the agent's master token.
AUTH_LOCK=threading.Lock()
GRANTS={}
SESSIONS={}
GRANT_TTL=90
SESSION_TTL=8*3600

def prune_auth():
    now=time.monotonic()
    for store in (GRANTS,SESSIONS):
        for k in list(store):
            if store[k]<=now: del store[k]

def issue_grant():
    with AUTH_LOCK:
        prune_auth()
        if SHUTTING_DOWN or MINING.token is None: raise MiningError('Local mining controls disabled')
        if len(GRANTS)>=64: raise MiningError('Too many pending launch grants')
        grant=secrets.token_urlsafe(32);GRANTS[grant]=time.monotonic()+GRANT_TTL
        return grant

def exchange_grant(grant):
    with AUTH_LOCK:
        prune_auth()
        if SHUTTING_DOWN or MINING.token is None or not isinstance(grant,str) or grant not in GRANTS: return None
        del GRANTS[grant]
        if len(SESSIONS)>=128: return None
        session=secrets.token_urlsafe(32);SESSIONS[session]=time.monotonic()+SESSION_TTL
        return session

def authorized(token):
    with AUTH_LOCK:
        prune_auth()
        return not SHUTTING_DOWN and MINING.token is not None and token in SESSIONS

def configure_rpc(port,cookie):
    global PORT,COOKIE,MINING,PUBLISHER
    PORT=port;COOKIE=Path(cookie)
    MINING=Agent(rpc,COOKIE,PORT,lambda method,*args:rpc(method,*args,timeout=180),on_mined=record_mined)
    PUBLISHER=Publisher(rpc,lambda:MINING,COOKIE.parent/"mining-network.json")
    MINING.publication_guard=PUBLISHER.prepare

# PRIV-001: release history is local-only until explicit refresh.
RELEASES_URL='https://api.github.com/repos/btcnative2/BTCN2-Core/releases?per_page=8'
RELEASES_CACHE=[]
RELEASES_LOCK=threading.Lock()
RELEASES_REFRESH_LOCK=threading.Lock()

class ReleaseRedirectDenied(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise ValueError('Release feed redirect rejected')

def cached_releases():
    with RELEASES_LOCK:
        return [dict(row) for row in RELEASES_CACHE]

def refresh_releases():
    if not RELEASES_REFRESH_LOCK.acquire(False):
        raise MiningError('Release refresh already running')
    try:
        # Only this explicit action may contact the release feed.
        opener=urllib.request.build_opener(ReleaseRedirectDenied())
        request=urllib.request.Request(
            RELEASES_URL,
            headers={'User-Agent':'BTCN2-Web','Accept':'application/json'}
        )
        with opener.open(request,timeout=10) as response:
            body=response.read(1048577)
        if len(body)>1048576:
            raise ValueError('Release feed too large')
        rows=json.loads(body)
        if not isinstance(rows,list):
            raise ValueError('Invalid release feed')
        result=[]
        for row in rows[:8]:
            if not isinstance(row,dict):
                continue
            url=row.get('html_url')
            if not isinstance(url,str):
                continue
            if not url.startswith('https://github.com/btcnative2/BTCN2-Core/releases/'):
                continue
            result.append({
                k:row.get(k) if isinstance(row.get(k),str) else ''
                for k in ('name','tag_name','html_url','published_at')
            })
        with RELEASES_LOCK:
            RELEASES_CACHE[:]=result
        return cached_releases()
    finally:
        RELEASES_REFRESH_LOCK.release()

HEX=re.compile(r'^[0-9a-fA-F]{64}$')
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(PUBLIC),**kw)
    def end_headers(self):
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; manifest-src 'self'; worker-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"); self.send_header('Referrer-Policy','no-referrer'); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); super().end_headers()
    def reply_json(self,code,payload):
        body=json.dumps(payload).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_POST(self):
        global SHUTTING_DOWN
        if self.path in ('/api/lifecycle/shutdown','/api/lifecycle/grant'):
            # Launcher-only endpoint, not accessible to ordinary browser scripts.
            token=self.headers.get('X-BTCN2-Lifecycle-Token','')
            if (self.headers.get('Host')!=f'127.0.0.1:{WEB_PORT}' or self.headers.get('Origin') is not None or self.headers.get('Sec-Fetch-Site') is not None or not LIFECYCLE_TOKEN or not hmac.compare_digest(token,LIFECYCLE_TOKEN)):
                return self.reply_json(403,{'error':'Local launcher authorization required'})
            if self.path.endswith('/grant'):
                try:return self.reply_json(200,{'data':{'grant':issue_grant()}})
                except MiningError as e:return self.reply_json(409,{'error':str(e)})
            with MINING.lock:
                if MINING._running():return self.reply_json(409,{'error':'Stop the active miner first'})
                SHUTTING_DOWN=True;MINING.token=None
                with AUTH_LOCK:GRANTS.clear();SESSIONS.clear()
            try:self.reply_json(200,{'data':{'stopping':True}})
            finally:threading.Thread(target=self.server.shutdown,daemon=True).start()
            return
        host=self.headers.get('Host','')
        if host not in (f'127.0.0.1:{WEB_PORT}',f'localhost:{WEB_PORT}') or self.headers.get('Origin')!='http://'+host or self.headers.get('Sec-Fetch-Site') not in (None,'same-origin'):
            return self.reply_json(403,{'error':'Local same-origin requests only'})
        if self.path not in ('/api/mining/start','/api/mining/rebalance','/api/mining/stop','/api/mining/session','/api/mining/stratum/setup','/api/mining/lan/setup','/api/community/start','/api/community/stop','/api/community/send','/api/mining-network/settings','/api/releases/refresh'):return self.reply_json(404,{'error':'Unknown action'})
        if self.path!='/api/mining/session' and not authorized(self.headers.get('X-BTCN2-Mining-Token','')):return self.reply_json(403,{'error':'Local session authorization required'})
        try:
            if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError()
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4096:raise ValueError()
            self.connection.settimeout(5)
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict):raise ValueError()
            if self.path.endswith('/session'):
                if set(data)!={'grant'} or not isinstance(data['grant'],str):raise ValueError()
                session=exchange_grant(data['grant'])
                return self.reply_json(200,{'data':{'token':session}}) if session else self.reply_json(403,{'error':'Launch authorization expired or invalid. Open Web again from Qt or Start.cmd.'})
            if self.path=='/api/releases/refresh':
                if set(data)!={'consent'} or data['consent'] is not True:
                    return self.reply_json(400,{'error':'Explicit Internet consent required'})
                if SHUTTING_DOWN or not authorized(self.headers.get('X-BTCN2-Mining-Token','')):
                    return self.reply_json(403,{'error':'Local session authorization required'})
                try:
                    return self.reply_json(200,{'data':refresh_releases()})
                except MiningError as e:
                    return self.reply_json(409,{'error':str(e)})
                except Exception:
                    return self.reply_json(503,{'error':'Release feed unavailable. Cached history retained.'})
            if self.path=='/api/mining-network/settings':
                if PUBLISHER is None or SHUTTING_DOWN:raise MiningError('Publisher unavailable')
                try:return self.reply_json(200,{'data':PUBLISHER.configure(data)})
                except ValueError as e:raise MiningError(str(e)) from e
            if self.path.startswith('/api/community/'):
                if SHUTTING_DOWN or not authorized(self.headers.get('X-BTCN2-Mining-Token','')):return self.reply_json(403,{'error':'Local session authorization required'})
                try:
                    if self.path.endswith('/start') or self.path.endswith('/stop'):
                        if data:raise ValueError('Invalid Community request.')
                        result=rpc('setcommunityenabled',self.path.endswith('/start'))
                    else:
                        if set(data)!={'text'} or not isinstance(data['text'],str) or not data['text'].strip() or len(data['text'].encode('utf-8'))>1024:raise ValueError('Enter 1–1024 UTF-8 bytes of plain text.')
                        result=rpc('sendcommunitymessage',data['text'])
                    return self.reply_json(200,{'data':dict(result,supported=True)})
                except RPCError as e:
                    if e.code==-32601:return self.reply_json(409,{'error':'Core Community relay is not installed. Update the Core build first.'})
                    allowed={'Join Community first.','Enter 1–1024 UTF-8 bytes of plain text.','Rate limit: 3 messages/minute.','Signing failed.','Community cache or message limit reached.','Community save pending; refresh history before retrying.','Community storage unavailable. Check disk space, permissions and database; restart Core.','Community storage not initialized.','Duplicate Community message.'}
                    return self.reply_json(400 if e.code==-8 else 503,{'error':e.detail if isinstance(e.detail,str) and e.detail in allowed else 'Community RPC unavailable or rejected.'})
                except (ValueError,UnicodeError) as e:return self.reply_json(400,{'error':'Invalid Community request or text.'})
            if self.path.endswith('/lan/setup'):
                with MINING.lock:
                    if SHUTTING_DOWN or not authorized(self.headers.get('X-BTCN2-Mining-Token','')):raise MiningError('Session no longer authorized.')
                    try:result=lan_setup.action(config_path().with_name('distributed.json'),data,MINING._running())
                    except lan_setup.SetupError as e:raise MiningError(str(e)) from e
                return self.reply_json(200,{'data':result})
            if self.path.endswith('/stratum/setup'):
                if data:raise ValueError()
                try:result=stratum_setup.describe(config_path())
                except stratum_setup.SetupError as e:raise MiningError(str(e)) from e
                return self.reply_json(200,{'data':result})
            if self.path.endswith('/rebalance'):
                if set(data)!={'threads','rx','auto'}:raise ValueError()
                with MINING.lock:
                    if SHUTTING_DOWN or not authorized(self.headers.get('X-BTCN2-Mining-Token','')):raise MiningError('Session no longer authorized.')
                    result=MINING.rebalance(data['threads'],data['rx'],data['auto'])
                return self.reply_json(200,{'data':result})
            if self.path.endswith('/start'):
                if not {'address'}<=set(data)<={'address','password','mode','allow_stalled','threads','stratum','hybrid'}:raise ValueError()
                with MINING.lock:
                    if SHUTTING_DOWN or not authorized(self.headers.get('X-BTCN2-Mining-Token','')):raise MiningError('Web backend is shutting down or session locked.')
                    if PUBLISHER is None or MINING.publication_guard is None:raise MiningError('Mandatory mining publication service unavailable.')
                    result=MINING.start(data['address'],data.get('password',''),data.get('mode','asic'),data.get('allow_stalled',False),data.get('threads',1),data.get('stratum'),data.get('hybrid'))
            else:
                if data:raise ValueError()
                result=MINING.stop()
            return self.reply_json(200,{'data':result})
        except MiningError as e:return self.reply_json(409,{'error':str(e)})
        except (ValueError,TypeError,OSError):return self.reply_json(400,{'error':'Invalid request or local configuration'})
        except Exception:return self.reply_json(503,{'error':'Mining action failed'})
    def do_HEAD(self):
        self.send_error(405)
    def do_GET(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{WEB_PORT}', f'localhost:{WEB_PORT}') or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            self.send_error(403); return
        u=urlsplit(self.path)
        if not u.path.startswith('/api/'):
            if u.path not in ('/','/index.html','/home.css','/explorer.css','/live.js','/transport.js','/gateways.json','/manifest.webmanifest','/sw.js','/logo-192.png','/logo-512.png','/mining.css','/mining.js','/history.js','/history.css','/community.js','/community.css'): self.send_error(404); return
            return super().do_GET()
        try:
            args=parse_qs(u.query); q=args.get('q',[''])[0]; endpoint=u.path[5:]
            if endpoint=='version': result={'version':FRONTEND_VERSION,'rpc_port':PORT,'service':'BTCN2-Web','api_version':1,'update_status':UPDATE_STATUS,'backend_version':BACKEND_VERSION,'backend_build':BACKEND_BUILD,'build':FRONTEND_BUILD,'instance_id':INSTANCE_ID,'lifecycle_api':1 if LIFECYCLE_TOKEN else 0,'mining_enabled':MINING.token is not None,'shutting_down':SHUTTING_DOWN}
            elif endpoint=='community/status':
                if not authorized(self.headers.get('X-BTCN2-Mining-Token','')):return self.reply_json(403,{'error':'Open Web from Qt or Start.cmd to authorize Community.'})
                try:result=dict(rpc('getcommunityinfo'),supported=True)
                except RPCError as e:
                    if e.code!=-32601:raise
                    result={'supported':False,'running':False,'compatible_peers':0,'connected_peers':0,'sender':'','messages':[]}
            elif endpoint=='community/history':
                if not authorized(self.headers.get('X-BTCN2-Mining-Token','')):return self.reply_json(403,{'error':'Open Web from Qt or Start.cmd to authorize Community.'})
                before=args.get('before',['0'])[0]
                if not re.fullmatch(r'[0-9]{1,18}',before):raise ValueError('Invalid Community history cursor.')
                result=rpc('getcommunityhistory',int(before))
            elif endpoint=='mining/status': result=MINING.status(authorized(self.headers.get('X-BTCN2-Mining-Token','')))
            elif endpoint=='status': result=status()
            elif endpoint=='live':
                result=dict(live_snapshot());result['blocks']=[dict(b,miner=local_attribution(b['hash'])) for b in result['blocks']]
            elif endpoint=='block-history':
                result=block_history(q);result['blocks']=[dict(b,miner=local_attribution(b['hash'])) for b in result['blocks']]
            elif endpoint=='mining-history': result=history_index().query(args.get('period',['all'])[0],int(args.get('offset',['0'])[0]),q)
            elif endpoint=='mining-network': result=network_activity()
            elif endpoint=='mining-attribution':
                if not HEX.fullmatch(q):raise ValueError('Invalid block hash')
                result=history_index().attribution(q)
            elif endpoint=='block':
                if q.isdecimal() and len(q)<12: q=rpc('getblockhash',int(q))
                if not HEX.fullmatch(q): raise ValueError('Enter a block height or 64-character hash.')
                result=rpc('getblock',q,2);result['miner']=local_attribution(result['hash']) if result.get('hash') else None
            elif endpoint=='tx':
                bh=args.get('block',[''])[0]
                if not HEX.fullmatch(q) or (bh and not HEX.fullmatch(bh)): raise ValueError('Enter a valid transaction ID.')
                result=rpc('getrawtransaction',q,True,*([bh] if bh else []))
            elif endpoint=='mempool': result=rpc('getrawmempool')[:200]
            elif endpoint=='releases':
                result=cached_releases()
            else: raise ValueError('Unknown endpoint')
            code=200; payload={'data':result}
        except RPCError as e: code=503; payload={'error':'RPC unavailable or request rejected: '+str(e.code),'rpc_code':e.code}
        except ValueError as e: code=400; payload={'error':str(e)}
        except Exception: code=503; payload={'error':'Data unavailable. Check node or requested identifier.'}
        data=json.dumps(payload).encode(); self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    import launcher,sys
    sys.exit(launcher.main())
