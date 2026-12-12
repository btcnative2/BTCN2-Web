# V0.9.6 Build 001 — Build Revision Preview

See [Build Revision guide (VI)](README-V0.9.6-BUILD-REVISION-VI.md). Signed full-runtime updates require a newly built compatible Qt and a provisioned publisher key.

# V0.9.6 — Mandatory Mining Publication Preview

Current instructions: [README-V0.9.6-MANDATORY-PUBLICATION-VI.md](README-V0.9.6-MANDATORY-PUBLICATION-VI.md). Official managed mining requires signed local publication; upgrade Core before starting. Prior release notes are historical.

# V0.9.5 — Real-time Mining Statistics Preview

Current instructions: [README-V0.9.5-REALTIME-MINING-VI.md](README-V0.9.5-REALTIME-MINING-VI.md). Core upgrade adds `getminingnetworksummary`; prior release notes below are historical.

# V0.9.4 — Live Mining Network Preview

Current instructions: [README-V0.9.4-LIVE-MINING-NETWORK-VI.md](README-V0.9.4-LIVE-MINING-NETWORK-VI.md). Requires Core heartbeat integration for remote miner reports; previous versions below are historical.

# V0.9.3 — Adaptive Hybrid Mining Preview

Current instructions: [README-V0.9.3-HYBRID-MINING-VI.md](README-V0.9.3-HYBRID-MINING-VI.md). Requires a new Core build for Hybrid; Community V0.9.2 retained.

# V0.9.2 — Persistent Community Preview

Current instructions: [README-V0.9.2-PERSISTENT-COMMUNITY-VI.md](README-V0.9.2-PERSISTENT-COMMUNITY-VI.md). Requires a new Core build; previous sections are historical.

# V0.8.9 — Integrated Distributed Mining Setup

**Current instructions:** [README-V0.8.9-VI.md](README-V0.8.9-VI.md). Full backend + frontend upgrade required. Older sections below are historical.

# V0.8.8 — Mining Session Recovery

**Current instructions:** [README-V0.8.8-VI.md](README-V0.8.8-VI.md). Full backend + frontend upgrade required. Older instructions below are historical.

# V0.8.5 — ASIC Device Monitor

**Current instructions:** [README-V0.8.5-VI.md](README-V0.8.5-VI.md). Full backend + frontend upgrade required. Older instructions below are historical.

# V0.8.2 — CPU Threads & Compact Metrics

**Current instructions:** [README-V0.8.2-VI.md](README-V0.8.2-VI.md). Install the complete package, not a frontend-only update. The previous sections below are historical.

# V0.8.1 — Local Mining Ready

**Current instructions:** [README-V0.8.1-VI.md](README-V0.8.1-VI.md). `Start.cmd` now enables local mining control and authorizes the browser automatically; it does not start hashing. Older setup instructions below are historical. Use `--read-only` for read-only mode. LAN and ASIC configuration in V0.8 docs remains applicable, except manual token entry.

# BTCN2 Web V0.4 — Classic Modern Live Explorer

A separate local website, upgraded from V0.3. Python 3 standard library only; HTML/CSS/JavaScript, no build or CDN required. No changes to BTCN2 Core, consensus, wallet or blockchain files. The backend binds only to 127.0.0.1 and uses a fixed read-only RPC allowlist. Do not expose this development web server or RPC publicly.

## Windows installation
1. Exit the old website's Python console (Ctrl+C). Do not close the BTCN2 Qt node if it already has RPC enabled.
2. Extract this archive into a NEW directory, not over V0.3. Run Start.cmd. It refuses to start if port 19480 is occupied, so an old server cannot silently serve V0.4.
3. Open http://127.0.0.1:19480/?v=04#Home. The header must show WEB V0.4 on desktop. Ctrl+F5 if needed. http://127.0.0.1:19480/api/version should report version 0.4.
4. If Qt is not running, start your existing executable with the flags below. If Qt is already running without RPC, exit it safely before relaunching. Do not start a second Qt instance sharing the same datadir.

