# Web release guide

1. Set version, build, and channel in `version.json`. Use a fresh build number and output directory for every payload.
2. Run the documented Web build and regression checks. Record the exact tested OS and Core compatibility.
3. Build the runtime ZIP and manifest with `tools/package_runtime.py`; the publisher private key must remain outside the repository. The generated manifest binds the unique asset name, byte size, SHA-256, repository, version/build and compatibility data.
4. Verify the envelope using the committed public key and inspect the ZIP layout. Do not replace an already published build asset.
5. Before changing an existing release manifest, check whether GitHub immutable releases are enabled. If the manifest cannot be safely updated, publish a new compatible version rather than weakening updater verification.
6. Do not label a preview or simulated hardware check as stable or hardware-certified. Publish only after the release owner approves the concrete assets and notes.

Current checkout identity: `0.9.6`, build `1`, channel `preview`. This is not a stable release candidate by identity alone.
