- [ ] **D-RANDFIND — What random BASIC programs found, the rest**
      🎚️ TIER 3 — edge cases; the eight findings that mattered are fixed (filed 2026-12-29).
      🤖 **AUTONOMOUS** — random programs on the VG-8020, CF-3300, NMS 8250 (and the HB-F700P for SCREEN 5 and 8) at commit 64bad090e gave nine differences.
      Fixed, each with a lasting check: `NEXT` after an Overflow ([next_overflow](../../probes/basic/answers/next_overflow.out)), `FOR` with a single variable ([for_rounds](../../probes/basic/answers/for_rounds.out)), `HEX$`, `OCT$`, `BIN$` of a double ([radix_double](../../probes/basic/answers/radix_double.out)), the printer's column ([printer_column](../../probes/basic/answers/printer_column.out)), `INPUT#` and `LINE INPUT#` around line feeds ([inplf_probe](../../evidence/inplf_probe.out)), an open file with `KILL`, `NAME`, `COPY` ([openfile_probe](../../evidence/openfile_probe.out)); `MID$(A$,p,0)=` past the end was fixed before.
      Left:
      1. The column `,` and `TAB(` count from in `PRINT#` to a file: the originals do not agree with each other (B of `PRINT#1,"A","B"` at 13, 13 and 5; ours 16). After control codes on the printer the NMS 8250's zones differ from the VG-8020's too.
      2. `VPEEK(100.9999999#)` reads another address on the NMS 8250 than on the VG-8020; ours does as the VG-8020 on every generation. Measure `VPEEK`, `VPOKE` and `BASE` with such numbers on the MSX2 and up.
      3. MSX-DOS 2's Disk BASIC, a name that starts with a point: `KILL".X"` and `COPY".X"TO"C"` are 56 on the FS-A1GT, 53 on ours; `NAME"A"AS".X"` with A open is 56, ours 64; `COPY"A"TO"B:.X"` is 56 at once, ours asks for the disk for B: first (`setname` in disk2/basic.asm).
      4. `COPY"A"TO(B$` on the MSX2 and turbo R: 13 on the originals, 5 on ours.
