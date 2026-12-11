# Qt source integration for BTCN2 Web V0.8.9

Build this repository's Windows backend with `Build-Windows.cmd` (Python, PyInstaller and `cryptography` are required for the bundled runtime). Pass the resulting `dist/BTCN2-Web` directory to BTCN2 Core CMake as `-DBTCN2_EMBED_WEB_DIR=<absolute path>`, then build the `bitcoin-qt` target. The matching Core source is in [BTCN2-Core](https://github.com/btcnative2/BTCN2-Core/tree/feature/web-v0.8.9-embedded-qt).

Qt embeds the Web executable and its `_internal` directory. When Qt starts, it extracts these files to the selected network datadir under `Web/0.8.9` and checks file hashes before reusing them. The toolbar button launches that copy with loopback RPC authentication. Web still displays in the default browser; the browser view itself is not a Qt widget. This source update does not alter Core consensus, wallets or an existing datadir.
