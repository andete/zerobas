- [x] **D-MERGERESUME — `RESUME NEXT` after a bad line in a merged file goes on with the program**

  🎚️ TIER 6 — a `MERGE` in a program, of a file with a line without a number, under `ON ERROR`.

  🤖 **AUTONOMOUS** — the reference's answer is measured.

  On the CF-3300 the handler runs with `ERR` 57 and `ERL` 65535, and `RESUME NEXT` then ends the program: the error counts as
  one of direct mode. zerobas gives the same `ERR` and `ERL`, but goes on after the `MERGE`. `raise_error_hl` (basic/interp.asm)
  saves the line it was in, whatever `DIRECTF` says; `SAVE`'s error 5 in 65535 (sub/loadsave.asm) may have the same fault.

  Rows: the two that differ in evidence/before_error_disk.out.

  ✅ DONE 2026-12-24. The CF-3300 goes on inside the file's own bad line: `HI:PRINT8` prints 8. The line is now crunched
  as a typed one (`dl_crunch`, basic/program.asm), so `RESUME NEXT` does the same here. `SAVE"GRP:"` was right already.
