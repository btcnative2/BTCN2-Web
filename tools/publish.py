"""Maintainer-only utility. Requires cryptography. Keep private key outside repository."""
import argparse, hashlib, json, sys, zipfile
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa,padding
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import updater
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='action',required=True)
g=sub.add_parser('keygen');g.add_argument('private_key',type=Path)
b=sub.add_parser('release');b.add_argument('version');b.add_argument('private_key',type=Path);b.add_argument('output',type=Path)
a=p.parse_args()
if ROOT in a.private_key.resolve().parents: sys.exit('Private key must be outside repository')
if a.action=='keygen':
    key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
    import getpass,os
    password=getpass.getpass('New private key password: ').encode()
    if len(password)<12: sys.exit('Use at least 12 characters')
    if password!=getpass.getpass('Repeat password: ').encode(): sys.exit('Passwords differ')
    with a.private_key.open('xb') as f:
        if os.name!='nt': os.chmod(a.private_key,0o600)
        f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(password)))
    pub=key.public_key().public_numbers(); (ROOT/'publisher-key.json').write_text(json.dumps({'n':format(pub.n,'x'),'e':pub.e})+'\n');print('Public key written. Secure private key separately.')
else:
    updater.ver(a.version)
    import getpass
    key=serialization.load_pem_private_key(a.private_key.read_bytes(),password=getpass.getpass('Private key password: ').encode())
    pub=key.public_key().public_numbers()
    if json.loads((ROOT/'publisher-key.json').read_text())!={'n':format(pub.n,'x'),'e':pub.e}: sys.exit('Private key does not match pinned public key')
    a.output.mkdir(parents=True,exist_ok=True); asset=f'BTCN2-Web-Frontend-v{a.version}.zip'; zpath=a.output/asset
    with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
        for name in sorted(updater.ASSETS): z.write(ROOT/'public'/name,name)
    data=zpath.read_bytes(); m={'repository':updater.REPO,'channel':'stable','version':a.version,'api_version':updater.API_VERSION,'min_core_version':'4.2.0','asset':asset,'size':len(data),'sha256':hashlib.sha256(data).hexdigest()}; raw=json.dumps(m,sort_keys=True,separators=(',',':')).encode(); sig=key.sign(raw,padding.PKCS1v15(),hashes.SHA256()); updater.unpack(data,updater.verify_manifest(raw,sig,{'n':format(pub.n,'x'),'e':pub.e})); (a.output/'manifest.json').write_bytes(raw);(a.output/'manifest.sig').write_bytes(sig); print('Release assets verified:',a.output)
