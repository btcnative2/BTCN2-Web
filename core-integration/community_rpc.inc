static RPCHelpMan getcommunityinfo()
{
    return RPCHelpMan{"getcommunityinfo", "Local off-chain Community relay status and recent messages.\n", {},
        RPCResult{RPCResult::Type::OBJ, "", "Community status", std::vector<RPCResult>{}}, RPCExamples{HelpExampleCli("getcommunityinfo", "")},
        [&](const RPCHelpMan&, const JSONRPCRequest& request) -> UniValue {
            return btcn2_community::Status(EnsureConnman(EnsureAnyNodeContext(request.context)));
        }};
}
static RPCHelpMan setcommunityenabled()
{
    return RPCHelpMan{"setcommunityenabled", "Opt in or out of experimental public Community relay.\n", {{"enabled", RPCArg::Type::BOOL, RPCArg::Optional::NO, "Enable relay"}},
        RPCResult{RPCResult::Type::OBJ, "", "Community status", std::vector<RPCResult>{}}, RPCExamples{HelpExampleCli("setcommunityenabled", "true")},
        [&](const RPCHelpMan&, const JSONRPCRequest& request) -> UniValue {
            auto& connman=EnsureConnman(EnsureAnyNodeContext(request.context));
            const auto error=btcn2_community::g_relay.Enable(request.params[0].get_bool());
            if(!error.empty())throw JSONRPCError(RPC_INVALID_PARAMETER,error);
            return btcn2_community::Status(connman);
        }};
}
static RPCHelpMan sendcommunitymessage()
{
    return RPCHelpMan{"sendcommunitymessage", "Queue one signed public message for compatible P2P peers. No delivery guarantee.\n", {{"text", RPCArg::Type::STR, RPCArg::Optional::NO, "Plain UTF-8 text, at most 1024 bytes"}},
        RPCResult{RPCResult::Type::OBJ, "", "Community status", std::vector<RPCResult>{}}, RPCExamples{HelpExampleCli("sendcommunitymessage", "\"Hello BTCN2\"")},
        [&](const RPCHelpMan&, const JSONRPCRequest& request) -> UniValue {
            auto& connman=EnsureConnman(EnsureAnyNodeContext(request.context));
            const auto error=btcn2_community::g_relay.Send(request.params[0].get_str());
            if(!error.empty())throw JSONRPCError(RPC_INVALID_PARAMETER,error);
            return btcn2_community::Status(connman);
        }};
}

static RPCHelpMan getcommunityhistory()
{
    return RPCHelpMan{"getcommunityhistory", "Read up to 100 locally stored public messages, newest first. No network request.\n",
        {{"before", RPCArg::Type::NUM, RPCArg::Optional::OMITTED, "Cursor returned by the previous page; omit or 0 for newest"}},
        RPCResult{RPCResult::Type::OBJ, "", "Local history page", std::vector<RPCResult>{}}, RPCExamples{HelpExampleCli("getcommunityhistory", "")},
        [&](const RPCHelpMan&, const JSONRPCRequest& request) -> UniValue {
            const int64_t before=request.params[0].isNull()?0:request.params[0].getInt<int64_t>();
            if(before<0)throw JSONRPCError(RPC_INVALID_PARAMETER,"Invalid Community history cursor.");
            return btcn2_community::g_relay.History(before);
        }};
}
