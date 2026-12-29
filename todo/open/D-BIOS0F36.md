- [ ] **D-BIOS0F36 — A disk calls `$0F36` in the BIOS**
      🎚️ TIER 1 — happy path: starting a disk or a cartridge is the first thing a user does.
      🤖 **AUTONOMOUS** — ar4, a music player's start-up program: `USR` of `$0F36` with the interrupt hook switched off ([game-internal-addresses.md](../../docs/game-internal-addresses.md)). On MSX2 ours starts again without end. Measure from our own program what the call answers on the originals.
