"""Apply only to a Core tree with Persistent Community V0.9.2 already installed."""
import argparse,pathlib,shutil
p=argparse.ArgumentParser();p.add_argument('core',type=pathlib.Path);p.add_argument('--check',action='store_true');a=p.parse_args();root=a.core.resolve();here=pathlib.Path(__file__).resolve().parent;changes={}
def edit(name,pairs):
 f=root/name;raw=f.read_bytes();crlf=b'\r\n' in raw;s=raw.decode().replace('\r\n','\n')
 for old,new in pairs:
  if s.count(old)!=1:raise SystemExit(f'Anchor mismatch: {name}: {old[:100]}')
  s=s.replace(old,new,1)
 changes[f]=s.replace('\n','\r\n' if crlf else '\n').encode()
edit('src/net.h',[('    bool m_community_announced{false};','''    bool m_community_announced{false};
    // Mining heartbeat state, message-processing thread only.
    int64_t m_mining_remote_until{0},m_mining_last_hello{0},m_mining_last_send{0},m_mining_recv_window{0};
    unsigned m_mining_recv_count{0};uint64_t m_mining_cursor{0};''')])
edit('src/protocol.h',[('    "n2cmmsg",','    "n2cmmsg",\n    "n2minhello",\n    "n2minstatus",')])
edit('src/btcn2_community_relay.h',[('#include <btcn2_community_store.h>','#include <btcn2_community_store.h>\n#include <btcn2_mining_relay.h>'),('    Store m_store;std::thread m_writer;','    Store m_store;std::thread m_writer;btcn2_mining::Relay m_mining;'),('    ~Relay(){Stop();}','''    ~Relay(){Stop();}
    std::string PublishMining(btcn2_mining::Report r){std::lock_guard lock(m_mutex);if(!m_ready)return "Node identity unavailable";return m_mining.Publish(std::move(r),m_key,m_pub,m_network);}
    UniValue MiningStatus(){std::lock_guard lock(m_mutex);return m_mining.Status(m_pub);}
    bool ReceiveMining(CNode& p,const std::string& type,DataStream& stream){if(type!="n2minhello"&&type!="n2minstatus")return false;std::lock_guard lock(m_mutex);if(!m_ready)return true;return m_mining.Receive(p,type,stream,m_pub,m_network);}
    std::vector<CSerializedNetMsg> TickMining(CNode& p){std::lock_guard lock(m_mutex);if(!m_ready)return {};return m_mining.Tick(p);}'''),('m_ready=false;m_key=CKey{};m_pub=CPubKey{};m_messages.clear();','m_ready=false;m_mining.Clear();m_key=CKey{};m_pub=CPubKey{};m_messages.clear();')])
edit('src/net_processing.cpp',[('    if (btcn2_community::g_relay.Receive(pfrom, msg_type, vRecv)) return;','    if (btcn2_community::g_relay.ReceiveMining(pfrom, msg_type, vRecv)) return;\n    if (btcn2_community::g_relay.Receive(pfrom, msg_type, vRecv)) return;'),('    for (auto& msg : btcn2_community::g_relay.Tick(*pto)) m_connman.PushMessage(pto, std::move(msg));','    for (auto& msg : btcn2_community::g_relay.TickMining(*pto)) m_connman.PushMessage(pto, std::move(msg));\n    for (auto& msg : btcn2_community::g_relay.Tick(*pto)) m_connman.PushMessage(pto, std::move(msg));')])
edit('src/rpc/net.cpp',[('void RegisterNetRPCCommands(CRPCTable& t)',(here/'mining_network_rpc.inc').read_text()+'\nvoid RegisterNetRPCCommands(CRPCTable& t)'),('        {"network", &getcommunityinfo},','        {"network", &getminingnetwork},\n        {"network", &setminingheartbeat},\n        {"network", &getcommunityinfo},')])
edit('src/rpc/client.cpp',[('    { "setcommunityenabled", 0, "enabled" },','    { "setcommunityenabled", 0, "enabled" },\n    { "setminingheartbeat", 2, "running" },\n    { "setminingheartbeat", 3, "height" },\n    { "setminingheartbeat", 5, "rx_hps" },\n    { "setminingheartbeat", 6, "sha_hps" },')])
f=root/'src/btcn2_mining_relay.h'
if f.exists():raise SystemExit('Mining relay already exists; refusing overwrite')
changes[f]=(here/'mining_relay.h').read_bytes()
f=root/'test/functional/p2p_btcn2_mining_network.py'
if f.exists():raise SystemExit('Functional test already exists; refusing overwrite')
changes[f]=(here/'p2p_btcn2_mining_network.py').read_bytes();print('Anchor checks passed:',len(changes))
if not a.check:
 backup=root/'mining-network-v094-backup'
 if backup.exists():raise SystemExit('Backup already exists; refusing overwrite')
 for f in changes:
  if f.exists():
   b=backup/f.relative_to(root);b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,b)
 for f,raw in changes.items():f.write_bytes(raw)
 print('Applied. Review git diff and build; backup:',backup)
