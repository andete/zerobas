- [ ] **D-KANJISTMT — The kanji text mode (`CALL KANJI`) of MSX2+ and turbo R is missing**
      🎚️ TIER 3 — Japanese programs only (filed 2026-12-26).
      🤖 **AUTONOMOUS** — in the first release of BASIC, after step 4a of [the plan](../../docs/basic-release-plan.md) (Joost, 2026-12-26: "yes"). A RAM cell of its own: ask first, with what the references keep there.
      Done: `PUT KANJI`, and the ten statements for strings ([the page](../../docs/concepts/kanji.md), `cbios/src/kanji_driver.asm`, `make trcall-acceptance`).
      Measured ([`kanjistmt_probe.out`](../../evidence/kanjistmt_probe.out), 121 lines on the FS-A1WX, FS-A1WSX, FS-A1GT and the Japanese MSX2 HB-F1XD):
        `CALL KANJI`, `KANJI0` to `KANJI3`, `ANK`, `CLS` and `PALETTE` are there from MSX2+ on, where the three machines agree on every line; the HB-F1XD says
        `Syntax error`. `CALL KANJI` clears the variables.
      Ours: `Syntax error` for those. Their place is the ROM that has the string statements, 32 KB at $4000-$BFFF in the sub-ROM's slot of every MSX2+ and turbo R.
      The text mode, measured on the FS-A1WSX, FS-A1WX and FS-A1GT ([`kanjimode_probe.out`](../../evidence/kanjimode_probe.out), 55 cases, the same on all three but for memory addresses):
        `CALL KANJI0`: `SCREEN 5` as a picture, 32 characters of 8x16 on 13 lines, the function keys on the bottom one. `KANJI1`: 40 characters, the letters squeezed to 6 dots.
        `KANJI2` and `KANJI3`: the same with interlace, 24 lines. A `WIDTH` above 32 or 40 goes to `SCREEN 7`, at most 64 (`KANJI0`, `KANJI2`) or 80 (`KANJI1`, `KANJI3`).
        `SCRMOD` stays 0 or 1; `SCREEN 0` and `SCREEN 1` stay in the kanji mode; `CALL ANK` goes back. It lowers `HIMEM` by 873 bytes (871 on the FS-A1WX).
      Needed: letters of 8x16 of our own, printing and scrolling, the cursor, the line editor. The hooks for it are in the BIOS: H.CHPU, H.DSPC, H.ERAC, H.DSPF, H.ERAF, H.TOTE, H.CHGE, H.PINL, H.QINL, H.INLI.
      Of 984 disks, tapes and cartridges read, 4 contain `CALL KANJI` and none the string statements.
      The text mode is a program of its own: a graphics screen that takes over printing, the cursor and the line editor. Typing kanji by their sound with a
        dictionary, as the real machines can, is not planned (Joost, 2026-12-26).
