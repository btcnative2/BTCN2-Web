import hashlib,threading,time,tempfile,subprocess,ssl,shutil,unittest
from pathlib import Path
from distributed import Coordinator,LANServer,DistributedError
from lan_worker import call
from cpu_v3 import WorkerError
class DistributedTests(unittest.TestCase):
    def setUp(self):
        self.keys={'A':'a'*40,'B':'b'*40};self.c=Coordinator({n:hashlib.sha256(v.encode()).hexdigest() for n,v in self.keys.items()});self.b=bytes(81);self.c.install(self.b,(1<<256)-1,'0'*64,18924)
    def test_nonoverlap(self):
        a=self.c.get('A');b=self.c.get('B');self.assertEqual(a['start']+a['count'],b['start']);self.assertIsNone(self.c.get('A'));self.c.report('A',dict(job=a['job'],lease=a['lease'],attempts=a['count'],nonce=None));self.assertGreaterEqual(self.c.get('A')['start'],b['start']+b['count'])
    def test_solution(self):
        a=self.c.get('A');d=dict(job=a['job'],lease=a['lease'],attempts=1,nonce=a['start']);self.assertEqual(self.c.report('A',d),'solution_received');self.assertEqual(self.c.state()[0],0);self.assertIsNone(self.c.get('B'));self.assertEqual(self.c.report('A',d),'stale')
    def test_invalid_pow(self):
        self.c.clear();self.c.install(b'\x01'+self.b[1:],1,'0'*64,18924);a=self.c.get('A');d=dict(job=a['job'],lease=a['lease'],attempts=1,nonce=a['start']);
        with self.assertRaises(DistributedError):self.c.report('A',d)
    def test_stale(self):
        a=self.c.get('A');self.c.clear();self.assertEqual(self.c.report('A',dict(job=a['job'],lease=a['lease'],attempts=0,nonce=None)),'stale')
        with self.assertRaises(WorkerError):self.c.install(self.b,1,'0'*64,18924)
    def test_expiry(self):
        a=self.c.get('A');self.c.leases['A']['expiry']=time.monotonic()-1;b=self.c.get('A');self.assertGreaterEqual(b['start'],a['start']+a['count'])
    @unittest.skipUnless(shutil.which('openssl'),'OpenSSL required')
    def test_tls(self):
        with tempfile.TemporaryDirectory() as tmp:
            cert=Path(tmp)/'cert';key=Path(tmp)/'key';subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=local','-keyout',str(key),'-out',str(cert)],check=True,capture_output=True)
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key);http=LANServer(('127.0.0.1',0),self.c,ctx);t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
            cfg={'host':'127.0.0.1','port':http.server_port,'worker':'A','cert_sha256':hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()}
            try:
                a=call(cfg,self.keys['A'],'/work',{});b=call(dict(cfg,worker='B'),self.keys['B'],'/work',{});self.assertEqual(a['start']+a['count'],b['start'])
                with self.assertRaises(ValueError):call(cfg,'wrong','/work',{})
                with self.assertRaises(ValueError):call(dict(cfg,cert_sha256='0'*64),self.keys['A'],'/work',{})
                self.assertEqual(call(cfg,self.keys['A'],'/report',dict(job=a['job'],lease=a['lease'],attempts=1,nonce=a['start'])),'solution_received')
            finally:http.shutdown();t.join();http.server_close()
