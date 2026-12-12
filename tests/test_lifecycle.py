import json, os, socket, subprocess, sys, tempfile, threading, time, unittest, urllib.error
from pathlib import Path
from unittest.mock import patch,Mock
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import lifecycle as l,server,launcher,updater

class LifecycleTests(unittest.TestCase):
 def test_commands(self):
  for cmd in ['"C:\\Users\\admin\\AppData\\Local\\Python\\pythoncore-3.14-64\\python.exe" server.py','"C:\\Program Files\\Python\\python.exe" "C:\\Web New\\launcher.py" --bundled','python.exe launcher.py --no-browser']:
   self.assertTrue(l.known_command({'name':'python.exe','command':cmd}),cmd)
  for cmd in ['python.exe other.py','python.exe -c "server.py"','python.exe server.py unrelated','python.exe server.py --evil']:
   self.assertFalse(l.known_command({'name':'python.exe','command':cmd}),cmd)
  self.assertFalse(l.known_command({'name':'BTCN2-Qt.exe','command':'BTCN2-Qt.exe'}))
  self.assertTrue(l.known_command({'name':'BTCN2-Web.exe','command':'"C:\\Web\\BTCN2-Web.exe" --bundled'}))
  self.assertTrue(l.known_command({'name':'BTCN2-Web.exe','command':r'C:\BTCN2Build\Web\BTCN2-Web.exe --from-qt --rpc-port 19431 --cookie-file C:\Users\Example\AppData\Local\BTCNative2-V4.1\.cookie'}))
  self.assertFalse(l.known_command({'name':'BTCN2-Web.exe','command':r'C:\Web\BTCN2-Web.exe --from-qt --evil'}))
 def test_unknown_never_stopped(self):
  with patch.object(l,'legacy_version',return_value=None),patch.object(l,'stop_legacy') as stop:
   with self.assertRaises(l.LifecycleError):l.takeover(19480,None)
   stop.assert_not_called()
 def test_legacy_running_never_stopped(self):
  p={'name':'python.exe','command':'python.exe launcher.py','pid':12,'created':'123'}
  with patch.object(l.os,'name','nt'),patch.object(l,'process_owner',return_value=p),patch.object(l,'info',return_value={'enabled':True,'running':True}),patch.object(l,'ps') as ps:
   with self.assertRaises(l.LifecycleError):l.stop_legacy(19480,'0.7.1')
   ps.assert_not_called()
 def test_legacy_verified_stop(self):
  p={'name':'python.exe','command':'python.exe server.py','pid':12,'created':'123'}
  with patch.object(l.os,'name','nt'),patch.object(l,'process_owner',return_value=p),patch.object(l,'legacy_version',return_value='0.1.0'),patch.object(l,'ps',return_value={'stopped':True}) as ps,patch.object(l,'wait_free'):
   l.stop_legacy(19480,'0.1.0');self.assertIn('Stop-Process -InputObject $p',ps.call_args.args[0]);self.assertIn('ProcessId=12',ps.call_args.args[0])
 def test_authenticated_shutdown(self):
  agent=server.Agent(Mock(),Path('/missing'),19431);agent.enable()
  with ThreadingHTTPServer(('127.0.0.1',0),server.Handler) as h,patch.object(server,'WEB_PORT',h.server_port),patch.object(server,'MINING',agent),patch.object(server,'LIFECYCLE_TOKEN','secret-test'),patch.object(server,'SHUTTING_DOWN',False):
   t=threading.Thread(target=h.serve_forever,daemon=True);t.start()
   def post(token,origin=None):
    headers={'X-BTCN2-Lifecycle-Token':token,'Content-Type':'application/json'}
    if origin:headers['Origin']=origin
    try:return json.loads(l.read_http(h.server_port,'/api/lifecycle/shutdown',headers=headers,data=b'{}'))
    except urllib.error.HTTPError as e:return e.code
   try:
    self.assertEqual(post('wrong'),403);self.assertEqual(post('secret-test','http://127.0.0.1'),403)
    with patch.object(agent,'_running',return_value=True):self.assertEqual(post('secret-test'),409)
    self.assertTrue(post('secret-test')['data']['stopping']);t.join(4);self.assertFalse(t.is_alive());self.assertIsNone(agent.token)
   finally:
    if t.is_alive():h.shutdown();t.join()
 def test_real_launcher_mode_switch(self):
  with tempfile.TemporaryDirectory() as d:
   with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
   env=dict(os.environ,LOCALAPPDATA=d,BTCN2_WEB_PORT=str(port));procs=[]
   def start(*args):
    p=subprocess.Popen([sys.executable,'launcher.py','--offline','--bundled','--no-browser',*args],cwd=launcher.ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);procs.append(p);return p
   def wait(predicate):
    until=time.monotonic()+10
    while time.monotonic()<until:
     v=l.info(port)
     if v and predicate(v):return v
     time.sleep(.1)
    self.fail('expected backend not ready')
   try:
    p=start('--read-only');v=wait(lambda v:v.get('backend_version')==updater.VERSION);self.assertFalse(v['mining_enabled'])
    dup=start('--read-only');self.assertEqual(dup.wait(timeout=10),0);self.assertEqual(l.info(port)['instance_id'],v['instance_id'])
    p2=start();v2=wait(lambda v:v.get('mining_enabled') is True);self.assertNotEqual(v2['instance_id'],v['instance_id']);self.assertEqual(p.wait(timeout=10),0)
    self.assertIn(('WEB V'+__import__('updater').VERSION).encode(),l.read_http(port,'/index.html'));self.assertIn(b'Mining Studio',l.read_http(port,'/index.html'))
    self.assertIsNone(p2.poll())
   finally:
    for p in procs:
     if p.poll() is None:p.terminate()
     p.wait(timeout=10)

 def test_resume_older_active_backend(self):
  v={'service':'BTCN2-Web','backend_version':'0.8.7','version':'0.8.7','lifecycle_api':1,'mining_enabled':True,'instance_id':'old'}
  with patch.object(l,'startup_lock'),patch.object(l,'occupied',return_value=True),patch.object(launcher,'current',return_value=v),patch.object(launcher,'same_rpc',return_value=True),patch.object(l,'info',return_value={'running':True}),patch.object(l,'takeover') as takeover,patch.object(launcher,'ThreadingHTTPServer') as http,patch.object(launcher.sys,'argv',['launcher.py','--no-browser']),patch.object(server,'configure_rpc'):
   self.assertEqual(launcher.main(),0);takeover.assert_not_called();http.assert_not_called()
