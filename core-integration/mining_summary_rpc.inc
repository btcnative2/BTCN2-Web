// Off-chain telemetry only. Do not hold cs_main while taking the relay mutex.
static UniValue MiningNetworkSummary(const JSONRPCRequest& request)
{
    auto& chainman = EnsureChainman(EnsureAnyNodeContext(request.context));
    uint256 parent;
    int height{-1};
    {
        LOCK(cs_main);
        if (const auto* tip = chainman.ActiveChain().Tip()) {
            parent = tip->GetBlockHash(); height = tip->nHeight;
        }
    }
    const UniValue snapshot = btcn2_community::g_relay.MiningStatus();
    int active{0}, same{0}, rx_count{0}, sha_count{0};
    double rx{0}, sha{0}; // Bounded telemetry estimates, not monetary quantities.
    for (const auto& row : snapshot["reports"].getValues()) {
        if (!row["running"].get_bool() || row["age"].getInt<int64_t>() >= 90) continue;
        ++active;
        if (height < 0 || row["parent"].get_str() != parent.GetHex() || row["height"].getInt<int64_t>() != int64_t{height} + 1) continue;
        ++same;
        const auto r = row["rx_hps"].getInt<int64_t>(), s = row["sha_hps"].getInt<int64_t>();
        if (r >= 0) {rx += static_cast<double>(r); ++rx_count;}
        if (s >= 0) {sha += static_cast<double>(s); ++sha_count;}
    }
    bool current{false};
    {
        LOCK(cs_main);
        const auto* tip = chainman.ActiveChain().Tip();
        current = tip && height >= 0 && tip->GetBlockHash() == parent;
    }
    UniValue result{UniValue::VOBJ};
    result.pushKV("supported", true);
    result.pushKV("active_reporting_nodes", active);
    result.pushKV("tip", current ? UniValue{parent.GetHex()} : UniValue{});
    result.pushKV("height", current ? UniValue{height} : UniValue{});
    result.pushKV("same_tip_miners", current ? UniValue{same} : UniValue{});
    result.pushKV("excluded_miners", current ? UniValue{active-same} : UniValue{});
    result.pushKV("rx_hps_reporters", current ? UniValue{rx_count} : UniValue{});
    result.pushKV("sha_hps_reporters", current ? UniValue{sha_count} : UniValue{});
    result.pushKV("rx_hps", current && rx_count ? UniValue{rx} : UniValue{});
    result.pushKV("sha_hps", current && sha_count ? UniValue{sha} : UniValue{});
    return result;
}

static RPCHelpMan getminingnetworksummary()
{
    return RPCHelpMan{"getminingnetworksummary", "Sum fresh voluntary mining reports for the local active tip. Not a global network hashrate or proof of work. Unknown rates are null.\n", {},
        RPCResult{RPCResult::Type::OBJ, "", "Same-tip mining report summary", std::vector<RPCResult>{}}, RPCExamples{HelpExampleCli("getminingnetworksummary", "")},
        [&](const RPCHelpMan&, const JSONRPCRequest& request) -> UniValue {return MiningNetworkSummary(request);}};
}
