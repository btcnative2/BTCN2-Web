# BTCN2 Web V0.6

BTCN2 Web is an independent frontend for BTC Native2. The Classic Modern layout keeps Home, Explorer, Mining, Community, and Resources, with a 3D chain view, mempool treemap, block template, block details, and transaction details. Community notes are stored in the browser only.

## Public website

The `public/` directory deploys to [GitHub Pages](https://btcnative2.github.io/BTCN2-Web/) through `.github/workflows/pages.yml`. Pages contains no node RPC credentials or wallet data. `public/gateways.json` currently has no public gateway, so the static information works while live blockchain data reports **Gateway Unavailable**. A gateway must be an independently deployed HTTPS, read-only service; do not expose Core RPC port 19431 or the local Web port 19480 to the Internet.

## Local desktop mode

Package `BTCN2-Web.exe`, `public/`, `version.json`, and `publisher-key.json` in a `Web/` directory beside BTCN2 Qt. The Qt toolbar button launches the bundled executable and opens the default browser at `http://127.0.0.1:19480/`. The launcher verifies BTCN2 mainnet RPC on loopback using the node's cookie; it does not create blocks, transactions, or wallet calls. If the local service is unavailable, it reports the failure and opens Public Mode. The bundled frontend works without Internet. The packaged launcher does not require Python on the end user's computer.

The Qt integration enables cookie-authenticated loopback RPC when the Web launcher is packaged and the user has not explicitly disabled or changed RPC settings. Custom datadir, RPC port, and cookie path are passed to the launcher. Core, wallet, consensus, and datadir formats are unchanged.

## Mobile Public Mode and gateway

`gateway.py` implements a fixed read-only API (`version`, `status`, `live`, `block`, `tx`, `mempool`). It binds only to `127.0.0.1:19481`; a production operator must supply HTTPS, access controls, rate limits, and monitoring through a separate reverse proxy. The browser validates the gateway's service, API version, mainnet identity, and pinned genesis before using it, and fails over between configured gateways. No public gateway is currently configured or claimed to be operating.

## Signed frontend updates

The launcher only accepts a stable GitHub Release with a publisher-signed manifest, a matching SHA-256 asset, an exact frontend file allowlist, and a compatible backend API. It rejects downgraded, oversized, or unsafe ZIP content and retains the previous verified cache if an update fails. It never downloads or executes Core, Python, EXE, DLL, PowerShell, or CMD code. **No official publisher key has been provisioned, so automatic updates are disabled.**

To enable releases, the maintainer must generate an encrypted signing key outside this repository with `py -3 tools/publish.py keygen PATH_TO_PRIVATE_PEM`, safeguard the key and password, commit only `publisher-key.json`, rebuild the trusted launcher, and publish a signed stable release using `tools/publish.py release`. Do not place the private key in GitHub, build artifacts, or the Core package.

## Development and verification

Run `py -3 -m unittest discover -s tests` for backend, gateway, and updater tests. Run `py -3 launcher.py --no-browser --offline` against a local BTCN2 node with loopback RPC enabled. `Build-Windows.cmd` builds the PyInstaller executable; see `README-V0.6-VI.md` for additional Vietnamese notes. Pages deployment uses `public/` directly; `docs/` is a source archive from the V0.6 ZIP and is not the Pages source.

License: MIT. BTCN2 Core has its own repository and release process.