```powershell
& "C:\BTCN2Build\BTCN2-V4.2.0-Pending-Relay-Patch\BTCN2-Qt-V4.2.0.exe" `
  -chain=main -dnaprivatetestnet=0 -server=1 `
  -rpcbind=127.0.0.1 -rpcallowip=127.0.0.1 -rpcport=19431
```

Default cookie: `%LOCALAPPDATA%\BTCNative2-V4.1\.cookie` (read afresh per request). Optional environment settings before starting: BTCN2_COOKIE, BTCN2_RPC_PORT, BTCN2_WEB_PORT. Do not share cookie contents. If needed, use `set BTCN2_WEB_PORT=19481` in cmd before calling Start.cmd; the launcher opens the configured port.

## Explorer
- Eight most recent active-chain blocks, scrollable isometric cubes with connections. New block animation and movement of existing cubes on tip changes. Decorative cube faces do not represent transaction counts.
- Local block candidate, outlined separately from confirmed blocks. A placeholder at tip+1 is not a mined or actual candidate block. RPC rejection codes are displayed; -10 is initial block download, -9 is insufficient peer connectivity. A template never implies progress or guaranteed mining reward. Candidate contents exclude coinbase.
- Live mempool treemap with area proportional to reported virtual size; weight/4 approximates size when only weight is available. Unknown sizes use equal fallback weights, unknown fee rates are neutral. Fee shading in base units/vB. Up to 200 displayed transactions per map. Clicking a block or transaction opens a detail panel. Known block hash is passed for historical block transaction lookup. Confirmed tx fees may be unavailable.
- Block, Transaction, Mempool and Template details include current Live Mempool and Live Block Template. Transaction flow uses actual inputs/outputs (first 12 each, raw RPC available separately). Address history still requires an indexer. Arbitrary historical tx lookup still may require txindex. If a pending tx disappears without a successful confirmation lookup, it is not assumed confirmed.
- Polling every 10 seconds while Explorer is visible; backend snapshot cache 4 seconds. Unavailable RPC methods do not hide independent status data. Stale snapshots labeled. No fake live data. No forced IBD bypass. CSS reduced-motion support. Mobile layout stacks panels; chain scrolls horizontally.
- Home, Mining, Resources and local Community notebook preserved. Community is browser-local, not P2P. No public gateway or PWA in this build.

## Verification and limitations
Python syntax, JavaScript syntax, mock RPC backend and Chromium DOM interaction tests passed (IBD template rejection, block and transaction details, known block transaction lookup, mempool, new tip, template availability, mobile width, disconnected/stale state). The container blocks direct Chromium navigation; tests used inline copies of the exact frontend assets and a fetch bridge to the local backend with a mock RPC server; polling interval shortened in the test harness. Not a live BTCN2 node or Windows test. No guarantee that BTCN2's custom getblocktemplate parameters are compatible; the current call uses rules=[segwit] and exposes failure code. No individual TX flight animation into a confirmed block yet: maps update and new chain blocks slide in. No address indexer or full history implementation.

## V0.4 Home update
English editorial summaries of the Bitcointalk mining ANN (topic 5601566) and v4.2.0 announcement (topic 5602031), a mining-flow diagram, technical comparison with Bitcoin, and linked sources. Static content remains available offline; network metrics still come from RPC. Explorer logic is unchanged. No claims of equivalent security, profit or proven decentralization.

For CPU V3 experimental mode and V0.7.1 instructions, read README-V0.7.1-VI.md first.

## V0.7.2
See [README-V0.7.2-VI.md](README-V0.7.2-VI.md) for automatic backend replacement and cache versioning.

## V0.8.0
See [README-V0.8-VI.md](README-V0.8-VI.md) for experimental distributed LAN mining.


## Global Community preview (V0.9.1)
See [V0.9.1 Core relay integration guide (VI)](README-V0.9.1-GLOBAL-COMMUNITY-VI.md). Core integration must be built first.

## Historical Community preview (V0.9.0)
See [Community Preview guide (VI)](README-V0.9.0-COMMUNITY-VI.md). This is an experimental local Web build, not a Core update.
