"""Local launcher lifecycle. Legacy takeover is Windows-only and fail-closed."""
import contextlib, hashlib, json, os, re, secrets, socket, subprocess, time, urllib.request
from pathlib import Path

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
class LifecycleError(Exception): pass

def state_dir():
    return Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'BTCN2-Web'

def record_path(port): return state_dir()/f'instance-{port}.json'

def read_http(port,path,limit=262144,headers=None,data=None):
    req=urllib.request.Request(f'http://127.0.0.1:{port}'+path,headers=headers or {},data=data)
    with OPENER.open(req,timeout=3) as r:
        b=r.read(limit+1)
        if len(b)>limit: raise LifecycleError('Oversized local response')
        return b

def info(port,path='/api/version'):
    try:
        j=json.loads(read_http(port,path,32768))['data']
        return j if isinstance(j,dict) else None
    except Exception: return None

def occupied(port):
    with socket.socket() as s:
        s.settimeout(.5)
        return s.connect_ex(('127.0.0.1',port))==0

def wait_free(port,seconds=12):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        if not occupied(port): return
        time.sleep(.2)
    raise LifecycleError('Old backend did not release the port; close its console manually.')

@contextlib.contextmanager
def startup_lock(port):
    # Serialize launchers during the handover, not while serving the website.
    folder=state_dir();folder.mkdir(parents=True,exist_ok=True)
    with (folder/f'launch-{port}.lock').open('a+b') as f:
        f.seek(0,2)
        if f.tell()==0: f.write(b'0');f.flush()
        f.seek(0)
        until=time.monotonic()+25
        while True:
            try:
                if os.name=='nt':
                    import msvcrt;msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl;fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic()>until: raise LifecycleError('Another Web launcher is starting; retry later.')
                time.sleep(.2)
        try: yield
        finally:
            f.seek(0)
            if os.name=='nt': msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(f,fcntl.LOCK_UN)

def register(port,instance):
    p=record_path(port);p.parent.mkdir(parents=True,exist_ok=True)
    temp=p.with_name(p.name+'.'+secrets.token_hex(8))
    fd=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(instance,f)
        os.replace(temp,p)
    finally:
        if temp.exists():temp.unlink()

def unregister(port,instance_id):
    try:
        p=record_path(port)
        if json.loads(p.read_text('utf-8')).get('instance_id')==instance_id:p.unlink()
    except (OSError,ValueError):pass

# These are SHA-256 fingerprints of original packaged index.html bytes, not
# arbitrary string matches. A modified/unknown build must be closed manually.
LEGACY={'6b7c7b839d03a8fc9968a3fd92b67b7262b522e39126d2281fdb2d66791628ab': '0.6.0', '5099dd7dba5f1e7c2ca26319673ce5139f602ff3fe4f67d88c95c407b732e818': '0.7.1', '310ec747a7b18520ed0bada794b44892866f30ce9730eff376fe5c9a387234b1': '0.5.0', 'b803dc25c1e74d79bdf257a72b0222fa0ab200bbe457b33a82bdc249dc877757': '0.1.0', 'd7a068cc4f40809a954a7dd2d30dc1a9ab13953c9e82dec25df06b50bc79c055': '0.4.0', 'd042444b153c650f14584354634206acfa7c4bba0e88d4f9eb22528f91ffcddd': '0.3.0', '66f199b3b26c106d4adaa0cbd92e130b95ee717e5ec3f95135d2ea5cb98f7812': '0.7.0', 'a4dc794be57babce5e08fc50c6d885885b75d2024d0bb76a0e8f275356c23cd2': '0.2.0'}

def legacy_version(port):
    try:return LEGACY.get(hashlib.sha256(read_http(port,'/index.html')).hexdigest())
    except Exception:return None

def ps(script):
    # Invoke only a fixed script with integer port/PID and validated values.
    p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,text=True,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if p.returncode:raise LifecycleError('Cannot inspect or stop the old Windows backend. Close its console manually.')
    try:return json.loads(p.stdout)
    except ValueError:raise LifecycleError('Unable to verify the process owning the Web port.')

