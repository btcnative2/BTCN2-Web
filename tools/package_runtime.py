"""Package and sign a built Windows runtime; private key remains outside repo."""
import argparse,base64,getpass,hashlib,json,sys,zipfile
from pathlib import Path
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import runtime_update as u
from release_identity import VERSION,BUILD,META

def main():
    p=argparse.ArgumentParser();p.add_argument('runtime',type=Path);p.add_argument('private_key',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    if ROOT in a.private_key.resolve().parents:raise SystemExit('Private key must stay outside repository')
    if META['channel']!='stable':raise SystemExit('Set channel stable in version.json, then rebuild after approval')
    key=serialization.load_pem_private_key(a.private_key.read_bytes(),password=getpass.getpass('Publisher key password: ').encode());pub=key.public_key().public_numbers();public={'n':format(pub.n,'x'),'e':pub.e}
    if json.loads((ROOT/'publisher-key.json').read_text())!=public or json.loads((a.runtime/'_internal/publisher-key.json').read_text())!=public:raise SystemExit('Source or runtime pinned key mismatch')
    a.output.mkdir(parents=True,exist_ok=True);asset=u.asset_name(VERSION,BUILD);path=a.output/asset
    if path.exists() or (a.output/'runtime-manifest.json').exists():raise SystemExit('Use a fresh output directory')
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(a.runtime.rglob('*')):
            if f.is_symlink():raise ValueError('Unexpected symlink')
            if f.is_file():z.write(f,f.relative_to(a.runtime).as_posix())
    with zipfile.ZipFile(path) as z:u.validate(z,VERSION,BUILD)
    data=path.read_bytes();m={'repository':u.updater.REPO,'channel':'stable','version':VERSION,'build':BUILD,'api_version':1,'managed_publication_policy':1,'asset':asset,'size':len(data),'sha256':hashlib.sha256(data).hexdigest()}
    raw=json.dumps(m,sort_keys=True,separators=(',',':')).encode();sig=key.sign(raw,padding.PKCS1v15(),hashes.SHA256());envelope=json.dumps({'manifest':base64.b64encode(raw).decode(),'signature':base64.b64encode(sig).decode()}).encode();u.verify_envelope(envelope,public);(a.output/'runtime-manifest.json').write_bytes(envelope);print('Signed runtime assets:',a.output)
if __name__=='__main__':main()
