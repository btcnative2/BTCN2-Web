"""Anchor-checked V0.9.2 integration for a CLEAN Core c3ec5575 worktree.
Never run over V0.9.1-applied Core; use a separate clean source/worktree.
"""
import argparse, pathlib, shutil
HERE=pathlib.Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('core',type=pathlib.Path);p.add_argument('--check',action='store_true');a=p.parse_args();root=a.core.resolve()
def replace(s,old,new,path):
    if s.count(old)!=1:raise SystemExit(f'Anchor mismatch or already applied: {path}: {old[:80]!r}')
    return s.replace(old,new,1)
changes={}
def edit(name,pairs):
    f=root/name;raw=f.read_bytes();crlf=b'\r\n' in raw;s=raw.decode('utf-8').replace('\r\n','\n')
    for old,new in pairs:s=replace(s,old,new,name)
    changes[f]=s.replace('\n','\r\n' if crlf else '\n').encode()
edit('src/net.h',[('    std::atomic_bool fSuccessfullyConnected{false};','''    std::atomic_bool fSuccessfullyConnected{false};
    // Community state: msgproc thread, except remote_until read by RPC.
    std::atomic<int64_t> m_community_remote_until{0};
    uint64_t m_community_epoch{0}, m_community_cursor{0};
    int64_t m_community_last_hello{0}, m_community_last_send{0}, m_community_recv_window{0};
    unsigned m_community_recv_count{0};
    bool m_community_announced{false};''')])
edit('src/net_processing.cpp',[
    ('#include <net_processing.h>','#include <net_processing.h>\n#include <btcn2_community_relay.h>'),
    ('    if (msg_type == NetMsgType::SENDHEADERS) {','    if (btcn2_community::g_relay.Receive(pfrom, msg_type, vRecv)) return;\n\n    if (msg_type == NetMsgType::SENDHEADERS) {'),
    ('    MaybeSendFeefilter(*pto, *peer, current_time);\n    return true;','    MaybeSendFeefilter(*pto, *peer, current_time);\n    for (auto& msg : btcn2_community::g_relay.Tick(*pto)) m_connman.PushMessage(pto, std::move(msg));\n    return true;')])
edit('src/protocol.h',[('    NetMsgType::VERSION,\n    NetMsgType::VERACK,','    NetMsgType::VERSION,\n    NetMsgType::VERACK,\n    "n2cmhello",\n    "n2cmmsg",')])
edit('src/rpc/net.cpp',[('#include <rpc/server.h>','#include <rpc/server.h>\n#include <btcn2_community_relay.h>'),('void RegisterNetRPCCommands(CRPCTable& t)',(HERE/'community_rpc.inc').read_text(encoding='utf-8')+'void RegisterNetRPCCommands(CRPCTable& t)'),('        {"network", &getconnectioncount},','        {"network", &getcommunityinfo},\n        {"network", &getcommunityhistory},\n        {"network", &setcommunityenabled},\n        {"network", &sendcommunitymessage},\n        {"network", &getconnectioncount},')])
edit('src/rpc/client.cpp',[('    { "setnetworkactive", 0, "state" },','    { "setnetworkactive", 0, "state" },\n    { "setcommunityenabled", 0, "enabled" },\n    { "getcommunityhistory", 0, "before" },')])
edit('src/init.cpp',[
    ('#include <net_processing.h>','#include <net_processing.h>\n#include <btcn2_community_relay.h>'),
    ('    if (node.connman) node.connman->Stop();','    if (node.connman) node.connman->Stop();\n    btcn2_community::g_relay.Stop();'),
    ('    if (!node.connman->Start(scheduler, connOptions)) {','    btcn2_community::g_relay.Start(args.GetDataDirNet(), chainparams.GenesisBlock().GetHash(), args.GetBoolArg("-communityautojoin", false));\n    if (!node.connman->Start(scheduler, connOptions)) {'),
    ('    argsman.AddArg("-server", "Accept command line and JSON-RPC commands", ArgsManager::ALLOW_ANY, OptionsCategory::RPC);','    argsman.AddArg("-communityautojoin", "Opt in to public off-chain Community relay on startup (default: 0)", ArgsManager::ALLOW_ANY, OptionsCategory::CONNECTION);\n    argsman.AddArg("-server", "Accept command line and JSON-RPC commands", ArgsManager::ALLOW_ANY, OptionsCategory::RPC);')])
