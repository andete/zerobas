- [x] **D-CHRGTRSKIP — CHRGTR skips only the space; the VG-8020's skips TAB and LF too, and F is $44 at 00**
      🎚️ TIER 6 — every edge (a TAB or an LF inside stored program text, or a program testing F after CHRGTR at 00;
      filed 2026-11-18).
      🤖 **AUTONOMOUS** — docs/bios/CHRGTR.md R-C-SKIP / R-C-END ([`XCHRGTR_run4.out`](../../evidence/XCHRGTR_run4.out)): the
      VG-8020's CHRGTR steps over $20, $09 and $0A alike (HL + 2, A $31 in the probe); zerobas's (basic/island-0160.asm
      `chrgtr`) over $20 only, returning $09 / $0A as plain characters. At 00 the VG-8020 returns F $44 (a logical
      result's: Z, P/V), zerobas $42 (Z, N); Z agrees. zerobas's interpreter calls `rst $10` itself, so the skip would
      also change how its BASIC reads a TAB in program text -- toward the reference, whose interpreter uses the same
      entry; measure a stored TAB on both machines before picking it up. Priced when picked up (island 2).
      ✅ **FIXED 2026-12-23**, and it was more than an edge: a listing with one TAB in it was a Syntax error here and runs on the
      CF-3300. Every skip of blanks (CHRGTR, skip_spaces, ev_sp, the line number, DATA, DEFINT, CIRCLE ...) takes TAB and LF
      too; a line number with only blanks after it deletes the line. Found on the way: USING after other PRINT items, and
      PRINT#n's comma ([`tabs.out`](../../evidence/tabs.out), 44 rows, tabs-acceptance).
