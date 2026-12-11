import argparse,hashlib,ipaddress,json,os,re,secrets,ssl,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--listen',required=True);p.add_argument('--workers',nargs='+',required=True);p.add_argument('--openssl',default='openssl');a=p.parse_args()
ip=ipaddress.IPv4Address(a.listen)
if not (ip.is_loopback or any(ip in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))):p.error('Private LAN IPv4 required')
if not 1<=len(a.workers)<=64 or len(set(a.workers))!=len(a.workers) or any(not re.fullmatch(r'[A-Za-z0-9_-]{1,32}',n) for n in a.workers):p.error('Use 1–64 distinct worker names')
root=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'BTCN2-Web';root.mkdir(parents=True,exist_ok=True);config=root/'distributed.json';d=root/'lan-identity'
if config.exists() or d.exists():p.error('Existing LAN identity/config; refusing overwrite')
d.mkdir(mode=0o700);cert=d/'cert.pem';key=d/'key.pem'
subprocess.run([a.openssl,'req','-x509','-newkey','rsa:3072','-sha256','-nodes','-days','365','-subj','/CN=BTCN2 LAN Coordinator','-keyout',str(key),'-out',str(cert)],check=True,capture_output=True,timeout=90)
key.chmod(0o600);fp=hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest();workers={}
for name in a.workers:
    secret=secrets.token_urlsafe(32);workers[name]=hashlib.sha256(secret.encode()).hexdigest();f=d/(name+'.json');f.write_text(json.dumps({'host':str(ip),'port':3334,'worker':name,'cert_sha256':fp},indent=2),'utf-8');print(f'{name}: {f}\nWorker key (deliver privately): {secret}\n')
config.write_text(json.dumps({'listen':str(ip),'port':3334,'cert':str(cert),'key':str(key),'workers':workers},indent=2),'utf-8');config.chmod(0o600)
print('Created '+str(config)+'. Keep key.pem on host; send each worker only its JSON and own key securely.')
