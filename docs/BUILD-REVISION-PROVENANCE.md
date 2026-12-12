# V0.9.6 Build 001 preview: Web source and runtime provenance

This is a source and binary mapping for the local Windows Build 001 preview. It is not a stable Web release.

## Source lineage

- Public stable Web `v0.9.3` and `main` start at `eabc3cb`.
- The public `v0.9.6-preview.1` tag points to `b8f0551`. Its packaged runtime declares `0.9.6`, channel `preview`, and no build number; its publisher key file is `null`. It is **not** Build 001.
- Build 001 was frozen from the V0.9.6 revision worktree before commit `9f10567` was recorded. The build output and local Windows package contain the same executable. The packaged runtime declares `version=0.9.6`, `build=1`, `channel=preview` and includes the provisioned publisher public key that is now tracked in `publisher-key.json`.
- The Build 001 executable contains the launcher change that reopens a newer backend. Its frozen launcher and all 15 other bundled project Python modules match the compiled source at `9f10567` after normalizing source filenames in code objects. The unpacked input archive has a different launcher. The executable itself was used for this comparison.

Build 001's standalone `BTCN2-Web.exe` has SHA-256 `46de6e31ec1c3cf12a1aec8ed45dd1e2e27cadf352dfd7487dde78fc8afad2b8`. This is the hash in the local Windows package and the frozen build output. A clean-checkout, byte-for-byte reproduction of the binary has not been established; do not attribute it to the earlier public preview tag.

## Update compatibility

`runtime_update.py` uses the public Web `releases/latest` endpoint. It accepts only a newer stable release with a signed `runtime-manifest.json`, a unique build-numbered ZIP, a matching publisher public key, SHA-256, Core publication capability, and a valid version/build identity. `updater.py` is a separate frontend-only path for older runtimes. Neither path should bypass signature or downgrade checks.

The local Build 002 test archive and manifest were verified with the committed public key, and the archive's SHA-256 matched the signed manifest. This is an offline test artifact; the public latest stable Web release remains `v0.9.3`, so automatic Build 001 to Build 002 update is not yet a public release path. A stable V0.9.6 publication needs a fresh build, release review and end-to-end test against the actual published assets.

Keep the publisher **private** key outside this repository. The committed `publisher-key.json` is public verification material only. Documentation-only cleanup does not change any previously built binary.