def process_owner(port):
    script=f'''$ErrorActionPreference='Stop'; $ids=@(Get-NetTCPConnection -LocalPort {int(port)} -State Listen | Select-Object -ExpandProperty OwningProcess -Unique); if($ids.Count -ne 1){{throw 'Ambiguous port owner'}}; $p=Get-CimInstance Win32_Process -Filter ("ProcessId="+$ids[0]); $sid=(Invoke-CimMethod -InputObject $p -MethodName GetOwnerSid).Sid; if($sid -ne [Security.Principal.WindowsIdentity]::GetCurrent().User.Value){{throw 'Different owner'}}; @{{pid=[int]$p.ProcessId;name=$p.Name;command=$p.CommandLine;created=$p.CreationDate.ToUniversalTime().Ticks.ToString()}} | ConvertTo-Json -Compress'''
    return ps(script)

def known_command(p):
    name=str(p.get('name','')).lower();cmd=p.get('command') or ''
    if name=='btcn2-web.exe':
        return bool(re.fullmatch(r'(?i)(?:"[^"\r\n]*BTCN2-Web\.exe"|[^\s"\r\n]*BTCN2-Web\.exe)(?:\s+--(?:offline|bundled|no-browser|enable-mining|read-only|from-qt)|\s+--rpc-port\s+[0-9]{1,5}|\s+--cookie-file\s+(?:"[^"\r\n]+\.cookie"|[^\s"\r\n]+\.cookie))*\s*',cmd))
    if not re.fullmatch(r'python(?:w|[0-9.]*)?\.exe',name):return False
    return bool(re.fullmatch(r'(?i)(?:"[^"\r\n]*python(?:w|[0-9.]*)?\.exe"|[^\s"\r\n]*python(?:w|[0-9.]*)?\.exe)\s+(?:"[^"\r\n]*(?:server|launcher)\.py"|(?:[^\s"\r\n]*[\\/])?(?:server|launcher)\.py)(?:\s+--(?:offline|bundled|no-browser|enable-mining))*\s*',cmd))

def stop_legacy(port,version):
    if os.name!='nt':raise LifecycleError('Legacy takeover is supported on Windows only. Stop the old backend manually.')
    p=process_owner(port)
    if not known_command(p) or '--enable-mining' in p['command']:
        raise LifecycleError('Unrecognized backend process or mining-enabled session. Close it safely first.')
    if version in ('0.7.0','0.7.1'):
        m=info(port,'/api/mining/status')
        if not m or m.get('running') is not False or m.get('enabled') is not False:
            raise LifecycleError('Old mining session may be active. Stop mining and close its console first.')
    if legacy_version(port)!=version or process_owner(port)!=p:
        raise LifecycleError('Old backend changed during verification. No process stopped.')
    pid=int(p['pid']);created=str(p['created'])
    if not re.fullmatch(r'[0-9]+',created):raise LifecycleError('Invalid process identity')
    # Hold a process handle and revalidate the creation time, port and owner
    # immediately before stopping. Never stop by executable name or process tree.
    script=f'''$ErrorActionPreference='Stop'; $p=Get-Process -Id {pid}; $null=$p.Handle; if((Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CreationDate.ToUniversalTime().Ticks.ToString() -ne '{created}'){{throw 'Process changed'}}; $ids=@(Get-NetTCPConnection -LocalPort {int(port)} -State Listen | Select-Object -ExpandProperty OwningProcess -Unique); if($ids.Count -ne 1 -or $ids[0] -ne {pid}){{throw 'Port owner changed'}}; Stop-Process -InputObject $p -ErrorAction Stop; @{{stopped=$true}} | ConvertTo-Json -Compress'''
    if ps(script).get('stopped') is not True:raise LifecycleError('Old backend stop not confirmed')
    wait_free(port)

def takeover(port,existing):
    if existing and existing.get('service')=='BTCN2-Web' and existing.get('lifecycle_api')==1:
        try:r=json.loads(record_path(port).read_text('utf-8'))
        except (OSError,ValueError):raise LifecycleError('Missing local lifecycle record; close the previous console.')
        if r.get('instance_id')!=existing.get('instance_id') or not isinstance(r.get('token'),str):raise LifecycleError('Instance identity mismatch; no process stopped.')
        try:
            j=json.loads(read_http(port,'/api/lifecycle/shutdown',32768,{'X-BTCN2-Lifecycle-Token':r['token'],'Content-Type':'application/json'},b'{}'))
        except Exception:raise LifecycleError('Previous backend refused shutdown (mining may be active). Stop mining first.')
        if j.get('data',{}).get('stopping') is not True:raise LifecycleError('Shutdown was not acknowledged')
        wait_free(port);return
    version=legacy_version(port)
    if version is None:raise LifecycleError('Port occupied by an unknown service or modified build. Nothing was stopped.')
    stop_legacy(port,version)
