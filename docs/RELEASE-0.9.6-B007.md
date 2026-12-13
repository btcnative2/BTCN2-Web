# BTCN2 Web 0.9.6 Build 007

BTC Native2 — Rebooting the Spirit of Bitcoin 2009.

This Windows runtime targets API version 1 and requires a Core node with managed mining publication policy 1. The package uses the existing RSA publisher key. Build 001 Preview with that key can verify its signed manifest. For earlier public clients, install a verified compatible Core Qt package first.

For subsequent revisions the updater starts the staged executable in an isolated local check before changing the selected runtime. It verifies the backend and frontend identity and the served HTML. Stop mining before switching an active backend and reopen Web. If the distribution service is unavailable, reopen the installed Web locally. Keep the previous installation for recovery.

A new build has its own ZIP filename and checksum. Review the release checksums before installing manually.

Mining Studio also accepts the node's explicit foreground-verification status. Nodes that require a background audit must finish it before managed mining starts. The stalled-tip exception still requires explicit opt-in and the expected mainnet block hash.
