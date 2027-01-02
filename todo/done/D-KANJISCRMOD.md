- [x] **D-KANJISCRMOD — In the kanji text screen R#9 and LINLEN change with the first character; ours at once**
      🎚️ TIER 6 — only a PEEK or VDP() shows it; the screen looks the same.
      🤖 **AUTONOMOUS** — measured on the FS-A1WSX and FS-A1FX; the programs were `r9`, `scrmod` and `text scroll register` of a comparison that isn't kept.
      - After a later `SCREEN 1`, or `SCREEN 0` in `KANJI2`, the originals leave R#9's copy 0 and LINLEN as the normal screen has them (29, 40) until the first character; `PRINT"";` is none. Ours sets both at once.
      - `CHR$(12)`, `CALL CLS` and `WIDTH` leave R#23 where scrolling had put it; ours sets it to 0. Only `SCREEN` sets it to 0 there.
      - No statement of the 54 tried acts differently because of this. SCRMOD itself is as on the originals ([kanjisprite](../../probes/basic/answers/kanjisprite.msx2p.out)).
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
