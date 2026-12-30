- [x] **D-KEYCLICK — A key makes no click sound**
      🎚️ TIER 3 — reason: heard at every key on an original, and a program can switch it (`SCREEN ,,0`, `CLIKSW`).
      🤖 **AUTONOMOUS** — the originals click for a key while `CLIKSW` (`$F3DB`) is not 0, and set `CLIKFL` (`$FBD9`) to `$0F` for the rest of that interrupt; STOP clicks too. C-BIOS has no code for it and neither have we; only the switch is kept. To measure first: which keys, auto-repeat, the writes to port `$AA`/`$AB` and their timing, and `CLIKFL`. It is C-BIOS's keyboard code (`cbios/src/main.asm`).
      ✅ **CLOSED 2026-12-30**: built, as on the original of each generation ([keyclick_probe.out](../../evidence/keyclick_probe.out)); the rules are on [the page of the sound calls](../../docs/concepts/sound-calls.md).
