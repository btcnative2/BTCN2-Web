import unittest,sys,threading,json,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gateway as g
class GatewayTests(unittest.TestCase):
 def test_public_routes(self):
  with patch.object(g.core,'rpc',return_value={'chain':'main','blocks':18923,'private':'not public'}),patch.object(g.core,'safe',return_value={}):
   d=g.query('/api/status','a'*64);self.assertEqual(d['chain']['blocks'],18923);self.assertNotIn('private',d['chain'])
  with patch.object(g.core,'rpc') as rpc:
   for url in ['/api/dumpprivkey','/api/sendrawtransaction','/api/stop']:
    with self.assertRaises(LookupError):g.query(url,'a'*64)
   with self.assertRaises(ValueError):g.query('/api/tx?q=bad','a'*64)
   rpc.assert_not_called()
 def test_http_cors_readonly(self):
  with g.ThreadingHTTPServer(('127.0.0.1',0),g.Gateway) as srv:
   srv.origin='https://btcnative2.github.io';srv.genesis='a'*64;srv.template=False
   t=threading.Thread(target=srv.serve_forever,daemon=True);t.start();url=f'http://127.0.0.1:{srv.server_port}/api/version'
   try:
    with urllib.request.urlopen(urllib.request.Request(url,headers={'Origin':srv.origin})) as r:
     self.assertEqual(r.headers['Access-Control-Allow-Origin'],srv.origin);self.assertEqual(json.load(r)['data']['genesis'],srv.genesis)
    for req,code in [(urllib.request.Request(url,headers={'Origin':'https://evil.example'}),403),(urllib.request.Request(url,data=b'{}'),405)]:
     with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(req)
     self.assertEqual(e.exception.code,code)
   finally:srv.shutdown();t.join()
if __name__=='__main__':unittest.main()
