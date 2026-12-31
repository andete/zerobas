- [ ] **D-KANJINAMES — In the kanji mode a kanji in a file name loses its second half to the capitals**
      🎚️ TIER 4 — a file name in kanji becomes another name, on the screen and on other machines.
      🤖 **AUTONOMOUS** — measured on the FS-A1WSX and the FS-A1GT, which agree; without `CALL KANJI` or after `CALL ANK` ours is as they are.
      - After `CALL KANJI` a byte of $80–$9F or $E0–$FC in a name keeps the byte behind it as it is: $82 $61 stays $82 $61, where ours stores $82 $41. The next one is a capital again: $9A `zz` is $9A `zZ`.
      - A pair that does not fit in the 8 or in the 3 characters is error 56 (Bad file name); ours cuts it in two. A second half that no name can have (blank, `*`, `?`, `:`) is as without the kanji mode.
      - The disk ROM is full: first look for room, and at which cheap cell or hook can tell it that the kanji mode is on. Also to measure: `FILES`, `NAME`, `KILL`, `COPY` with such names, and the console in MSX-DOS.
