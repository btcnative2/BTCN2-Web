# BTCN2 Web

BTC Native2 — Rebooting the Spirit of Bitcoin 2009.

[Version 0.9.6 Build 004 release notes](docs/RELEASE-0.9.6-B004.md)

BTCN2 Web is an optional local interface for Mining Studio, Live Mining Network, P2P Community, and related node tools. It works with compatible BTCN2 Core releases and is not required to run a node or participate in peer-to-peer consensus.

## Current version

Version and build revision are declared in [`version.json`](version.json). Runtime update packages are signed and checked for manifest identity, SHA-256, Core compatibility, and downgrade policy before replacement. Never replace the publisher key or weaken verification to work around an update failure.

For a compatible Qt package, the embedded runtime is extracted under the selected network data directory. Keep the published ZIP layout and updater URLs stable. Users on older Qt builds that do not understand build revisions may need a one-time Core Qt upgrade before receiving later Web builds.

## Guides

- [Mining Studio and Hybrid Mining](README-V0.9.3-HYBRID-MINING-VI.md)
- [Live Mining Network](README-V0.9.4-LIVE-MINING-NETWORK-VI.md)
- [Realtime mining statistics](README-V0.9.5-REALTIME-MINING-VI.md)
- [Persistent Community](README-V0.9.2-PERSISTENT-COMMUNITY-VI.md)
- [Mandatory mining publication](README-V0.9.6-MANDATORY-PUBLICATION-VI.md)
- [Version and Build Revision](README-V0.9.6-BUILD-REVISION-VI.md)
- [Build 001 source provenance](docs/BUILD-REVISION-PROVENANCE.md)
- [Release packaging](docs/RELEASE-GUIDE.md)
- [Automatic updates](docs/AUTO-UPDATE-GUIDE.md)
- [Historical version guides](docs/archive/README.md)

## Compatibility and limitations

Mining reports are signed self-reported telemetry, not proof of hashrate. Community messages are relayed peer-to-peer according to the installed Core implementation. Features and hardware compatibility vary by Core version, Web build, operating system, and miner firmware. See each guide and test report for the exact scope tested; a preview or passing software test does not certify physical ASIC/Bitaxe compatibility.

## Source and support

- [Core releases](https://github.com/btcnative2/BTCN2-Core/releases/latest)
- [Web source](https://github.com/btcnative2/BTCN2-Web)
- [Report a Web issue](https://github.com/btcnative2/BTCN2-Web/issues)
- [License](LICENSE)
