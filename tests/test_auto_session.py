import json, threading, time, unittest, urllib.request, urllib.error, sys
from pathlib import Path
from unittest.mock import Mock, patch
from http.server import ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server, lifecycle

class AutoSession(unittest.TestCase):
 def setUp(self):
  self.agent=server.Agent(Mock(),Path('/missing'),19431);self.master=self.agent.enable()
  self.h=ThreadingHTTPServer(('127.0.0.1',0),server.Handler);self.port=self.h.server_port
  self.url=f'http://127.0.0.1:{self.port}'
  self.patches=[patch.object(server,k,v) for k,v in {'WEB_PORT':self.port,'MINING':self.agent,'LIFECYCLE_TOKEN':'launcher-only','SHUTTING_DOWN':False,'GRANTS':{},'SESSIONS':{}}.items()]
  for p in self.patches:p.start()
  self.t=threading.Thread(target=self.h.serve_forever,daemon=True);self.t.start()
 def tearDown(self):
  self.h.shutdown();self.t.join();self.h.server_close()
  for p in reversed(self.patches):p.stop()
 def post(self,path,data,headers):
  try:
   with urllib.request.urlopen(urllib.request.Request(self.url+path,json.dumps(data).encode(),{'Content-Type':'application/json',**headers}),timeout=3) as r:return r.status,json.load(r)
  except urllib.error.HTTPError as e:return e.code,None
 def grant(self):
  code,j=self.post('/api/lifecycle/grant',{}, {'X-BTCN2-Lifecycle-Token':'launcher-only'});self.assertEqual(code,200);return j['data']['grant']
 def exchange(self,g,origin=None):return self.post('/api/mining/session',{'grant':g},{'Origin':origin or self.url})
 def test_one_time_grant(self):
  g=self.grant();code,j=self.exchange(g);self.assertEqual(code,200);token=j['data']['token'];self.assertNotEqual(token,self.master);self.assertEqual(self.exchange(g)[0],403);self.assertTrue(server.authorized(token));self.assertFalse(server.authorized(self.master));self.assertFalse(self.agent._running())
  self.assertEqual(self.post('/api/mining/stop',{}, {'Origin':self.url,'X-BTCN2-Mining-Token':token})[0],200)
 def test_cross_origin_and_bad_launcher(self):
  self.assertEqual(self.post('/api/lifecycle/grant',{}, {'X-BTCN2-Lifecycle-Token':'wrong'})[0],403)
  self.assertEqual(self.post('/api/lifecycle/grant',{}, {'X-BTCN2-Lifecycle-Token':'launcher-only','Origin':self.url})[0],403)
  g=self.grant();self.assertEqual(self.exchange(g,'https://evil.example')[0],403);self.assertEqual(self.exchange(g)[0],200)
 def test_expiry(self):
  g=self.grant();server.GRANTS[g]=time.monotonic()-1;self.assertEqual(self.exchange(g)[0],403)
  g=self.grant();_,j=self.exchange(g);t=j['data']['token'];server.SESSIONS[t]=time.monotonic()-1;self.assertFalse(server.authorized(t))
 def test_read_only(self):
  self.agent.token=None;self.assertEqual(self.post('/api/lifecycle/grant',{}, {'X-BTCN2-Lifecycle-Token':'launcher-only'})[0],409)
 def test_html_removes_manual_controls(self):
  html=lifecycle.read_http(self.port,'/index.html');self.assertNotIn(b'id="mineToken"',html);self.assertIn(b'id="mineAuth"',html)

 def test_resume_existing_miner(self):
  _,j=self.exchange(self.grant());token=j['data']['token'];self.agent.mode='asic_multi';self.agent.listen='192.168.1.193';self.agent.stratum_port=3333
  def status(t=None):
   headers={'X-BTCN2-Mining-Token':t} if t else {}
   with urllib.request.urlopen(urllib.request.Request(self.url+'/api/mining/status',headers=headers),timeout=3) as r:return json.load(r)['data']
  with patch.object(self.agent,'_running',return_value=True):
   self.assertFalse(status()['authorized']);self.assertNotIn('mode',status())
   for _ in range(2):
    s=status(token);self.assertTrue(s['authorized']);self.assertTrue(s['running']);self.assertEqual(s['mode'],'asic_multi');self.assertEqual(s['listen'],'192.168.1.193')
   _,j=self.exchange(self.grant());self.assertTrue(status(j['data']['token'])['authorized'])
  server.SESSIONS[token]=time.monotonic()-1;self.assertFalse(status(token)['authorized'])

 def test_required_publication_api(self):
  import tempfile
  from mining_network import Publisher
  with tempfile.TemporaryDirectory() as tmp:
   pub=Publisher(Mock(),lambda:self.agent,Path(tmp)/'config.json')
   _,j=self.exchange(self.grant());headers={'Origin':self.url,'X-BTCN2-Mining-Token':j['data']['token']}
   with patch.object(server,'PUBLISHER',pub):
    self.assertEqual(self.post('/api/mining-network/settings',{'enabled':False,'name':'Mine'},headers)[0],409)
    self.assertEqual(self.post('/api/mining-network/settings',{'name':'Mine'},headers)[0],200)
    self.assertEqual(self.post('/api/mining/start',{'address':'a'*25,'mode':'cpu'},headers)[0],409)
    self.assertFalse(self.agent._running())
  html=lifecycle.read_http(self.port,'/index.html');self.assertNotIn(b'id="mnPublish"',html);self.assertIn(b'Publication: Required',html)
