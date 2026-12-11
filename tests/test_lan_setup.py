import base64,hashlib,io,json,socket,tempfile,threading,unittest,urllib.request,urllib.error,zipfile
from pathlib import Path
from unittest.mock import Mock,patch
from http.server import ThreadingHTTPServer
import lan_setup as s, server, distributed as d
from lan_worker import call

def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));return sock.getsockname()[1]

class LANSetupTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.path=Path(tmp.name)/'distributed.json';self.port=free_port()
    def create(self):return s.action(self.path,{'action':'create','listen':'127.0.0.1','port':self.port,'name':'CPU-01'})
    def test_create_and_package(self):
        r=self.create();secret=r['enrollment']['worker_key'];cfg=json.loads(self.path.read_text());self.assertEqual(cfg['workers']['CPU-01'],hashlib.sha256(secret.encode()).hexdigest());self.assertNotIn(secret,self.path.read_text());self.assertNotIn('worker_key',s.describe(self.path));self.assertNotIn('key',s.describe(self.path))
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(r['enrollment']['zip_base64']))) as z:
            self.assertEqual(set(z.namelist()),{'worker.json','lan_worker.py','cpu_v3.py','parallel_sha.py','Start-Worker.cmd','README.txt'});self.assertTrue(all(secret.encode() not in z.read(n) for n in z.namelist()));self.assertEqual(json.loads(z.read('worker.json'))['port'],self.port)
        self.assertNotIn('worker_key',s.action(self.path,{'action':'download','name':'CPU-01'}))
    def test_roster_and_rotate(self):
        first=self.create()['enrollment']['worker_key'];added=s.action(self.path,{'action':'add','name':'CPU-02'});self.assertEqual(added['workers'],['CPU-01','CPU-02']);new=s.action(self.path,{'action':'rotate','name':'CPU-01'})['enrollment']['worker_key'];_,_,keys,_=d.load_config(self.path);c=d.Coordinator(keys);self.assertFalse(c.authorize('CPU-01',first));self.assertTrue(c.authorize('CPU-01',new));self.assertEqual(s.action(self.path,{'action':'remove','name':'CPU-02'})['workers'],['CPU-01']);
        with self.assertRaises(s.SetupError):s.action(self.path,{'action':'remove','name':'CPU-01'})
    def test_running_read_only(self):
        self.create();before=self.path.read_bytes()
        for action in [{'action':'add','name':'B'},{'action':'rotate','name':'CPU-01'},{'action':'save','listen':'127.0.0.1','port':free_port()}]:
            with self.assertRaises(s.SetupError):s.action(self.path,action,True)
        self.assertEqual(self.path.read_bytes(),before);self.assertTrue(s.action(self.path,{'action':'describe'},True)['saved']);self.assertIn('zip_base64',s.action(self.path,{'action':'download','name':'CPU-01'},True))
    def test_invalid_and_port_conflict(self):
        for ip,name in [('0.0.0.0','A'),('8.8.8.8','A'),('127.0.0.1','../A')]:
            with self.assertRaises(s.SetupError):s.action(self.path,{'action':'create','listen':ip,'port':self.port,'name':name})
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',self.port));sock.listen()
            with self.assertRaises(s.SetupError):self.create()
        self.assertFalse(self.path.exists())
    def test_preserve_identity_on_save(self):
        self.create();old=json.loads(self.path.read_text());port=free_port();s.action(self.path,{'action':'save','listen':'127.0.0.1','port':port});new=json.loads(self.path.read_text());self.assertEqual(new['cert'],old['cert']);self.assertEqual(new['workers'],old['workers']);self.assertEqual(new['port'],port)
        with self.assertRaises(s.SetupError):self.create()
    def test_tls_worker_from_download(self):
        a=self.create()['enrollment'];b=s.action(self.path,{'action':'add','name':'CPU-02'})['enrollment'];ip,port,keys,ctx=d.load_config(self.path);c=d.Coordinator(keys);c.install(bytes(81),(1<<256)-1,'0'*64,18924)
        with d.LANServer((ip,port),c,ctx) as http:
            thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
            def cfg(e):
                with zipfile.ZipFile(io.BytesIO(base64.b64decode(e['zip_base64']))) as z:return json.loads(z.read('worker.json'))
            try:
                one=call(cfg(a),a['worker_key'],'/work',{'threads':4});two=call(cfg(b),b['worker_key'],'/work',{'threads':8});self.assertEqual(one['start']+one['count'],two['start']);self.assertEqual([r['threads_reported'] for r in c.snapshot()],[4,8]);self.assertTrue(all(r['online'] for r in c.snapshot()))
                with self.assertRaises(ValueError):call(cfg(a),b['worker_key'],'/work',{})
            finally:http.shutdown();thread.join()
    def test_authenticated_http(self):
        agent=server.Agent(Mock(),Path('/missing'),19431);agent.enable();token='valid-session';
        with ThreadingHTTPServer(('127.0.0.1',0),server.Handler) as h,patch.object(server,'WEB_PORT',h.server_port),patch.object(server,'MINING',agent),patch.object(server,'SESSIONS',{token:float('inf')}),patch.object(server,'config_path',return_value=self.path.with_name('mining.json')):
            t=threading.Thread(target=h.serve_forever,daemon=True);t.start();url=f'http://127.0.0.1:{h.server_port}'
            def post(origin,auth,data):
                req=urllib.request.Request(url+'/api/mining/lan/setup',json.dumps(data).encode(),{'Content-Type':'application/json','Origin':origin,'X-BTCN2-Mining-Token':auth})
                try:
                    with urllib.request.urlopen(req,timeout=10) as r:return r.status,json.load(r)
                except urllib.error.HTTPError as e:return e.code,{}
            try:
                self.assertEqual(post('https://evil.example',token,{'action':'describe'})[0],403);self.assertEqual(post(url,'bad',{'action':'describe'})[0],403);self.assertEqual(post(url,token,{'action':'create','listen':'127.0.0.1','port':self.port,'name':'CPU-01'})[0],200)
                with patch.object(agent,'_running',return_value=True):self.assertEqual(post(url,token,{'action':'rotate','name':'CPU-01'})[0],409)
            finally:h.shutdown();t.join()
    def test_coverage(self):
        with patch.object(d.time,'monotonic',return_value=100) as clock:
            c=d.Coordinator({'A':'a'*64});c.activity('waiting_ticket');clock.return_value=130;c.install(bytes(81),1,'0'*64,18924);clock.return_value=160;snap=c.capacity();self.assertEqual(snap['coverage_pct'],50);self.assertEqual(snap['ticket_wait_seconds'],30);self.assertEqual(snap['status'],'insufficient')
