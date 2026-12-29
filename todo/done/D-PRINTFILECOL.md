- [x] **D-PRINTFILECOL — The column `,` and `TAB(` count from in `PRINT#` to a file**
      🎚️ TIER 3 — edge case.
      🤖 **AUTONOMOUS** — The originals don't agree with each other: B of `PRINT#1,"A","B"` comes at 13, 13 and 5; ours at 16. After control codes on the printer the NMS 8250's zones differ from the VG-8020's too.
      ✅ **CLOSED 2026-12-29**: `,` and `TAB(` in `PRINT#` to a file count from a leftover byte that differs per disk ROM (0, 2, 6 and 12 in the first zone); ours does as the VG-8020 with a Sony drive on every generation. The printer's zones after control codes are the same on six originals and ours.
