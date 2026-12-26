- [ ] **D-KANJISTMT — The kanji text mode (`CALL KANJI`) of MSX2+ and turbo R is missing**
      🎚️ TIER 3 — Japanese programs only (filed 2026-12-26).
      ⛔ **BLOCKED** — until after the first release of BASIC; Joost, 2026-12-26: `PUT KANJI` in the first release of BASIC (done), the text mode later.
      Measured ([`kanjistmt_probe.out`](../../evidence/kanjistmt_probe.out), 121 lines on the FS-A1WX, FS-A1WSX, FS-A1GT and the Japanese MSX2 HB-F1XD):
        `CALL KANJI`, `ANK`, `CLS`, `AKCNV`, `KACNV`, `JIS`, `SJIS`, `KEXT`, `KINSTR`, `KLEN`, `KMID`, `KNJ`, `KTYPE` and `PALETTE` are there from MSX2+ on, where
        the three machines agree on every line; the HB-F1XD says `Syntax error`. The string ones work without the kanji mode too. `CALL KANJI` clears the variables.
      Ours: `Syntax error` for all of them.
      The text mode is a program of its own: a graphics screen that takes over printing, the cursor and the line editor, and typing kanji with a dictionary.
