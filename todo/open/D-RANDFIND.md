- [ ] **D-RANDFIND — What random BASIC programs found, the rest**
      🎚️ TIER 3 — edge cases; the eight findings that mattered are fixed (filed 2026-12-29).
      🤖 **AUTONOMOUS** — random programs on the VG-8020, CF-3300, NMS 8250 (and the HB-F700P for SCREEN 5 and 8) at commit 64bad090e gave nine differences.
      Fixed, each with a lasting check: `NEXT` after an Overflow ([next_overflow](../../probes/basic/answers/next_overflow.out)), `FOR` with a single variable ([for_rounds](../../probes/basic/answers/for_rounds.out)), `HEX$`, `OCT$`, `BIN$` of a double ([radix_double](../../probes/basic/answers/radix_double.out)), the printer's column ([printer_column](../../probes/basic/answers/printer_column.out)), `INPUT#` and `LINE INPUT#` around line feeds ([inplf_probe](../../evidence/inplf_probe.out)), an open file with `KILL`, `NAME`, `COPY` ([openfile_probe](../../evidence/openfile_probe.out)); `MID$(A$,p,0)=` past the end was fixed before.
      Left:
      1. The column `,` and `TAB(` count from in `PRINT#` to a file: the originals do not agree with each other (B of `PRINT#1,"A","B"` at 13, 13 and 5; ours 16). After control codes on the printer the NMS 8250's zones differ from the VG-8020's too.
      2. `VPEEK(100.9999999#)` reads another address on the NMS 8250 than on the VG-8020; ours does as the VG-8020 on every generation. Measure `VPEEK`, `VPOKE` and `BASE` with such numbers on the MSX2 and up.
      3. MSX-DOS 2's Disk BASIC, a name that starts with a point: `KILL".X"` and `COPY".X"TO"C"` are 56 on the FS-A1GT, 53 on ours; `NAME"A"AS".X"` with A open is 56, ours 64; `COPY"A"TO"B:.X"` is 56 at once, ours asks for the disk for B: first (`setname` in disk2/basic.asm).
      4. `COPY"A"TO(B$` on the MSX2 and turbo R: 13 on the originals, 5 on ours.
      📏 The second round (2026-12-29, 108,236 tests on six originals and our four generations): nothing of the first came back; twelve new causes.
      Fixed: `LSET` and `RSET` on a constant wrote into the program; `MID$()=` copies the constant before it looks at the rest; a `FIELD` that is
      too long leaves its variable alone ([lsetown_probe.out](../../evidence/lsetown_probe.out)).
      Left, by weight (originals -> ours):
      5. `PRINT`, `LPRINT`, `PRINT#` that end in `TAB(` or `SPC(`: no new line -> a new line. Also with `SPC(0)` and before `'` and `ELSE`.
      6. A function with a string parameter needs more string space: `DEF FNA$(X$)=X$+X$:A$=FNA$("ABCDE")` runs with `CLEAR 10` -> needs 15.
      7. `CLEAR`, `MAXFILES=`, `RUN` and `LOAD ,R` with an unfinished line on the printer end that line -> it goes on.
      8. A number that is wider than the line starts a new line even at the start of one: `WIDTH 7:PRINT 1234567;` leaves the cursor at 2, 2 -> 1, 2.
      9. `READ X$` of `"a"b`: error 2 on all, and X$ is `a` afterwards -> unchanged.
      10. `10 LPRINT A"x"65535` lists as typed -> as `65535!`.
      11. The first call of a function that is not defined takes 11 bytes of `FRE(0)` (6 for a string one) -> none.
      12. `SWAP` of two new variables with little memory: error 7 where ours gives 5.
      13. `CIRCLE` with a negative radius and a negative angle, or far off the screen, draws other lines.
      Three more look like faults of the originals and stay out: an error stops the video chip's `LINE` or `COPY`; `BLOAD` of a missing file makes
      the next written file empty; the two MSX1 originals spoil strings at the first clean-up after `CLEAR 200,&HD000`.
