- [ ] **D-KANJISYSTEM — `CALL SYSTEM` in the kanji mode breaks MSX-DOS**
      🎚️ TIER 2 — a normal way into MSX-DOS ends in a machine that no longer works right.
      🤖 **AUTONOMOUS** —
      MSX-DOS, `BASIC`, `CLEAR 200,&HD000`, `CALL KANJI0`, `CALL SYSTEM`, `COPY CON K.TXT`: the FS-A1WX and FS-A1WSX write the file and stay in the kanji mode; our MSX2+ and turbo R with a drive write none. Without `CALL KANJI0` all four write it.
      Cause on ours: `CALL SYSTEM` puts the disk ROM's part for MSX-DOS at its fixed place from `$DDAE` on, and the kanji mode's work area is there when BASIC has all its memory (from `$DC80`): the code its hooks jump to is overwritten.
      Back in BASIC, HIMEM is $CB7D on the FS-A1WX and $CB7B on the FS-A1WSX; without the kanji mode it is $DE67, as at the start.
      To measure: what a program finds as the top of its memory ($0006) in MSX-DOS then, on more machines, and with other things below HIMEM (`CALL MUSIC`).