# SQLite must also be found for wallet-disabled node builds. It is already required for standard wallet builds.
edit('CMakeLists.txt',[('if(ENABLE_WALLET)\n  if(VCPKG_TARGET_TRIPLET)\n    # Use of the `unofficial::` namespace is a vcpkg package manager convention.','if(TRUE) # SQLite is also used by the off-chain Community store.\n  if(VCPKG_TARGET_TRIPLET)\n    # Use of the `unofficial::` namespace is a vcpkg package manager convention.')])
edit('src/CMakeLists.txt',[('target_link_libraries(bitcoin_node\n  PRIVATE\n    core_interface','target_link_libraries(bitcoin_node\n  PRIVATE\n    SQLite3::SQLite3\n    core_interface')])
# Share library initialization and shutdown with the wallet without changing wallet tables/keys.
wallet_old='''        if (++g_sqlite_count == 1) {
            // Setup logging
            int ret = sqlite3_config(SQLITE_CONFIG_LOG, ErrorLogCallback, nullptr);
            if (ret != SQLITE_OK) {
                throw std::runtime_error(strprintf("SQLiteDatabase: Failed to setup error log: %s\\n", sqlite3_errstr(ret)));
            }
            // Force serialized threading mode
            ret = sqlite3_config(SQLITE_CONFIG_SERIALIZED);
            if (ret != SQLITE_OK) {
                throw std::runtime_error(strprintf("SQLiteDatabase: Failed to configure serialized threading mode: %s\\n", sqlite3_errstr(ret)));
            }
        }
        int ret = sqlite3_initialize(); // This is a no-op if sqlite3 is already initialized
        if (ret != SQLITE_OK) {
            throw std::runtime_error(strprintf("SQLiteDatabase: Failed to initialize SQLite: %s\\n", sqlite3_errstr(ret)));
        }'''
wallet_cleanup='''    if (--g_sqlite_count == 0) {
        int ret = sqlite3_shutdown();
        if (ret != SQLITE_OK) {
            LogPrintf("SQLiteDatabase: Failed to shutdown SQLite: %s\\n", sqlite3_errstr(ret));
        }
    }'''
edit('src/wallet/sqlite.cpp',[('#include <wallet/sqlite.h>','#include <wallet/sqlite.h>\n#include <btcn2_community_sqlite_runtime.h>'),(wallet_old,'        if (g_sqlite_count == 0) btcn2_community::SQLiteRuntime::Acquire(ErrorLogCallback);\n        ++g_sqlite_count;'),(wallet_cleanup,'    if (--g_sqlite_count == 0) btcn2_community::SQLiteRuntime::Release();')])
for dest,source in [('src/btcn2_community_relay.h','community_relay.h'),('src/btcn2_community_store.h','community_store.h'),('src/btcn2_community_sqlite_runtime.h','btcn2_community_sqlite_runtime.h'),('test/functional/p2p_btcn2_community.py','p2p_btcn2_community.py')]:
    f=root/dest
    if f.exists():raise SystemExit(f'Refusing overwrite: {f}')
    changes[f]=(HERE/source).read_bytes()
print('Anchor checks passed:',len(changes),'files')
if not a.check:
    backup=root/'community-v092-backup'
    if backup.exists():raise SystemExit('Backup already exists; refusing to overwrite')
    for f in changes:
        if f.exists():
            b=backup/f.relative_to(root);b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,b)
    for f,raw in changes.items():f.write_bytes(raw)
    print('Applied; backup:',backup,'(new files listed in this script). Review git diff before build.')
