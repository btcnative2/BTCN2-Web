"""Authenticated local LAN enrollment. Private TLS key and token digests stay on host."""
import base64, datetime, hashlib, io, json, os, secrets, shutil, ssl, subprocess, tempfile, zipfile
from pathlib import Path
import stratum_setup as setup
from distributed import NAME, MAX_WORKERS, load_config, DistributedError
from asic_multi import lan_ip

ROOT=Path(__file__).resolve().parent
class SetupError(ValueError): pass

def read(path):
    if not path.exists():return None
    try:
        d=json.loads(path.read_text('utf-8-sig'))
        # Empty roster is not allowed by Coordinator; keep at least one worker.
        load_config(path)
        return d
    except (ValueError,OSError,DistributedError) as exc:raise SetupError('Invalid distributed.json or TLS identity. Restore it before editing.') from exc

def describe(path):
    d=read(path);ips=setup.interfaces()
    return {'interfaces':ips,'saved':d is not None,'listen':d['listen'] if d else (ips[0] if len(ips)==1 else ''),'port':d.get('port',3334) if d else 3334,'workers':sorted(d['workers']) if d else [],'max_workers':MAX_WORKERS}

def name_of(value):
    if not isinstance(value,str) or not NAME.fullmatch(value):raise SetupError('Worker name: 1–32 letters, digits, underscore or hyphen.')
    # Windows reserved filenames are not used; package uses fixed worker.json.
    return value

def endpoint(data):
    try:
        ip=lan_ip(data['listen']);port=data['port']
        if type(port) is not int or not 1024<=port<=65535:raise ValueError()
    except (KeyError,ValueError,TypeError):raise SetupError('Select a private local IPv4 and port 1024–65535.')
    try:
        with setup.bind({'listen':ip,'port':port}):pass
    except setup.SetupError as exc:raise SetupError(str(exc)) from exc
    return ip,port

def make_identity(cert,key):
    # No network calls or automatic package installation.
    try:
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes,serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
    except ImportError:
        exe=shutil.which('openssl')
        if not exe:raise SetupError('TLS setup needs cryptography or OpenSSL. Install cryptography with py -3 -m pip install cryptography, then restart Web.')
        try:subprocess.run([exe,'req','-x509','-newkey','rsa:3072','-sha256','-nodes','-days','365','-subj','/CN=BTCN2 LAN Coordinator','-keyout',str(key),'-out',str(cert)],check=True,capture_output=True,timeout=40)
        except (OSError,subprocess.SubprocessError) as exc:raise SetupError('TLS certificate generation failed.') from exc
    else:
        private=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'BTCN2 LAN Coordinator')]);now=datetime.datetime.now(datetime.timezone.utc)
        signed=x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(private.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5)).not_valid_after(now+datetime.timedelta(days=365)).add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True).sign(private,hashes.SHA256())
        fd=os.open(key,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as f:f.write(private.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        cert.write_bytes(signed.public_bytes(serialization.Encoding.PEM))
    key.chmod(0o600)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)

def save(path,d):
    fd,tmp=tempfile.mkstemp(prefix='distributed-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(d,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        load_config(tmp)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def package(d,name):
    fp=hashlib.sha256(ssl.PEM_cert_to_DER_cert(Path(d['cert']).read_text('ascii'))).hexdigest()
    cfg={'host':d['listen'],'port':d.get('port',3334),'worker':name,'cert_sha256':fp}
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('worker.json',json.dumps(cfg,indent=2)+'\n')
        for n in ('lan_worker.py','cpu_v3.py','parallel_sha.py'):
            z.writestr(n,(ROOT/n).read_bytes())
        z.writestr('Start-Worker.cmd', '@echo off\r\ncd /d "%~dp0"\r\npy -3 lan_worker.py worker.json --interactive\r\npause\r\n')
        z.writestr('README.txt','BTCN2 LAN CPU Worker V0.8.9\nInstall Python 3.10+ if needed. Run Start-Worker.cmd, choose CPU threads and enter your privately supplied worker key. Ctrl+C stops mining. Do not run on computers without permission. The entire block reward goes to the configured host payout. Only SHA-256d runs here; RandomX stays on the node.\n')
    return {'filename':'BTCN2-CPU-Worker-'+name+'.zip','zip_base64':base64.b64encode(buf.getvalue()).decode('ascii')}

def action(path,data,running=False):
    if not isinstance(data,dict):raise SetupError('Invalid LAN request.')
    op=data.get('action');d=read(path)
    if op=='describe' and set(data)=={'action'}:return describe(path)
    if op=='download' and set(data)=={'action','name'}:
        name=name_of(data['name'])
        if not d or name not in d['workers']:raise SetupError('Unknown worker.')
        return package(d,name)
    if op=='firewall' and set(data)=={'action'}:
        if not d:raise SetupError('Create the Coordinator first.')
        return {'message':setup.firewall({'listen':lan_ip(d['listen']),'port':d.get('port',3334),'firewall':True},kind='LAN')}
    if running:raise SetupError('Stop mining before editing LAN settings or worker keys.')
    if op=='create' and set(data)=={'action','listen','port','name'}:
        if d:raise SetupError('LAN already configured; use Save settings or Add worker.')
        name=name_of(data['name']);ip,port=endpoint(data);path.parent.mkdir(parents=True,exist_ok=True)
        folder=path.parent/'lan-identity'
        if folder.exists():raise SetupError('Existing LAN identity folder; refusing to overwrite. Restore distributed.json or back up the folder first.')
        temp=Path(tempfile.mkdtemp(prefix='lan-identity-',dir=path.parent));moved=False
        secret=secrets.token_urlsafe(32)
        try:
            make_identity(temp/'cert.pem',temp/'key.pem');temp.rename(folder);moved=True
            d={'listen':ip,'port':port,'cert':str((folder/'cert.pem').resolve()),'key':str((folder/'key.pem').resolve()),'workers':{name:hashlib.sha256(secret.encode()).hexdigest()}}
            result=package(d,name);save(path,d)
        finally:
            if not path.exists():shutil.rmtree(folder if moved else temp,ignore_errors=True)
        return dict(describe(path),enrollment=dict(result,name=name,worker_key=secret))
    if not d:raise SetupError('Create the LAN Coordinator first.')
    if op=='save' and set(data)=={'action','listen','port'}:
        d['listen'],d['port']=endpoint(data);save(path,d);return describe(path)
    if op not in ('add','rotate','remove') or set(data)!={'action','name'}:raise SetupError('Invalid LAN action.')
    name=name_of(data['name']);exists=name in d['workers']
    if op=='remove':
        if not exists:raise SetupError('Unknown worker.')
        if len(d['workers'])==1:raise SetupError('Keep at least one worker; add another first.')
        del d['workers'][name];save(path,d);return describe(path)
    if op=='add' and (exists or len(d['workers'])>=MAX_WORKERS):raise SetupError('Worker name already exists or 64-worker limit reached.')
    if op=='rotate' and not exists:raise SetupError('Unknown worker.')
    secret=secrets.token_urlsafe(32);d['workers'][name]=hashlib.sha256(secret.encode()).hexdigest();result=package(d,name);save(path,d)
    return dict(describe(path),enrollment=dict(result,name=name,worker_key=secret))
