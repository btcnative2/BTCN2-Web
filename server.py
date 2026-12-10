import os,json,urllib.request,urllib.error,base64,re,threading,time
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs
ROOT=Path(__file__).resolve().parent
PUBLIC=ROOT/'public'
GENESIS='0000004cba78c3e592e47b5d9b2dc974f39e943f9ff1896cd962271c2593effb'
FRONTEND_VERSION="0.6.0"
UPDATE_STATUS="Bundled frontend"
COOKIE=Path(os.environ.get('BTCN2_COOKIE',str(Path(os.environ.get('LOCALAPPDATA',str(Path.home()))) / 'BTCNative2-V4.1' / '.cookie')))
PORT=int(os.environ.get('BTCN2_RPC_PORT','19431'))
WEB_PORT=int(os.environ.get('BTCN2_WEB_PORT','19480'))
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))
class RPCError(Exception):
    def __init__(self,code): self.code=code; super().__init__(str(code))
def rpc(method,*params):
    try: auth=base64.b64encode(COOKIE.read_bytes().strip()).decode()
    except OSError: raise RPCError('cookie_missing')
    req=urllib.request.Request(f'http://127.0.0.1:{PORT}/',json.dumps(dict(jsonrpc='1.0',id='web',method=method,params=params)).encode(),{'Authorization':'Basic '+auth,'Content-Type':'application/json'})
    try:
        with OPENER.open(req,timeout=8) as r: j=json.load(r)
    except urllib.error.HTTPError as e:
        if e.code==401: raise RPCError('auth_failed')
        try: j=json.load(e)
        except Exception: raise RPCError('http_'+str(e.code))
    except (OSError,ValueError): raise RPCError('rpc_unreachable')
    if j.get('error'): raise RPCError(j['error'].get('code','rpc_error'))
    return j['result']
def safe(method,*args):
    try: return rpc(method,*args)
    except Exception: return None
def status():
    b=rpc('getblockchaininfo'); n=safe('getnetworkinfo') or {}; m=safe('getmempoolinfo')
    return {'chain':b,'genesis':rpc('getblockhash',0),'connections':n.get('connections'),'version':n.get('subversion'),'mempool':m,'hashrate':safe('getnetworkhashps')}
lock=threading.Lock(); cached=None; cached_at=0
def live_snapshot(allow_template=True):
    global cached,cached_at
    with lock:
        if cached is not None and time.monotonic()-cached_at<4: return cached
        b=rpc('getblockchaininfo'); tip=b['bestblockhash']; blocks=[]; cursor=tip; errors={}
        for _ in range(8):
            try: x=rpc('getblock',cursor,1)
            except RPCError as e: errors['blocks']=e.code; break
            blocks.append({k:x.get(k) for k in ('hash','height','time','nTx','size','weight','previousblockhash')}); cursor=x.get('previousblockhash')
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
HEX=re.compile(r'^[0-9a-fA-F]{64}$')
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(PUBLIC),**kw)
    def log_message(self, format, *args): pass
    def end_headers(self):
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; manifest-src 'self'; worker-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"); self.send_header('Referrer-Policy','no-referrer'); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); super().end_headers()
    def do_HEAD(self):
        self.send_error(405)
    def do_GET(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{WEB_PORT}', f'localhost:{WEB_PORT}') or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            self.send_error(403); return
        u=urlsplit(self.path)
        if len(self.path)>512:
            self.send_error(414); return
        if not u.path.startswith('/api/'):
            if u.path not in ('/','/index.html','/home.css','/explorer.css','/live.js','/transport.js','/gateways.json','/manifest.webmanifest','/sw.js','/logo-192.png','/logo-512.png'): self.send_error(404); return
            return super().do_GET()
        try:
            args=parse_qs(u.query); q=args.get('q',[''])[0]; endpoint=u.path[5:]
            if endpoint=='version': result={'version':FRONTEND_VERSION,'rpc_port':PORT,'service':'BTCN2-Web','api_version':1,'genesis':GENESIS,'update_status':UPDATE_STATUS}
            elif endpoint=='status': result=status()
            elif endpoint=='live': result=live_snapshot()
            elif endpoint=='block':
                if q.isdecimal() and len(q)<12: q=rpc('getblockhash',int(q))
                if not HEX.fullmatch(q): raise ValueError('Enter a block height or 64-character hash.')
                result=rpc('getblock',q,2)
            elif endpoint=='tx':
                bh=args.get('block',[''])[0]
                if not HEX.fullmatch(q) or (bh and not HEX.fullmatch(bh)): raise ValueError('Enter a valid transaction ID.')
                result=rpc('getrawtransaction',q,True,*([bh] if bh else []))
            elif endpoint=='mempool': result=rpc('getrawmempool')[:200]
            elif endpoint=='releases':
                with urllib.request.urlopen(urllib.request.Request('https://api.github.com/repos/btcnative2/BTCN2-Core/releases?per_page=8',headers={'User-Agent':'BTCN2-Web'}),timeout=10) as r: result=[{k:x.get(k) for k in ('name','tag_name','html_url','published_at')} for x in json.load(r)]
            else: raise ValueError('Unknown endpoint')
            code=200; payload={'data':result}
        except RPCError as e: code=503; payload={'error':'RPC unavailable or request rejected: '+str(e.code),'rpc_code':e.code}
        except ValueError as e: code=400; payload={'error':str(e)}
        except Exception: code=503; payload={'error':'Data unavailable. Check node or requested identifier.'}
        data=json.dumps(payload).encode(); self.send_response(code); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
if __name__=='__main__':
    print(f'BTCN2 Web V0.6 | http://127.0.0.1:{WEB_PORT} | RPC {PORT}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',WEB_PORT),Handler).serve_forever()
