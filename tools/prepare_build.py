"""Sync build identity into HTML and service worker; use before packaging."""
import sys,re,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from release_identity import VERSION, BUILD
import updater
v=VERSION;b=BUILD; suffix=v.replace('.','')+'-b'+str(b)
p=ROOT/'public/index.html';s=p.read_text('utf-8')
s=re.sub(r'WEB V\d+\.\d+\.\d+(?: · Build \d+)?',f'WEB V{v} · Build {b:03}',s)
s=re.sub(r'Web V\d+\.\d+\.\d+(?: · Build \d+)?',f'Web V{v} · Build {b:03}',s)
s=re.sub(r'\?v=\d+(?:-b\d+)?','?v='+suffix,s)
s=re.sub(r'v.version!=="\d+\.\d+\.\d+"(?:\|\|v.build!==\d+)?',f'v.version!=="{v}"||v.build!=={b}',s)
p.write_text(s,'utf-8')
p=ROOT/'public/sw.js';s=p.read_text('utf-8');s=re.sub(r'btcn2-shell-\d+\.\d+\.\d+(?:-b\d+)?',f'btcn2-shell-{v}-b{b}',s);s=re.sub(r'\?v=\d+(?:-b\d+)?','?v='+suffix,s);p.write_text(s,'utf-8')
for name in updater.ASSETS:shutil.copyfile(ROOT/'public'/name,ROOT/'docs'/name)
print(f'Prepared Web {v} build {b}')
