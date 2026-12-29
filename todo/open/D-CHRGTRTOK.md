- [ ] **D-CHRGTRTOK — CHRGTR at $0010 treats numeric tokens as plain characters; the VG-8020's decodes them**
      🎚️ TIER 6 — reason: `$4666` does it since 2026-12-29; left are a cartridge's statement that reads a number with `$0010`, and RESUME NEXT behind leftover text.
      🤖 **AUTONOMOUS** — docs/bios/CHRGTR.md R-C-NUM / R-C-CONST / R-C-10 / R-C-1E / R-C-CHAIN
      ([`XCHRGTR_run4.out`](../../evidence/XCHRGTR_run4.out), [`XCHRGTR2_run1.out`](../../evidence/XCHRGTR2_run1.out)): on a numeric token the VG-8020 writes CONTXT ($F666) := the
      text after the constant, CONSAV ($F668) := the token, CONTYP ($F669) := 2 / 4 / 8, CONLO ($F66A..) := the value,
      and returns A = the token, a logical result's F and HL = $46E6; the next call from there returns the text after
      the constant. $10 resumes at CONTXT; $1E returns A = CONSAV.
      zerobas returns each as a plain character and writes none of the cells. The program text is the same format on
      both machines (docs/concepts/program-text.md), so such code meets these tokens on zerobas too. Priced when
      picked up; not cheap (a decoder for 19 tokens).
      A BASIC program can see it too ([`resume_contxt.out`](../../evidence/resume_contxt.out), 14 rows, 2026-12-24): on the VG-8020
      an error for leftover text that is a numeric constant (`20 X=(1)10`) keeps "at the constant" as its place, which means
      wherever CONTXT points. A handler that reads a constant of its own (`90 N=1:RESUME NEXT`) moves CONTXT, so RESUME NEXT goes
      on inside the handler: `RESUME without error in 20`, or the program just ends (`IF 1 THEN RESUME NEXT`). zerobas goes on
      after line 20's statement. Matching it means a CONTXT write for every constant a program reads.
      ✅ `$4666`, 2026-12-29: as on six originals, with the evaluator behind it ([`chrgtrnum_probe.out`](../../evidence/chrgtrnum_probe.out)). A game's music driver needed it: it
      calls `$4666` to the end of its statement, and stopped at a 0 inside `&HC000`. BASIC's own `RST $10` is the same code as a cartridge's call of `$0010`, so that one can only change
      together with every place in BASIC that reads a number.
