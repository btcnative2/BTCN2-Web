import hashlib, io, json, os, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import Mock, patch
from http.server import ThreadingHTTPServer
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import mining_agent as m, server

class AgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.cookie=self.root/'.cookie';self.cookie.write_text('fake:cookie')
        self.exe=self.root/'BTCN2-Stratum-V3.exe';self.exe.write_bytes(b'test only')
        self.genesis=m.GENESIS;self.info={'chain':'main','initialblockdownload':False,'blocks':18924,'headers':18924,'randomx_background_height':18924,'randomx_background_remaining':0,'capacity_ticket_version_next':3}
        self.rpc=Mock(side_effect=lambda method,*args: {'getblockchaininfo':self.info,'getnetworkinfo':{'connections':4},'getblockhash':self.genesis,'validateaddress':{'isvalid':True}}[method])
        self.a=m.Agent(self.rpc,self.cookie,19431);self.token=self.a.enable();self.addr='btn21q'+'a'*35;self.pw='test-password-123';self.cfg=(self.exe,'127.0.0.1',hashlib.sha256(self.exe.read_bytes()).hexdigest(),self.genesis)
    def test_tokens(self):
        self.assertTrue(self.a.authorized(self.token));self.assertFalse(self.a.authorized('wrong'));self.assertNotIn('log',self.a.status());self.assertIn('log',self.a.status(True))
    def test_ibd_and_ticket(self):
        with patch.object(m,'read_config',return_value=self.cfg),patch.object(m.subprocess,'Popen') as p:
            self.info['initialblockdownload']=True
            with self.assertRaisesRegex(m.MiningError,'IBD'):self.a.start(self.addr,self.pw)
            self.info['initialblockdownload']=False;self.info['capacity_ticket_version_next']=1
            with self.assertRaisesRegex(m.MiningError,'Ticket V3'):self.a.start(self.addr,self.pw)
            p.assert_not_called()
    def test_integrity(self):
        with patch.object(m,'read_config',return_value=(self.exe,'127.0.0.1','b'*64,self.genesis)),patch.object(m.subprocess,'Popen') as p:
            with self.assertRaisesRegex(m.MiningError,'SHA-256'):self.a.start(self.addr,self.pw)
            p.assert_not_called()
    def test_start_stop_single(self):
        proc=Mock();proc.poll.return_value=None
        with patch.object(m,'read_config',return_value=self.cfg),patch.object(m.subprocess,'Popen',return_value=proc) as launch,patch.object(m.threading,'Thread'),patch.object(m.socket,'socket'):
            s=self.a.start(self.addr,self.pw);self.assertTrue(s['running']);args,kw=launch.call_args;self.assertIn('--network',args[0]);self.assertNotIn('--allow-stalled-chain',args[0]);self.assertNotIn(self.pw,args[0]);self.assertEqual(kw['env']['BTCN2_STRATUM_PASSWORD'],self.pw);self.assertFalse(kw['shell'])
            with self.assertRaisesRegex(m.MiningError,'already running'):self.a.start(self.addr,self.pw)
            self.a.stop();proc.terminate.assert_called_once();self.a.stop();proc.terminate.assert_called_once()
    def test_wrong_chain_audit(self):
        with patch.object(m,'read_config',return_value=self.cfg),patch.object(m.subprocess,'Popen') as p:
            self.info['chain']='regtest'
            with self.assertRaisesRegex(m.MiningError,'mainnet'):self.a.start(self.addr,self.pw)
            self.info['chain']='main';self.info['randomx_background_height']=0
            with self.assertRaisesRegex(m.MiningError,'audit'):self.a.start(self.addr,self.pw)
            p.assert_not_called()
    def test_config_disallow_public_bind(self):
        p=self.root/'mining.json';p.write_text(json.dumps({'bridge_exe':str(self.exe),'sha256':self.cfg[2],'genesis':self.genesis,'listen':'0.0.0.0'}))
        with patch.object(m,'config_path',return_value=p):
            with self.assertRaises(m.MiningError):m.read_config()
            d=json.loads(p.read_text());d['listen']='192.168.1.100';p.write_text(json.dumps(d));self.assertEqual(m.read_config()[1],'192.168.1.100')

class HTTPTests(unittest.TestCase):
    def test_controls(self):
        agent=m.Agent(Mock(),Path('/missing'),19431);agent.enable();token='test-session'
        with ThreadingHTTPServer(('127.0.0.1',0),server.Handler) as h,patch.object(server,'WEB_PORT',h.server_port),patch.object(server,'MINING',agent),patch.object(server,'SESSIONS',{token:float('inf')}):
            t=threading.Thread(target=h.serve_forever,daemon=True);t.start()
            url=f'http://127.0.0.1:{h.server_port}'
            def post(origin,auth,path='/api/mining/stop',body=b'{}'):
                req=urllib.request.Request(url+path,data=body,headers={'Origin':origin,'X-BTCN2-Mining-Token':auth,'Content-Type':'application/json'})
                try:
                    with urllib.request.urlopen(req,timeout=3) as r:return r.status
                except urllib.error.HTTPError as e:return e.code
            try:
                self.assertEqual(post('https://evil.example',token),403);self.assertEqual(post(url,'wrong'),403);self.assertEqual(post(url,token,'/api/sendtoaddress'),404);self.assertEqual(post(url,token),200);self.assertEqual(post(url,token,body=b'{"extra":1}'),400)
                with urllib.request.urlopen(url+'/api/mining/status',timeout=3) as r:self.assertNotIn('log',json.load(r)['data'])
                with urllib.request.urlopen(url+'/mining.js',timeout=3) as r:self.assertIn(b'mineStart',r.read())
            finally:h.shutdown();t.join()
if __name__=='__main__':unittest.main()
