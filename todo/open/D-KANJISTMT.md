- [ ] **D-KANJISTMT — `PUT KANJI` and the kanji text mode (`CALL KANJI`) are missing**
      🎚️ TIER 2 — a commercial cartridge stops on `PUT KANJI` (filed 2026-12-26).
      🤖 **AUTONOMOUS** — `PUT KANJI`; whether the text mode is built, and when, is Joost's choice.
      Measured ([`kanjistmt_probe.out`](../../evidence/kanjistmt_probe.out), 121 lines on the FS-A1WX, FS-A1WSX, FS-A1GT and the Japanese MSX2 HB-F1XD):
        `PUT KANJI` works on all four in SCREEN 5 to 8, and from MSX2+ on also in 10 to 12; elsewhere `Illegal function call`.
        `CALL KANJI`, `ANK`, `CLS`, `AKCNV`, `KACNV`, `JIS`, `SJIS`, `KEXT`, `KINSTR`, `KLEN`, `KMID`, `KNJ`, `KTYPE` and `PALETTE` are there from MSX2+ on, where
        the three machines agree on every line; the HB-F1XD says `Syntax error`. The string ones work without the kanji mode too. `CALL KANJI` clears the variables.
      Ours: `PUT KANJI` is `File not OPEN`, the rest `Syntax error`.
      `PUT KANJI` is small: the sub-ROM's `KNJPRT` draws the character already. The text mode is a program of its own: a graphics screen that takes over printing,
        the cursor and the line editor, and typing kanji with a dictionary.
