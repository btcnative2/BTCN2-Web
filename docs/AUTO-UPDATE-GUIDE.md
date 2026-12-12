# Web runtime automatic updates

The Qt-integrated updater reads GitHub's latest release metadata, then fetches the version-tagged `runtime-manifest.json` and build-specific Windows ZIP. The manifest is authenticated with the publisher public key and checked for repository, stable channel, API and Core compatibility, version/build identity, asset name, size, and SHA-256. The ZIP marker is checked before extraction. A build directory is immutable: publish each build once and never reuse or replace its asset.

For Web-only updates, use one GitHub Release per version (for example `v0.9.6`) and monotonically increasing `build` values within that version. Upload a new uniquely named ZIP for each build; update the release's manifest asset only if the repository's current GitHub release policy permits it. If GitHub immutable release settings prevent manifest replacement, do not disable signature or hash checks. Publish a compatible new version/tag or use another updater design that is explicitly compatible with already shipped Qt clients.

The classic frontend-only updater and the Qt full-runtime updater are separate flows. `updater.py` and `runtime_update.py` use different manifests and payload expectations. Verify the selected launcher path and API behavior before packaging. The current `version.json` channel is `preview`, build 1; preview builds are not accepted by the stable Qt update channel.

An older Core Qt without version/build selection cannot reliably select same-version build revisions. Upgrade Core Qt once to a revision-aware build. A Web update does not require removing the blockchain or wallet data directory.
