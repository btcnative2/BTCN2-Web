import json,socket,tempfile,unittest,threading,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import Mock,patch
from http.server import ThreadingHTTPServer
import stratum_setup as s, mining_agent as m, server

class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.path=Path(self.temp.name)/'mining.json'
        self.cfg={'listen':'127.0.0.1','port':3333,'max_devices':4,'axeos_ips':['192.168.1.103'],'firewall':False}
    def test_validate(self):
        self.assertEqual(s.validate(self.cfg),self.cfg)
        for key,value in [('listen','0.0.0.0'),('listen','8.8.8.8'),('port',True),('port',65536),('max_devices',17),('max_devices',False),('axeos_ips',['8.8.8.8']),('firewall','yes')]:
            with self.subTest(key=key,value=value),self.assertRaises(s.SetupError):s.validate(dict(self.cfg,**{key:value}))
    def test_save_preserve_legacy(self):
        self.path.write_text(json.dumps({'bridge_exe':'legacy','sha256':'digest','extra':1}))
        s.save(self.path,self.cfg);d=json.loads(self.path.read_text());self.assertEqual(d['bridge_exe'],'legacy');self.assertEqual(d['sha256'],'digest');self.assertEqual(d['extra'],1);self.assertEqual(d['genesis'],m.GENESIS);self.assertNotIn('firewall',d);self.assertEqual(s.settings(self.path),self.cfg)
    def test_bad_json_preserved(self):
        self.path.write_text('invalid');
        with self.assertRaises(s.SetupError):s.save(self.path,self.cfg)
        self.assertEqual(self.path.read_text(),'invalid')
    def test_discovery(self):
        with patch.object(s,'interfaces',return_value=['192.168.1.193']):
            self.assertEqual(s.describe(self.path)['settings']['listen'],'192.168.1.193');s.save(self.path,self.cfg);self.assertEqual(s.describe(self.path)['settings']['listen'],'127.0.0.1')
    def test_bind_conflict_and_real_listen(self):
        with socket.socket() as a:
            a.bind(('127.0.0.1',0));a.listen();p=a.getsockname()[1]
            with self.assertRaises(s.SetupError):s.bind(dict(self.cfg,port=p))
        with s.bind(dict(self.cfg,port=p)) as b, socket.create_connection(('127.0.0.1',p),timeout=2) as c:
            conn,_=b.accept();conn.close()
    def test_agent_start_config(self):
        agent=m.Agent(Mock(),Path('/missing'),19431);agent.enable()
        with socket.socket() as a:a.bind(('127.0.0.1',0));port=a.getsockname()[1]
        cfg=dict(self.cfg,port=port)
        with patch.object(m,'config_path',return_value=self.path),patch.object(agent,'readiness',return_value={}),patch.object(m.threading,'Thread') as th:
            result=agent.start('btn21q'+'a'*35,'x','asic_multi',stratum=cfg)
            self.assertEqual(result['port'],port);self.assertEqual(result['max_devices'],4);self.assertEqual(agent.asic.max_devices,4);self.assertEqual(s.settings(self.path),cfg)
            sock=th.call_args.kwargs['args'][0];sock.close()
    def test_firewall_opt_in(self):
        with patch.object(s.subprocess,'run') as run:
            self.assertEqual(s.firewall(self.cfg),'Not requested');run.assert_not_called()
    def test_setup_http_auth(self):
        agent=m.Agent(Mock(),Path('/missing'),19431);agent.enable();token='session'
        with ThreadingHTTPServer(('127.0.0.1',0),server.Handler) as h,patch.object(server,'WEB_PORT',h.server_port),patch.object(server,'MINING',agent),patch.object(server,'SESSIONS',{token:float('inf')}),patch.object(server,'config_path',return_value=self.path),patch.object(s,'interfaces',return_value=['192.168.1.193']):
            t=threading.Thread(target=h.serve_forever,daemon=True);t.start();url=f'http://127.0.0.1:{h.server_port}'
            def req(origin,auth):
                r=urllib.request.Request(url+'/api/mining/stratum/setup',data=b'{}',headers={'Origin':origin,'X-BTCN2-Mining-Token':auth,'Content-Type':'application/json'})
                try:
                    with urllib.request.urlopen(r,timeout=3) as v:return v.status,json.load(v)
                except urllib.error.HTTPError as e:return e.code,{}
            try:
                self.assertEqual(req('https://evil.example',token)[0],403);self.assertEqual(req(url,'wrong')[0],403);code,d=req(url,token);self.assertEqual(code,200);self.assertEqual(d['data']['interfaces'],['192.168.1.193'])
            finally:h.shutdown();t.join()
