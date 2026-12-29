- [x] **D-CAPSLOCK — The CAPS key does nothing**
      🎚️ TIER 1 — happy path: typing.
      🤖 **AUTONOMOUS** — On the originals it switches `CAPST` and the lamp, and the letters `a`-`z` come as capitals; with SHIFT they stay capitals, CTRL and the other keys don't change. The same routine is what a disk calls at `$0F36` ([D-BIOS0F36](D-BIOS0F36.md)).
      ✅ **CLOSED 2026-12-29**: built, with the Japanese keyboards' own rule (SHIFT gives small letters while CAPS is on). `make keytrap-acceptance` compares three machines with [the recording of six originals](../../evidence/keystates_probe.out).
