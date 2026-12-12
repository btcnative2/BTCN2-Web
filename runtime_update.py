"""Signed full-runtime updates. Unique immutable build assets, atomic selection."""
import base64, hashlib, io, json, os, re, shutil, stat, tempfile, urllib.request, urllib.parse, zipfile
import subprocess
from pathlib import Path, PurePosixPath
from release_identity import VERSION, BUILD, IDENTITY, identity, folder, ROOT
import updater
RELEASE='https://api.github.com/repos/btcnative2/BTCN2-Web/releases/latest'
PREFIX='https://github.com/btcnative2/BTCN2-Web/releases/download/'
MAX_ZIP=100*1024*1024
MAX_UNPACKED=200*1024*1024
MAX_FILES=300
HOSTS=updater.HOSTS|{'api.github.com'}

def allowed(url):
    u=urllib.parse.urlsplit(url)
    return u.scheme=='https' and u.hostname in HOSTS and not u.username and not u.password and u.port in (None,443)

class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not allowed(newurl):raise ValueError('Untrusted runtime redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def fetch(url,limit):
    if not allowed(url):raise ValueError('Untrusted runtime URL')
    with urllib.request.build_opener(Redirect()).open(urllib.request.Request(url,headers={'User-Agent':'BTCN2-Qt-Web-Revision/1'}),timeout=8) as r:
        data=r.read(limit+1)
    if len(data)>limit:raise ValueError('Runtime download too large')
    return data

def asset_name(version,build):
    return f'BTCN2-Web-v{version}-b{build}-Windows-x64.zip'

def verify_envelope(envelope,key):
    e=json.loads(envelope)
    raw=base64.b64decode(e['manifest'],validate=True); sig=base64.b64decode(e['signature'],validate=True)
    n=int(key['n'],16); k=(n.bit_length()+7)//8
    if not 2048<=n.bit_length()<=4096 or key['e']!=65537 or len(raw)>16384 or len(sig)!=k or int.from_bytes(sig,'big')>=n:raise ValueError('Invalid signing key or signature')
    di=bytes.fromhex('3031300d060960864801650304020105000420')+hashlib.sha256(raw).digest()
    expected=b'\x00\x01'+b'\xff'*(k-len(di)-3)+b'\x00'+di
    if pow(int.from_bytes(sig,'big'),65537,n).to_bytes(k,'big')!=expected:raise ValueError('Runtime manifest signature invalid')
    m=json.loads(raw); identity(m['version'],m['build'])
    if m['build']<1 or m.get('repository')!=updater.REPO or m.get('channel')!='stable' or type(m.get('api_version')) is not int or m['api_version']!=1 or m.get('managed_publication_policy')!=1:raise ValueError('Incompatible runtime manifest')
    if m.get('asset')!=asset_name(m['version'],m['build']) or not re.fullmatch('[0-9a-f]{64}',m.get('sha256','')) or type(m.get('size')) is not int or not 0<m['size']<=MAX_ZIP:raise ValueError('Invalid runtime asset manifest')
    return m

def installed(root,version,build):
    p=root/folder(version,build)
    try:
        m=json.loads((p/'_internal/version.json').read_text('utf-8'))
        return identity(m['version'],m.get('build',0))==identity(version,build) and m.get('api_version')==1 and (p/'BTCN2-Web.exe').is_file() and (p/'_internal/public/index.html').is_file()
    except (OSError,ValueError,KeyError,TypeError):return False

def validate(z,version,build):
    entries=z.infolist();names=set();total=0
    if len(entries)>MAX_FILES:raise ValueError('Too many runtime entries')
    for info in entries:
        name=info.filename; p=PurePosixPath(name); parts=p.parts; canonical=name.rstrip('/').casefold()
        if not parts or p.is_absolute() or p.as_posix()!=name.rstrip('/') or canonical in names or any(not re.fullmatch(r'[A-Za-z0-9_. +@()-]+',x) or x in ('.','..') or x.endswith(('.', ' ')) or x.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for x in parts):raise ValueError('Unsafe or duplicate runtime path')
        names.add(canonical)
        if (info.external_attr>>16)&0o170000 not in (0,stat.S_IFREG,stat.S_IFDIR):raise ValueError('Unsafe runtime entry type')
        total+=info.file_size
        if total>MAX_UNPACKED:raise ValueError('Runtime exceeds unpacked limit')
    required={'btcn2-web.exe','_internal/version.json','_internal/public/index.html'}
    if not required<=names:raise ValueError('Incomplete runtime')
    with z.open('BTCN2-Web.exe') as f:
        if f.read(2)!=b'MZ':raise ValueError('Invalid Windows executable')
    with z.open('_internal/version.json') as f: marker=json.loads(f.read(16385))
    if identity(marker['version'],marker.get('build',0))!=identity(version,build) or marker.get('api_version')!=1 or marker.get('channel')!='stable':raise ValueError('Runtime identity mismatch')
    return entries

def verify_startup(stage, version, build):
    # PyInstaller children must load their own bundled environment.
    with tempfile.TemporaryDirectory(prefix='btcn2-runtime-check-') as state:
        env = dict(os.environ, LOCALAPPDATA=state, PYINSTALLER_RESET_ENVIRONMENT='1')
        process = subprocess.run(
            [str((stage / 'BTCN2-Web.exe').resolve()), '--verify-runtime'],
            cwd=stage, env=env, capture_output=True, timeout=30, check=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    info = json.loads(process.stdout)
    if (info['version'], info['build'], info['backend_version'], info['backend_build']) != (version, build, version, build):
        raise ValueError('Staged executable identity mismatch')

def install(root,m,data):
    if len(data)!=m['size'] or hashlib.sha256(data).hexdigest()!=m['sha256']:raise ValueError('Runtime digest mismatch')
    v,b=m['version'],m['build']; dest=root/folder(v,b)
    if dest.exists():raise ValueError('Build directory already exists; do not reuse build numbers')
    root.mkdir(parents=True,exist_ok=True); stage=Path(tempfile.mkdtemp(prefix='.web-stage-',dir=root))
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for i in validate(z,v,b):
                if i.is_dir():continue
                p=stage.joinpath(*PurePosixPath(i.filename).parts);p.parent.mkdir(parents=True,exist_ok=True)
                with z.open(i) as src,p.open('xb') as out:shutil.copyfileobj(src,out)
        verify_startup(stage, v, b)
        stage.rename(dest)
    finally:shutil.rmtree(stage,ignore_errors=True)

def selected(root):
    try:
        m=json.loads((root/'current.json').read_text('utf-8')); v,b=m['version'],m.get('build',0)
        if installed(root,v,b) and identity(v,b)>IDENTITY:return identity(v,b)
    except (OSError,ValueError,KeyError,TypeError):pass
    return IDENTITY

def check(root,core_probe):
    key=json.loads((ROOT/'publisher-key.json').read_text('utf-8'))
    if not key:raise ValueError('Publisher signing key not provisioned')
    md=json.loads(fetch(RELEASE,65536));tag=md['tag_name'];v=tag.removeprefix('v');identity(v)
    if tag!='v'+v or md.get('draft') or md.get('prerelease'):return False
    if identity(v,999999)<=selected(root):return False
    manifest=fetch(PREFIX+tag+'/runtime-manifest.json',65536);m=verify_envelope(manifest,key)
    if m['version']!=v:raise ValueError('Release tag mismatch')
    if identity(v,m['build'])<=selected(root):return False
    core=core_probe()
    if not isinstance(core,dict) or core.get('managed_publication_policy')!=1:raise ValueError('Core upgrade required; Web runtime unchanged')
    b=m['build'];data=fetch(PREFIX+tag+'/'+m['asset'],MAX_ZIP)
    install(root,m,data)
    if not installed(root,v,b):raise ValueError('Installed runtime failed validation')
    # Marker is replaced only after full validation; earlier directories retained.
    # Qt serializes normal clicks; recheck selection before committing.
    if identity(v,b)<=selected(root):return False
    fd,tmp=tempfile.mkstemp(prefix='.current-',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump({'version':v,'build':b},f);f.flush();os.fsync(f.fileno())
        os.replace(tmp,root/'current.json')
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    print(f'Installed BTCN2 Web {v} build {b}',flush=True);return True
