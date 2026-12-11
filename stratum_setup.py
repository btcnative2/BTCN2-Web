"""Local-only Stratum settings. No secrets or arbitrary command execution."""
import json, os, socket, subprocess, tempfile
from pathlib import Path
from asic_multi import lan_ip, MAX_DEVICES
from cpu_v3 import GENESIS

class SetupError(ValueError): pass

def interfaces():
    ips=set()
    if os.name=='nt':
        try:
            root=Path(os.environ.get('SystemRoot',r'C:\Windows'))
            exe=root/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
            p=subprocess.run([str(exe),'-NoProfile','-NonInteractive','-Command',"Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred | Select-Object -ExpandProperty IPAddress"],capture_output=True,text=True,timeout=8,check=True)
            for line in p.stdout.splitlines():
                try: ips.add(lan_ip(line.strip()))
                except ValueError: pass
        except (OSError,subprocess.SubprocessError):pass
    try:
        for a in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET):
            try:ips.add(lan_ip(a[4][0]))
            except ValueError:pass
    except OSError:pass
    ips={ip for ip in ips if not ip.startswith('127.')}
    return sorted(ips)

def read(path):
    try: d=json.loads(path.read_text('utf-8-sig'))
    except FileNotFoundError:return {}
    except (OSError,ValueError):raise SetupError('Cannot read mining.json. Repair the existing file before saving.')
    if not isinstance(d,dict):raise SetupError('Invalid mining.json object.')
    return d

def validate(d):
    if not isinstance(d,dict) or set(d)-{'listen','port','max_devices','axeos_ips','firewall'} or not {'listen','port','max_devices'}<=set(d):raise SetupError('Invalid Stratum settings.')
    try:
        if not isinstance(d['listen'],str):raise ValueError()
        ip=lan_ip(d['listen']);port=d['port'];maxdev=d['max_devices'];apis=d.get('axeos_ips',[]);fw=d.get('firewall',False)
        if type(port) is not int or not 1024<=port<=65535 or type(maxdev) is not int or not 1<=maxdev<=MAX_DEVICES or type(fw) is not bool:raise ValueError()
        if not isinstance(apis,list) or len(apis)>MAX_DEVICES or any(not isinstance(x,str) for x in apis):raise ValueError()
        return {'listen':ip,'port':port,'max_devices':maxdev,'axeos_ips':list(dict.fromkeys(lan_ip(x) for x in apis)),'firewall':fw}
    except (ValueError,TypeError):raise SetupError('Use a private local IPv4, port 1024–65535, 1–16 devices and valid private AxeOS IPs.')

def settings(path):
    d=read(path);return validate({'listen':d.get('listen','127.0.0.1'),'port':d.get('port',3333),'max_devices':d.get('max_devices',MAX_DEVICES),'axeos_ips':d.get('axeos_ips',[])})

def describe(path):
    ips=interfaces();d=read(path);s=settings(path)
    if not d.get('listen') and len(ips)==1:s['listen']=ips[0]
    return {'interfaces':ips,'settings':s,'saved':bool(d.get('listen')),'windows':os.name=='nt'}

def bind(settings):
    s=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    try:
        if os.name=='nt':s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        s.bind((settings['listen'],settings['port']));s.listen(32);s.setblocking(False);return s
    except OSError as e:
        s.close();raise SetupError('Cannot bind selected local IP/port. Check interface and port conflicts.') from e

def save(path,s):
    d=read(path);d.update({k:s[k] for k in ('listen','port','max_devices','axeos_ips')});d['genesis']=GENESIS
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='mining-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(d,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def firewall(s,kind="Stratum"):
    # Explicit opt-in. No elevation, shell, arbitrary script, or global firewall changes.
    if not s['firewall']:return 'Not requested'
    if os.name!='nt':return 'Windows firewall setup unavailable on this OS'
    if s['listen'].startswith('127.'):return 'Loopback: no firewall rule needed'
    ip,port=s['listen'],s['port'];name=f'BTCN2-Web-{kind}-{ip}-{port}'
    script=f"$ErrorActionPreference='Stop'; $r=Get-NetFirewallRule -Name '{name}' -ErrorAction SilentlyContinue; if ($r) {{ throw 'Rule already exists; inspect existing rule' }}; New-NetFirewallRule -Name '{name}' -DisplayName '{name}' -Direction Inbound -Action Allow -Protocol TCP -LocalAddress '{ip}' -LocalPort {port} -RemoteAddress LocalSubnet -Profile Domain,Private | Out-Null"
    try:
        exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
        subprocess.run([str(exe),'-NoProfile','-NonInteractive','-Command',script],capture_output=True,timeout=12,check=True)
        return 'LAN firewall rule created (Domain/Private profiles; not a reachability test)'
    except (OSError,subprocess.SubprocessError):return 'Firewall rule not created: existing rule, permissions or policy. Verify manually; server can still listen.'
