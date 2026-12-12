"""V0.9.6 local RPC policy; no wire or consensus changes. Requires V0.9.4 relay."""
import argparse,shutil
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('core',type=Path);p.add_argument('--check',action='store_true');a=p.parse_args()
    root=a.core.resolve();here=Path(__file__).resolve().parent;f=root/'src/rpc/net.cpp'
    if not (root/'src/btcn2_mining_relay.h').is_file():raise SystemExit('Install V0.9.4 relay first.')
    raw=f.read_bytes();crlf=b'\r\n' in raw;s=raw.decode().replace('\r\n','\n')
    if 'managed_publication_policy' in s:raise SystemExit('Publication policy already present; inspect existing source.')
    # Local RPC snapshot advertises a capability, not a consensus rule or network-wide guarantee.
    old='[&](const RPCHelpMan&, const JSONRPCRequest&) -> UniValue {return btcn2_community::g_relay.MiningStatus();}};'
    new='''[&](const RPCHelpMan&, const JSONRPCRequest&) -> UniValue {
            UniValue result=btcn2_community::g_relay.MiningStatus();
            result.pushKV("managed_publication_policy", 1);
            return result;}};'''
    schema_old='''static RPCResult MiningStatusResult()
{
    return RPCResult{RPCResult::Type::OBJ, "", "Signed mining reports", {
        {RPCResult::Type::STR_HEX, "node_id", "Local public node identity"},'''
    schema_new=schema_old+'''
        {RPCResult::Type::NUM, "managed_publication_policy", "Required local publication policy for managed miners"},'''
    pairs=[(old,new),(schema_old,schema_new),('Publish a voluntary signed off-chain mining report.', 'Publish a signed off-chain mining report. Official managed mining requires publication.'),('            const auto error=btcn2_community::g_relay.PublishMining(std::move(r));','''            if (r.running) {
                auto& chainman=EnsureChainman(EnsureAnyNodeContext(request.context));
                LOCK(cs_main);
                const auto* tip=chainman.ActiveChain().Tip();
                if (!tip || r.parent!=tip->GetBlockHash() || r.height!=int64_t{tip->nHeight}+1) {
                    throw JSONRPCError(RPC_INVALID_PARAMETER,"Mining heartbeat must report the current local tip");
                }
            } // Release cs_main before taking the relay lock; a subsequent tip change is filtered by summary.
            const auto error=btcn2_community::g_relay.PublishMining(std::move(r));'''),('if(!error.empty())throw JSONRPCError(RPC_INVALID_PARAMETER,error);return btcn2_community::g_relay.MiningStatus();}};', '''if(!error.empty())throw JSONRPCError(RPC_INVALID_PARAMETER,error);
            UniValue result=btcn2_community::g_relay.MiningStatus();
            result.pushKV("managed_publication_policy", 1);
            return result;}};''')]
    for old,new in pairs:
        if s.count(old)!=1:raise SystemExit('Anchor mismatch: '+old[:110])
        s=s.replace(old,new,1)
    dest=root/'test/functional/p2p_btcn2_mandatory_publication.py';backup=root/'mandatory-publication-v096-backup'
    if dest.exists() or backup.exists():raise SystemExit('Existing backup or test; refusing overwrite.')
    print('Anchor checks passed: 5; no consensus or P2P wire change.')
    if a.check:return
    b=backup/f.relative_to(root);b.parent.mkdir(parents=True);shutil.copy2(f,b)
    f.write_bytes(s.replace('\n','\r\n' if crlf else '\n').encode());shutil.copy2(here/dest.name,dest)
    print('Applied. Review diff, build and run tests. Backup:',backup)
if __name__=='__main__':main()
