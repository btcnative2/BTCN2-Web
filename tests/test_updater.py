import unittest,tempfile,io,zipfile,json,hashlib,sys
from pathlib import Path
from unittest.mock import patch
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa,padding
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import updater as u
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.private=rsa.generate_private_key(public_exponent=65537,key_size=2048); p=cls.private.public_key().public_numbers(); cls.key={'n':format(p.n,'x'),'e':p.e}
 def bundle(self,version='0.7.0',extra=None,api=1):
  f=io.BytesIO()
  with zipfile.ZipFile(f,'w') as z:
   for name in u.ASSETS: z.writestr(name,b'\x89PNG\r\n\x1a\n' if name.endswith('.png') else 'test')
   if extra:z.writestr(extra,'bad')
  b=f.getvalue();m={'repository':u.REPO,'channel':'stable','version':version,'api_version':api,'min_core_version':'4.2.0','asset':f'BTCN2-Web-Frontend-v{version}.zip','size':len(b),'sha256':hashlib.sha256(b).hexdigest()};r=json.dumps(m).encode();s=self.private.sign(r,padding.PKCS1v15(),hashes.SHA256());return r,s,b
 def test_signature_and_hash(self):
  r,s,b=self.bundle();m=u.verify_manifest(r,s,self.key);self.assertEqual(set(u.unpack(b,m)),u.ASSETS)
  with self.assertRaises(ValueError):u.verify_manifest(r+b' ',s,self.key)
  with self.assertRaises(ValueError):u.unpack(b[:-1]+b'x',m)
  with self.assertRaises(ValueError):u.verify_manifest(r,b'0'*len(s),self.key)
 def test_reject_zip_and_api(self):
  for extra in ['../server.py','launcher.exe','public/index.html']:
   r,s,b=self.bundle(extra=extra)
   with self.assertRaises(ValueError):u.unpack(b,u.verify_manifest(r,s,self.key))
  r,s,b=self.bundle(api=2)
  with self.assertRaises(ValueError):u.verify_manifest(r,s,self.key)
 def test_install_offline_downgrade(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);c=p/'cache';(p/'publisher-key.json').write_text(json.dumps(self.key));r,s,b=self.bundle()
   with patch.object(u,'fetch',side_effect=[r,s,b]):self.assertEqual(u.select(p,c,core_version='4.2.0')[0],'0.7.0')
   self.assertEqual(u.select(p,c,offline=True,core_version='4.2.0')[0],'0.7.0')
   with patch.object(u,'fetch',side_effect=OSError):self.assertEqual(u.select(p,c,core_version='4.2.0')[0],'0.7.0')
   r,s,b=self.bundle('0.5.1')
   with patch.object(u,'fetch',side_effect=[r,s]):self.assertEqual(u.select(p,c,core_version='4.2.0')[0],'0.7.0')
   self.assertEqual(u.select(p,c,bundled=True)[0],u.VERSION)
   (c/'0.7.0'/'frontend.zip').write_bytes(b'bad');self.assertEqual(u.select(p,c,offline=True,core_version='4.2.0')[0],u.VERSION)
   self.assertEqual(u.select(p,c,offline=True,core_version='4.1.0')[0],u.VERSION)
 def test_no_key_no_network(self):
  with tempfile.TemporaryDirectory() as t,patch.object(u,'fetch') as f:
   p=Path(t);self.assertEqual(u.select(p,p/'cache')[0],u.VERSION);f.assert_not_called()
 def test_urls(self):
  self.assertTrue(u.permitted('https://github.com/a'));self.assertFalse(u.permitted('http://github.com/a'));self.assertFalse(u.permitted('https://github.com.evil/a'))
if __name__=='__main__':unittest.main()
