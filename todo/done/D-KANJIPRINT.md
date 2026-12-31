- [x] **D-KANJIPRINT — In the kanji mode the originals send LPRINT in the code of a kanji printer; ours sends it plain**
      🎚️ TIER 3 — `LPRINT` and `LLIST` with kanji come out wrong on a kanji printer.
      🤖 **AUTONOMOUS** —
      The FS-A1WX, FS-A1WSX, FS-A1GT and FS-A1FX, after `CALL KANJI`: `LPRINT"ABC"` sends `1B 4B`, then `00 41 00 42 00 43`, then `1B 48 0D 0A`. A kanji goes as its two bytes in JIS (亜 as `30 21`),
        a control character without the change of code (`1B 1B 4B 00 58 1B 48` for ESC and X), and `CHR$(1)` as `01`. Ours sends `ABC` and the bytes in Shift-JIS.
      To measure: every control character, half a kanji, `CALL ANK`, LPTOUT and OUTDLP from machine code, `$F418`, where LPOS and TAB count, MSX-DOS's printer.
      ✅ **CLOSED 2026-12-31**: the kanji mode's hook H.LPTO sends the kanji printer's code (cbios/src/kanji_screen.asm, `kt_lpto`). 117 questions, MSX-DOS's printer among them, answered as by the four originals: evidence/kanjiprint_probe.out, `make kanjiprint-acceptance`. Found on the way and fixed: with the key line off, CLS could erase the first letter written after it from the text in video memory; it now waits for the VDP.
