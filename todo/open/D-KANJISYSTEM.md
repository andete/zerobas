- [ ] **D-KANJISYSTEM — `CALL SYSTEM` in the kanji mode breaks MSX-DOS**
      🎚️ TIER 2 — a normal way into MSX-DOS ends in a machine that no longer works right.
      🤖 **AUTONOMOUS** —
      MSX-DOS, `BASIC`, `CLEAR 200,&HD000`, `CALL KANJI0`, `CALL SYSTEM`, `COPY CON K.TXT`: the FS-A1WX and FS-A1WSX write the file and stay in the kanji mode; our MSX2+ and turbo R with a drive write none. Without `CALL KANJI0` all four write it.
      `CALL MUSIC` and then `CALL SYSTEM` goes wrong on ours in the same way, and a program that takes memory as MemMan does (it lowers the word at `$F349`) loses a part of it.
      **How the originals do it.** Whatever takes memory below HIMEM also makes the word at `$F349` the new HIMEM. MSX-DOS then ends lower: the word at `$0006` is `$D106` with the kanji mode on the FS-A1WX and FS-A1WSX, `$D306` on the FS-A1FX, `$D206` with the music, `$CE06` with both, `$D606` with neither. `CLEAR` alone does not change it. After `CALL ANK` it stays low.
      With that word lowered by hand, the FS-A1WSX, CF-3300 and NMS 8250 leave every byte from there to `$DE66` alone in MSX-DOS. Ours ends MSX-DOS at the same address, but writes 240 bytes from `$DD76` to `$DE66`: the block with its interrupt routine and slot calls, always at `$DDAE`, and that block's stack.
      **To do**
      1. Disk ROM: the block goes `$A0` above what `$4030` answers, so it is at `$DDAE` as long as nobody lowers the word. Its 26 addresses of itself have to follow: give them high bytes that occur nowhere else in the block, and add the difference to each word that has one, in the block and in page 0's jumps. The test for its own stack may not look at the page alone any more. The two calls at INIT into the ROM's copy go to the RAM copy. About 60 bytes; the ROM is full, so room first.
      2. `CALL KANJI` and `CALL MUSIC`: HIMEM also into `$F349`, when there is a disk ROM.
      3. A lasting check from these measurements, and `make dos2-check-second`, realdisk and foreigndisk: the block works beside other disk ROMs too.
