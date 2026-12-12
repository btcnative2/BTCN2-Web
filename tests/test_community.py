import json, threading, time, unittest, urllib.request, urllib.error, sys
from pathlib import Path
from unittest.mock import Mock, patch
from http.server import ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

class CommunityTests(unittest.TestCase):
    def setUp(self):
        self.calls=[];self.running=False;self.messages=[];self.supported=True
        self.agent=server.Agent(Mock(),Path('/missing'),19431);self.agent.enable()
        self.h=ThreadingHTTPServer(('127.0.0.1',0),server.Handler);self.t=threading.Thread(target=self.h.serve_forever,daemon=True);self.t.start();self.url=f'http://127.0.0.1:{self.h.server_port}'
        self.p=patch.multiple(server,WEB_PORT=self.h.server_port,MINING=self.agent,SHUTTING_DOWN=False,SESSIONS={'good':time.monotonic()+120},rpc=self.rpc);self.p.start()
    def tearDown(self):self.p.stop();self.h.shutdown();self.t.join();self.h.server_close()
    def rpc(self,method,*args):
        self.calls.append((method,args))
        if not self.supported:raise server.RPCError(-32601)
        if method=='setcommunityenabled':self.running=args[0]
        elif method=='sendcommunitymessage':
            if not self.running:raise server.RPCError(-8,'Join Community first.')
            self.messages.append({'text':args[0]})
        elif method=='getcommunityhistory':return {'messages':self.messages,'next_before':0}
        elif method!='getcommunityinfo':raise AssertionError(method)
        return {'running':self.running,'messages':self.messages,'sender':'test','compatible_peers':2,'connected_peers':8,'persistent':True,'storage_ready':True,'next_before':0}
    def req(self,path,body=None,token='good',origin=None):
        headers={'X-BTCN2-Mining-Token':token};data=None
        if body is not None:headers.update({'Content-Type':'application/json','Origin':origin or self.url});data=json.dumps(body).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url+'/api/community/'+path,data=data,headers=headers),timeout=5) as r:return r.status,json.load(r)
        except urllib.error.HTTPError as e:return e.code,json.load(e)
    def test_authorization(self):
        self.assertEqual(self.req('status',token='bad')[0],403);self.assertEqual(self.req('start',{},origin='https://evil.example')[0],403);self.assertEqual(self.calls,[])
    def test_rpc_flow(self):
        self.assertEqual(self.req('start',{})[1]['data']['running'],True);self.assertEqual(self.req('send',{'text':'Xin chào BTCN2'})[0],200);self.assertEqual(self.req('status')[1]['data']['messages'][0]['text'],'Xin chào BTCN2');self.assertEqual(self.req('stop',{})[1]['data']['running'],False);self.assertEqual(self.calls,[('setcommunityenabled',(True,)),('sendcommunitymessage',('Xin chào BTCN2',)),('getcommunityinfo',()),('setcommunityenabled',(False,))])
    def test_persistent_history(self):
        self.req('start',{});self.req('send',{'text':'Lịch sử'});self.req('stop',{})
        status=self.req('status')[1]['data'];self.assertTrue(status['persistent']);self.assertFalse(status['running']);self.assertEqual(status['messages'][0]['text'],'Lịch sử')
        self.assertEqual(self.req('history?before=101')[1]['data']['messages'][0]['text'],'Lịch sử');self.assertEqual(self.calls[-1],('getcommunityhistory',(101,)))
        self.assertEqual(self.req('history?before=-1')[0],400);self.assertEqual(self.req('history?before=0',token='bad')[0],403)
    def test_old_core(self):
        self.supported=False;self.assertFalse(self.req('status')[1]['data']['supported']);self.assertEqual(self.req('start',{})[0],409)
    def test_validation(self):
        self.assertEqual(self.req('start',{'listen':'127.0.0.1'})[0],400);self.assertEqual(self.req('send',{'text':'ế'*400})[0],400);self.assertEqual(self.calls,[]);self.assertEqual(self.req('send',{'text':'hello'})[0],400)
if __name__=='__main__':unittest.main()
