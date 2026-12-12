"""Read-only public data gateway. Bind loopback; deploy behind a TLS reverse proxy.
Use a dedicated wallet-disabled node and reverse-proxy rate/connection limits.
"""
import argparse, json, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import server as core

LIMIT=4*1024*1024
HEX=core.HEX

def fields(x, names): return {k:x[k] for k in names.split() if k in x}
def query(path, genesis, template=False):
    u=urlsplit(path); a=parse_qs(u.query, max_num_fields=3); q=a.get('q',[''])[0]; bh=a.get('block',[''])[0]
    if u.path=='/api/version': return {'service':'BTCN2-Public-Gateway','api_version':1,'version':'0.9.5','chain':'main','genesis':genesis}
    if u.path=='/api/status':
        b=core.rpc('getblockchaininfo'); assert_main(b)
        n=core.safe('getnetworkinfo') or {}; m=core.safe('getmempoolinfo') or {}
        return {'chain':fields(b,'chain blocks headers bestblockhash chainwork difficulty initialblockdownload verificationprogress randomx_background_height'),'connections':n.get('connections'),'mempool':fields(m,'size bytes usage'),'hashrate':core.safe('getnetworkhashps'),'mining_summary':core.mining_report_snapshot(b)[1]}
    if u.path=='/api/live':
        result=core.live_snapshot(allow_template=template); assert_main(result);return result
    if u.path=='/api/mining-history':
        assert_main(core.rpc('getblockchaininfo'));return core.history_index(True).query(a.get('period',['all'])[0],int(a.get('offset',['0'])[0]),q)
    if u.path=='/api/mining-network':
        assert_main(core.rpc('getblockchaininfo'));return core.network_activity(True)
    if u.path=='/api/block-history':
        assert_main(core.rpc('getblockchaininfo'));return core.block_history(q)
    if u.path=='/api/block':
        if q.isdecimal() and len(q)<10:q=core.rpc('getblockhash',int(q))
        if not HEX.fullmatch(q):raise ValueError('Invalid block identifier')
        b=core.rpc('getblock',q,2)
        return fields(b,'hash confirmations height version versionHex merkleroot time mediantime nonce bits difficulty chainwork nTx previousblockhash nextblockhash size strippedsize weight tx')
    if u.path=='/api/tx':
        if not HEX.fullmatch(q) or (bh and not HEX.fullmatch(bh)):raise ValueError('Invalid transaction identifier')
        return fields(core.rpc('getrawtransaction',q,True,*([bh] if bh else [])),'txid hash version size vsize weight locktime vin vout blockhash confirmations time blocktime in_active_chain')
    if u.path=='/api/mempool':return core.rpc('getrawmempool')[:200]
    raise LookupError('Unknown endpoint')

def assert_main(b):
    if b.get('chain')!='main':raise core.RPCError('wrong_chain')

class Gateway(BaseHTTPRequestHandler):
    # Fixed bound, separate from wallet backend. Reverse proxy must enforce public rate limits.
    slots=threading.BoundedSemaphore(4)
    def log_message(self,fmt,*args): pass
    def reply(self,status,payload):
        body=json.dumps(payload,separators=(',',':')).encode()
        if len(body)>LIMIT:status=413;body=b'{"error":"Public response too large; use a local full node"}'
        self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Vary','Origin')
        if self.headers.get('Origin')==self.server.origin:self.send_header('Access-Control-Allow-Origin',self.server.origin)
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if self.headers.get('Origin') not in (None,self.server.origin):return self.reply(403,{'error':'Origin not allowed'})
        if len(self.path)>512:return self.reply(414,{'error':'Request too long'})
        if not self.slots.acquire(False):return self.reply(429,{'error':'Gateway busy'})
        try:
            self.reply(200,{'data':query(self.path,self.server.genesis,self.server.template)})
        except ValueError:self.reply(400,{'error':'Invalid request'})
        except LookupError:self.reply(404,{'error':'Unknown endpoint'})
        except core.RPCError as e:self.reply(503,{'error':'Node data unavailable','rpc_code':e.code})
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:self.reply(503,{'error':'Gateway unavailable'})
        finally:self.slots.release()
    def do_POST(self):self.reply(405,{'error':'Read-only API'})

def main():
    p=argparse.ArgumentParser();p.add_argument('--origin',required=True);p.add_argument('--genesis',required=True);p.add_argument('--port',type=int,default=19481);p.add_argument('--template',action='store_true');a=p.parse_args()
    u=urlsplit(a.origin)
    if u.scheme!='https' or not u.hostname or u.path or u.query or u.fragment or u.username or u.password:p.error('Origin must be exact HTTPS site origin, without path')
    if not HEX.fullmatch(a.genesis):p.error('Expected mainnet genesis hash required')
    assert_main(core.rpc('getblockchaininfo'))
    if core.rpc('getblockhash',0)!=a.genesis:p.error('Genesis mismatch')
    with ThreadingHTTPServer(('127.0.0.1',a.port),Gateway) as h:
        h.origin=a.origin;h.genesis=a.genesis;h.template=a.template
        print(f'Public gateway on loopback port {a.port}; HTTPS reverse proxy required',flush=True);h.serve_forever()
if __name__=='__main__':main()
