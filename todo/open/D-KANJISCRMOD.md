- [ ] **D-KANJISCRMOD — In the kanji text screen SCRMOD and R#9 change with the first character; ours at once**
      🎚️ TIER 6 — only a PEEK or VDP() shows it; the screen looks the same.
      🤖 **AUTONOMOUS** — measured on the FS-A1WSX and FS-A1FX; the programs were `r9`, `scrmod` and `text scroll register` of a comparison that isn't kept.
      - After `SCREEN 1:CALL KANJI0`, `PEEK(&HFCAF)` is 0, with 1 in `OLDSCR`. After a later `SCREEN 1` it is 1 until the first character (`PRINT"";` is none), then 0. On ours it stays 1.
      - So `SCREEN 0` in `KANJI2` leaves R#9's copy 0 and LINLEN 40 until the first character; ours sets 140 and the kanji width at once.
      - `CHR$(12)`, `CALL CLS` and `WIDTH` leave R#23 where scrolling had put it; ours sets it to 0. Only `SCREEN` sets it to 0 there.
      - To look at first: whether a statement for a graphics screen acts on SCRMOD in between, such as `PUT SPRITE` after `SCREEN 1` in the kanji mode.
