static RPCHelpMan getminingnetwork()
{
    return RPCHelpMan{"getminingnetwork", "Read signed off-chain mining reports. Rates are self-reported, not proofs.\n", {},
        RPCResult{RPCResult::Type::OBJ, "", "Mining network reports", std::vector<RPCResult>{}}, RPCExamples{HelpExampleCli("getminingnetwork", "")},
        [&](const RPCHelpMan&, const JSONRPCRequest&) -> UniValue {return btcn2_community::g_relay.MiningStatus();}};
}
static RPCHelpMan setminingheartbeat()
{
    return RPCHelpMan{"setminingheartbeat", "Publish a voluntary signed off-chain mining report. Never supplies proof of work.\n",
        {{"name",RPCArg::Type::STR,RPCArg::Optional::NO,"Public node name"},{"mode",RPCArg::Type::STR,RPCArg::Optional::NO,"Mining mode"},{"running",RPCArg::Type::BOOL,RPCArg::Optional::NO,"Agent running"},{"height",RPCArg::Type::NUM,RPCArg::Optional::NO,"Candidate height"},{"parent",RPCArg::Type::STR_HEX,RPCArg::Optional::NO,"Parent hash"},{"rx_hps",RPCArg::Type::NUM,RPCArg::Optional::NO,"Reported RandomX H/s or -1 unknown"},{"sha_hps",RPCArg::Type::NUM,RPCArg::Optional::NO,"Reported SHA H/s or -1 unknown"}},
        RPCResult{RPCResult::Type::OBJ,"","Mining reports",std::vector<RPCResult>{}},RPCExamples{""},
        [&](const RPCHelpMan&,const JSONRPCRequest& request)->UniValue {
            btcn2_mining::Report r;r.name=request.params[0].get_str();r.mode=request.params[1].get_str();r.running=request.params[2].get_bool();r.height=request.params[3].getInt<int64_t>();r.parent=ParseHashV(request.params[4],"parent");r.rx=request.params[5].getInt<int64_t>();r.sha=request.params[6].getInt<int64_t>();
            const auto error=btcn2_community::g_relay.PublishMining(std::move(r));if(!error.empty())throw JSONRPCError(RPC_INVALID_PARAMETER,error);return btcn2_community::g_relay.MiningStatus();}};
}
