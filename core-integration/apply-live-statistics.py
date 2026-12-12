"""Add read-only realtime mining summary RPC to a Core with V0.9.4 mining relay."""
import argparse
from pathlib import Path
import shutil

def main():
    p=argparse.ArgumentParser();p.add_argument('core',type=Path);p.add_argument('--check',action='store_true');a=p.parse_args()
    root=a.core.resolve();here=Path(__file__).resolve().parent;f=root/'src/rpc/net.cpp'
    if not (root/'src/btcn2_mining_relay.h').is_file():raise SystemExit('Apply V0.9.4 mining network patch first, if absent.')
    raw=f.read_bytes();crlf=b'\r\n' in raw;s=raw.decode().replace('\r\n','\n')
    if 'static RPCHelpMan getminingnetworksummary()' in s:raise SystemExit('Summary already present; inspect existing implementation, do not overwrite.')
    for old,new in [('static RPCHelpMan getminingnetwork()', (here/'mining_summary_rpc.inc').read_text()+'\nstatic RPCHelpMan getminingnetwork()'),('        {"network", &getminingnetwork},','        {"network", &getminingnetwork},\n        {"network", &getminingnetworksummary},')]:
        if s.count(old)!=1:raise SystemExit('Anchor mismatch: '+old)
        s=s.replace(old,new,1)
    dest=root/'test/functional/p2p_btcn2_mining_summary.py';backup=root/'live-statistics-v095-backup'
    if dest.exists() or backup.exists():raise SystemExit('Existing test/backup; refusing overwrite.')
    print('Anchor checks passed: 2; V0.9.4 relay present')
    if a.check:return
    b=backup/f.relative_to(root);b.parent.mkdir(parents=True);shutil.copy2(f,b)
    f.write_bytes(s.replace('\n','\r\n' if crlf else '\n').encode());shutil.copy2(here/dest.name,dest)
    print('Applied; review diff, build Core Qt/CLI/daemon, run functional tests. Backup:',backup)
if __name__=='__main__':main()
