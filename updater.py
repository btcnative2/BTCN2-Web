"""Verify publisher-signed, frontend-only GitHub releases. No remote code execution in Python."""
import base64, hashlib, io, json, os, re, shutil, tempfile, urllib.request, urllib.parse, zipfile
from pathlib import Path

VERSION = '0.6.0'
API_VERSION = 1
REPO = 'btcnative2/BTCN2-Web'
BASE = f'https://github.com/{REPO}/releases'
ASSETS = {'index.html','home.css','explorer.css','live.js','transport.js','gateways.json','manifest.webmanifest','sw.js','logo-192.png','logo-512.png'}
MAX_ZIP = 8 * 1024 * 1024
MAX_FILE = 4 * 1024 * 1024
MAX_MANIFEST = 16384
HOSTS = {'github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com'}

def ver(s):
    if not isinstance(s,str) or not re.fullmatch(r'(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})',s):
        raise ValueError('Invalid version')
    return tuple(map(int,s.split('.')))

def permitted(url):
    u=urllib.parse.urlsplit(url)
    return u.scheme=='https' and u.hostname in HOSTS and not u.username and not u.password and u.port in (None,443)

class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not permitted(newurl): raise ValueError('Untrusted release redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch(url,limit):
    if not permitted(url): raise ValueError('Untrusted release URL')
    with urllib.request.build_opener(Redirect()).open(urllib.request.Request(url,headers={'User-Agent':'BTCN2-Web-Updater/0.6'}),timeout=8) as r:
        data=r.read(limit+1)
    if len(data)>limit: raise ValueError('Release exceeds size limit')
    return data

def verify_manifest(raw,sig,key):
    # RSA PKCS#1 v1.5 SHA256 verification, strict full encoded-message comparison.
    # Public key is bundled with the trusted launcher, never retrieved from GitHub updates.
    n=int(key['n'],16); e=key['e']
    if n.bit_length()<2048 or n.bit_length()>4096 or e!=65537: raise ValueError('Invalid pinned RSA key')
    k=(n.bit_length()+7)//8
    if len(raw)>MAX_MANIFEST or len(sig)!=k or int.from_bytes(sig,'big')>=n: raise ValueError('Invalid signature length')
    digestinfo=bytes.fromhex('3031300d060960864801650304020105000420')+hashlib.sha256(raw).digest()
    expected=b'\x00\x01'+b'\xff'*(k-len(digestinfo)-3)+b'\x00'+digestinfo
    if pow(int.from_bytes(sig,'big'),e,n).to_bytes(k,'big')!=expected: raise ValueError('Release signature invalid')
    m=json.loads(raw); ver(m['version']); ver(m['min_core_version'])
    if m.get('repository')!=REPO or m.get('channel')!='stable' or type(m.get('api_version')) is not int or m['api_version']!=API_VERSION: raise ValueError('Incompatible release')
    if m.get('asset')!=f'BTCN2-Web-Frontend-v{m["version"]}.zip' or not re.fullmatch('[0-9a-f]{64}',m.get('sha256','')): raise ValueError('Invalid asset manifest')
    if type(m.get('size')) is not int or not 0<m['size']<=MAX_ZIP: raise ValueError('Invalid asset size')
    return m

def unpack(raw,m):
    if len(raw)!=m['size'] or hashlib.sha256(raw).hexdigest()!=m['sha256']: raise ValueError('Asset hash/size mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)!=len(ASSETS) or {i.filename for i in infos}!=ASSETS: raise ValueError('Unexpected ZIP contents')
        out={}
        for i in infos:
            if i.is_dir() or i.file_size>MAX_FILE or (i.external_attr>>16)&0o170000 not in (0,0o100000): raise ValueError('Unsafe archive entry')
            with z.open(i) as f: data=f.read(MAX_FILE+1)
            if len(data)!=i.file_size or len(data)>MAX_FILE: raise ValueError('Invalid archive entry size')
            if i.filename.endswith('.png'):
                if not data.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError('Invalid PNG')
            else: data.decode('utf-8')
            out[i.filename]=data
        return out

def bounded(path,limit):
    with path.open('rb') as f: b=f.read(limit+1)
    if len(b)>limit: raise ValueError('Local cache exceeds limit')
    return b

def cached_entry(p,key,core_version):
    raw=bounded(p/'manifest.json',MAX_MANIFEST); sig=bounded(p/'manifest.sig',1024)
    m=verify_manifest(raw,sig,key)
    if ver(core_version)<ver(m['min_core_version']): raise ValueError('Core version incompatible')
    if p.name!=m['version']: raise ValueError('Cache version mismatch')
    return m,unpack(bounded(p/'frontend.zip',MAX_ZIP),m)

def select(root,cache,offline=False,bundled=False,core_version=None):
    """Return (version, verified files or None for bundled, status)."""
    if bundled: return VERSION,None,'Bundled frontend selected'
    try:
        key=json.loads((root/'publisher-key.json').read_text('utf-8'))
        if not key: raise ValueError('Publisher key not provisioned')
        if int(key['n'],16).bit_length() not in range(2048,4097) or key['e']!=65537: raise ValueError('Invalid publisher key')
    except Exception:
        return VERSION,None,'Updates disabled: publisher key not provisioned'
    if core_version is None:
        return VERSION,None,'Updates disabled: Core version unavailable'
    ver(core_version)
    best=VERSION; files=None; message='Bundled frontend'
    cache.mkdir(parents=True,exist_ok=True)
    for p in cache.iterdir():
        try:
            if not p.is_dir() or ver(p.name)<=ver(best): continue
            m,f=cached_entry(p,key,core_version); best=m['version']; files=f; message='Verified cached release'
        except Exception: continue
    if offline: return best,files,message+' (offline mode)'
    try:
        raw=fetch(BASE+'/latest/download/manifest.json',MAX_MANIFEST)
        sig=fetch(BASE+'/latest/download/manifest.sig',1024)
        m=verify_manifest(raw,sig,key)
        if ver(core_version)<ver(m['min_core_version']): raise ValueError('Core version incompatible')
        if ver(m['version'])<=ver(best): return best,files,'No newer compatible release'
        data=fetch(BASE+'/download/v'+m['version']+'/'+m['asset'],MAX_ZIP)
        f=unpack(data,m)
        # Only signed frontend bytes are installed, never Python, DLLs, EXEs or scripts for the OS.
        staging=Path(tempfile.mkdtemp(prefix='.stage-',dir=cache))
        try:
            for name,b in [('manifest.json',raw),('manifest.sig',sig),('frontend.zip',data)]: (staging/name).write_bytes(b)
            dest=cache/m['version']
            try: staging.rename(dest)
            except OSError:
                # Another launcher may have won the race. Verify its cache rather than replacing it.
                cached_entry(dest,key,core_version)
        finally: shutil.rmtree(staging,ignore_errors=True)
        return m['version'],f,'Verified GitHub update installed'
    except Exception as e:
        return best,files,message+'; update unavailable ('+type(e).__name__+')'
