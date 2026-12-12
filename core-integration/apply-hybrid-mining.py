#!/usr/bin/env python3
"""Apply optional mining-only RPC extension to the V4.2.0 source (also after Community patch)."""
import argparse
from pathlib import Path

PATCHES = {
'src/dna/rx_capacity_ticket.h': [
('    bool Verify(const uint256& job_id, uint64_t ticket_nonce, const RXTarget& target);', '''    bool Verify(const uint256& job_id, uint64_t ticket_nonce, const RXTarget& target);
    // Mining only: scan a bounded contiguous window using independent VMs and a shared cache.
    std::optional<uint64_t> SearchMiningBatch(const uint256& job_id, uint64_t start, uint64_t count, unsigned threads, const RXTarget& target);'''),
('    const uint256 m_parent;', '    bool CalculateWithVM(randomx_vm* vm, const uint256& job_id, uint64_t ticket_nonce, RXTarget& digest_be);\n    const uint256 m_parent;')],
'src/dna/rx_capacity_ticket.cpp': [
('#include <array>', '#include <array>\n#include <future>\n#include <memory>\n#include <stdexcept>'),
('    if (!Ready()) return false;\n    std::vector<uint8_t> bytes(INPUT_DOMAIN.begin(), INPUT_DOMAIN.end());', '''    return CalculateWithVM(m_vm, job_id, ticket_nonce, digest_be);
}

bool RXCapacityVerifier::CalculateWithVM(randomx_vm* vm, const uint256& job_id, uint64_t ticket_nonce, RXTarget& digest_be)
{
    if (!vm) return false;
    std::vector<uint8_t> bytes(INPUT_DOMAIN.begin(), INPUT_DOMAIN.end());'''),
('    randomx_calculate_hash(m_vm, bytes.data(), bytes.size(), digest_be.data());', '    randomx_calculate_hash(vm, bytes.data(), bytes.size(), digest_be.data());'),
('bool RXCapacityVerifier::Verify(', '''std::optional<uint64_t> RXCapacityVerifier::SearchMiningBatch(const uint256& job_id, uint64_t start, uint64_t count, unsigned threads, const RXTarget& target)
{
    if (!Ready() || !count || count > 32 || threads < 2 || threads > 32) throw std::runtime_error("Invalid parallel RX batch");
    const unsigned workers = static_cast<unsigned>(std::min<uint64_t>(threads, count));
    std::vector<std::future<std::optional<uint64_t>>> tasks;
    tasks.reserve(workers);
    // Each task owns its VM; initialized cache is read-only while tasks run.
    // Complete every nonce in the batch so next_rx_nonce remains exact.
    for (unsigned i = 0; i < workers; ++i) {
        tasks.emplace_back(std::async(std::launch::async, [&, i] {
            std::unique_ptr<randomx_vm, decltype(&randomx_destroy_vm)> vm{randomx_create_vm(RANDOMX_FLAG_DEFAULT, m_cache, nullptr), randomx_destroy_vm};
            if (!vm) throw std::runtime_error("Cannot allocate RX mining VM");
            std::optional<uint64_t> first;
            RXTarget digest{};
            for (uint64_t offset = i; offset < count; offset += workers) {
                const uint64_t nonce = start + offset;
                if (!CalculateWithVM(vm.get(), job_id, nonce, digest)) throw std::runtime_error("RX mining calculation failed");
                if (CheckRXDigestTarget(digest, target, target) && !first) first = nonce;
            }
            return first;
        }));
    }
    std::optional<uint64_t> first;
    for (auto& task : tasks) {
        const auto result = task.get();
        if (result && (!first || *result < *first)) first = result;
    }
    return first;
}

bool RXCapacityVerifier::Verify(''')],
'src/rpc/mining.cpp': [
('            {"work_only", RPCArg::Type::BOOL, RPCArg::Default{false}, "Return a ticketed block candidate for an external SHA miner"},', '''            {"work_only", RPCArg::Type::BOOL, RPCArg::Default{false}, "Return a ticketed block candidate for an external SHA miner"},
            {"rx_threads", RPCArg::Type::NUM, RPCArg::Default{1}, "Mining-only RandomX threads (1..32; parallel work_only batches max 32 tries)"},'''),
('            const bool work_only{request.params[4].isNull() ? false : request.params[4].get_bool()};', '''            const bool work_only{request.params[4].isNull() ? false : request.params[4].get_bool()};
            const int rx_threads{request.params[5].isNull() ? 1 : request.params[5].getInt<int>()};
            if (rx_threads < 1 || rx_threads > 32 || (rx_threads > 1 && (!work_only || rx_budget > 32))) {
                throw JSONRPCError(RPC_INVALID_PARAMETER, "Parallel RX requires work_only and 1..32 tries/threads");
            }'''),
('            for (uint64_t rx_nonce{static_cast<uint64_t>(rx_start)};\n                 rx_nonce < static_cast<uint64_t>(rx_start) + rx_budget &&', '''            std::optional<uint64_t> parallel_ticket;
            if (rx_threads > 1 && !chainman.m_interrupt) {
                parallel_ticket = verifier.SearchMiningBatch(*job, static_cast<uint64_t>(rx_start), rx_budget, static_cast<unsigned>(rx_threads), *target);
                rx_attempts = rx_budget;
            }
            for (uint64_t rx_nonce{rx_threads > 1 ? parallel_ticket.value_or(static_cast<uint64_t>(rx_start) + rx_budget) : static_cast<uint64_t>(rx_start)};
                 rx_nonce < static_cast<uint64_t>(rx_start) + rx_budget &&'''),
('''                ++rx_attempts;
                if (!verifier.Calculate(*job, rx_nonce, digest)) break;
                if (!dna::CheckRXDigestTarget(digest, *target, *target)) continue;
                ++tickets_found;''','''                if (rx_threads == 1) {
                    ++rx_attempts;
                    if (!verifier.Calculate(*job, rx_nonce, digest)) break;
                    if (!dna::CheckRXDigestTarget(digest, *target, *target)) continue;
                }
                ++tickets_found;'''),
('                    result.pushKV("next_rx_nonce", rx_nonce + 1);\n                    result.pushKV("ticket_nonce", rx_nonce);','                    result.pushKV("next_rx_nonce", static_cast<uint64_t>(rx_start) + rx_attempts);\n                    result.pushKV("ticket_nonce", rx_nonce);')],
'src/rpc/client.cpp': [('    { "dnacapacitymine", 4, "work_only" },','    { "dnacapacitymine", 4, "work_only" },\n    { "dnacapacitymine", 5, "rx_threads" },')]
}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('core',type=Path);ap.add_argument('--check',action='store_true');args=ap.parse_args()
    outputs={}
    for path,changes in PATCHES.items():
        p=args.core/path; s=p.read_text(encoding='utf-8')
        # Restrict RPC patch to exact method to avoid similar code elsewhere.
        prefix=suffix=''
        if path=='src/rpc/mining.cpp':
            i=s.index('static RPCHelpMan dnacapacitymine()'); j=s.index('static RPCHelpMan dnasettlementpreview()',i);prefix,s,suffix=s[:i],s[i:j],s[j:]
        for old,new in changes:
            if s.count(old)!=1 or new in s: raise SystemExit('Anchor mismatch/already patched: '+path+' '+old[:100])
            s=s.replace(old,new,1)
        outputs[p]=prefix+s+suffix
    if not args.check:
        for p,s in outputs.items():p.write_text(s,encoding='utf-8')
    print(('CHECK' if args.check else 'APPLIED')+': %d files; %d exact anchors'%(len(outputs),sum(map(len,PATCHES.values()))))
if __name__=='__main__':main()
