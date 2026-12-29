- [x] **D-BIOS0F36 — A disk calls `$0F36` in the BIOS**
      🎚️ TIER 1 — happy path: starting a disk or a cartridge is the first thing a user does.
      🤖 **AUTONOMOUS** — ar4, a music player's start-up program: `USR` of `$0F36` with the interrupt hook switched off ([game-internal-addresses.md](../../docs/game-internal-addresses.md)). On MSX2 ours starts again without end. Measure from our own program what the call answers on the originals.
      ✅ **CLOSED 2026-12-29**: the call switches CAPS LOCK, the same on six originals ([keystates_probe.out](../../evidence/keystates_probe.out)). Ours does it too, and the disk now reaches its own text.
