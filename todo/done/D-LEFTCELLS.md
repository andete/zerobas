- [x] **D-LEFTCELLS — Work-area cells that hold something else than on the originals after a few statements**
      (Filed 2026-12-28 when D-OWNCELLS closed.)
      🎚️ TIER 4 — RAM content only: a program with twelve kinds of long string statements gives the same on ours, the CF-3300, the NMS 8250
      and the FS-A1GT. A `PEEK` of these cells sees the difference.
      🤖 **AUTONOMOUS** — cheapest first, no cell of our own, nothing that costs room the BASIC ROM does not have.
      📏 **MEASURED 2026-12-28** (probes/basic/statesweep.py with the group "working memory while an expression or a name is read" compared too; 255
      statements on the MSX1): most cells of that group differ often (`TEMP3` 193 statements, `CONTXT` 166, `CONSAV` 130, `CONLO` 124: the
      crunched constant and the cursor, which ours has in registers). These differ in a few:
      - `DORES` 5: the last operator's number; `$F7F5`, a byte of a product.
      ✅ DONE 2026-12-28: `VALTYP`, 0 differences in 266 statements on the MSX1 and 313 on each later generation: 3 after a number or the prompt was
      printed, 2 after a conversion to an integer, the loop variable's type after `FOR`. The integer conversion says so itself now, which saved its second entry.
      ✅ DONE 2026-12-28: `DIMFLG` (`$EF` for `DIM`, 0 at every other name), `FLKINP` (`$EF` for `READ`) and `SWPTMP` (the first value of a `SWAP`).
      ✅ DONE 2026-12-28: `PRMDRV`, `PRMLN2`, `PRMFLG` (1 when the last name was a function's own variable), `TEMP8` (the whole exponent of `^`) and `TEMP9`
      (the function block the string clean-up is at). On the way a fault came out: a text of the program as a function's argument was copied into string
      space, so with little of it `FNE("ABCDEFGHIJKLMN")` was `Out of string space`. It is only pointed at now, as on the originals.
      ✅ DONE 2026-12-28: `ENDFOR` (the place behind a `FOR`) and `TEMPPT` (a string's temporary goes at the assignment, and the format's at the end of a
      `PRINT USING`); both are compared now, on four generations.
      ⏸️ `SAVTXT` stays as it is: when an error handler begins, the originals still name the statement that failed and ours the handler's line. An
      error or a `STOP` in the handler's first statement and `CONT` after it give the same on three originals and ours.
      ✅ DONE 2026-12-28: `DORES`: the last operator's number (0 to 5 for `+ - * / ^` and a comparison; 47 expressions the same on six machines), 0 when a
      line is typed and 1 after a `DATA` that runs to its end. It costs 15 bytes in a gap of the ROM and, counted, about 60 clock ticks per operator
      (some 2% of a loop of nothing but integer additions).
      `$F7F5` is the second byte of `DECCNT`, working memory inside the maths routines, which is not read on the originals; it stays as it is.
      ✅ **CLOSED 2026-12-28**: every cell that is compared holds what the originals leave there, on four generations (probes/basic/statesweep.py);
      what is not compared, and why, is the `SKIP` list in probes/basic/statesweep_cases.py.
