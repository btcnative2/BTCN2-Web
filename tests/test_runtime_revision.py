import base64, hashlib, io, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch, Mock
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa,padding
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import runtime_update as u
import launcher,release_identity as r

class RevisionTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.private=rsa.generate_private_key(public_exponent=65537,key_size=2048);p=cls.private.public_key().public_numbers();cls.key={'n':format(p.n,'x'),'e':p.e}
 def bundle(self,build=2,extra=None,version=r.VERSION):
  f=io.BytesIO()
  with zipfile.ZipFile(f,'w') as z:
   z.writestr('BTCN2-Web.exe',b'MZ-test');z.writestr('_internal/version.json',json.dumps({'version':version,'build':build,'api_version':1,'channel':'stable'}));z.writestr('_internal/public/index.html','test')
   if extra:z.writestr(extra,'bad')
  data=f.getvalue();m={'repository':u.updater.REPO,'channel':'stable','version':version,'build':build,'api_version':1,'managed_publication_policy':1,'asset':u.asset_name(version,build),'size':len(data),'sha256':hashlib.sha256(data).hexdigest()};raw=json.dumps(m).encode();sig=self.private.sign(raw,padding.PKCS1v15(),hashes.SHA256());e=json.dumps({'manifest':base64.b64encode(raw).decode(),'signature':base64.b64encode(sig).decode()}).encode();return e,data,m
 def metadata(self,version=r.VERSION):return json.dumps({'tag_name':'v'+version,'draft':False,'prerelease':False}).encode()
 def setup_root(self,tmp):
  p=Path(tmp);(p/'publisher-key.json').write_text(json.dumps(self.key));return p,p/'Web'
 @patch.object(u,'IDENTITY',r.identity(r.VERSION,1))
 @patch.object(u,'verify_startup')
 def test_same_version_update_and_no_downgrade(self,probe):
  with tempfile.TemporaryDirectory() as t:
   p,root=self.setup_root(t);e,data,m=self.bundle(2);core=Mock(return_value={'managed_publication_policy':1})
   with patch.object(u,'ROOT',p),patch.object(u,'fetch',side_effect=[self.metadata(),e,data]):self.assertTrue(u.check(root,core))
   self.assertTrue(u.installed(root,r.VERSION,2));self.assertEqual(json.loads((root/'current.json').read_text())['build'],2)
   with patch.object(u,'ROOT',p),patch.object(u,'fetch',side_effect=[self.metadata(),e]) as f:self.assertFalse(u.check(root,core));self.assertEqual(f.call_count,2)
   e,data,m=self.bundle(3)
   with patch.object(u,'ROOT',p),patch.object(u,'fetch',side_effect=[self.metadata(),e,data]):self.assertTrue(u.check(root,core))
   self.assertTrue(u.installed(root,r.VERSION,2));self.assertTrue(u.installed(root,r.VERSION,3))
   e,data,m=self.bundle(2)
   with patch.object(u,'ROOT',p),patch.object(u,'fetch',side_effect=[self.metadata(),e]):self.assertFalse(u.check(root,core))
   self.assertEqual(json.loads((root/'current.json').read_text())['build'],3)
 @patch.object(u,'IDENTITY',r.identity(r.VERSION,1))
 def test_core_gate(self):
  with tempfile.TemporaryDirectory() as t:
   p,root=self.setup_root(t);e,data,m=self.bundle()
   with patch.object(u,'ROOT',p),patch.object(u,'fetch',side_effect=[self.metadata(),e]) as f:
    with self.assertRaisesRegex(ValueError,'Core upgrade'):u.check(root,lambda:{})
    self.assertEqual(f.call_count,2);self.assertFalse(root.exists())
 def test_missing_key_no_network(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/'publisher-key.json').write_text('null')
   with patch.object(u,'ROOT',p),patch.object(u,'fetch') as f:
    with self.assertRaisesRegex(ValueError,'key not provisioned'):u.check(p/'Web',lambda:{})
    f.assert_not_called()
 def test_signature_and_digest(self):
  e,data,m=self.bundle();bad=json.loads(e);bad['signature']=base64.b64encode(b'0'*256).decode()
  with self.assertRaises(ValueError):u.verify_envelope(json.dumps(bad).encode(),self.key)
  with tempfile.TemporaryDirectory() as t:
   with self.assertRaises(ValueError):u.install(Path(t),m,data+b'x')
 def test_unsafe_paths(self):
  for name in ['../escape','_internal/CON.txt','_internal/public/INDEX.HTML','_internal/a:stream','_internal/a.']:
   with self.subTest(name=name),tempfile.TemporaryDirectory() as t:
    e,data,m=self.bundle(extra=name)
    with self.assertRaises(ValueError):u.install(Path(t),m,data)
    self.assertFalse((Path(t)/r.folder(r.VERSION,2)).exists())
 def test_version_order(self):
  self.assertGreater(r.identity('0.9.7',1),r.identity('0.9.6',999999))
  self.assertGreater(r.identity('0.9.6',2),r.identity('0.9.6',1))
  for build in [-1,True,1.2,'2',1000000]:
   with self.assertRaises(ValueError):r.identity('0.9.6',build)
 def test_same_session_revision(self):
  v={'service':'BTCN2-Web','backend_version':r.VERSION,'backend_build':r.BUILD,'version':r.VERSION,'build':r.BUILD,'lifecycle_api':1,'mining_enabled':True};a=Mock(bundled=True,enable_mining=True)
  self.assertTrue(launcher.same_session(v,a));v['backend_build']=0;self.assertFalse(launcher.same_session(v,a))
 def test_prerelease_skipped(self):
  with tempfile.TemporaryDirectory() as t:
   p,root=self.setup_root(t);md=json.loads(self.metadata());md['prerelease']=True
   with patch.object(u,'ROOT',p),patch.object(u,'fetch',return_value=json.dumps(md).encode()) as f:
    self.assertFalse(u.check(root,lambda:{}));self.assertEqual(f.call_count,1)
if __name__=='__main__':unittest.main()
