- [x] **D-RESUMEJUNK — RESUME NEXT after leftover text and a handler that assigns: `RESUME without error` there**
      🎚️ TIER 6 — every edge: it takes a program with a typo in it, an error handler, and an assignment in the handler.
      🤖 **AUTONOMOUS** — measured 2026-12-24 ([`resume_leftover.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/resume_leftover.out)), cause not known.
      On the VG-8020 `20 X=(1)10` (a statement refused for the text left after it) with `90 N=N+1:RESUME NEXT` ends in
      `RESUME without error in 20`; zerobas goes on with the next statement. Without the `N=N+1` both go on, and after
      `X=1/0` both go on with it. Measure next: which statements in the handler do it (LET only?), and which errors.
      ✅ EXPLAINED 2026-12-24 ([`resume_contxt.out`](../../evidence/resume_contxt.out)): it takes a leftover that is a numeric constant
      and a handler that reads a numeric constant; it is CHRGTR's CONTXT cell, so what is left is part of
      [D-CHRGTRTOK](../open/D-CHRGTRTOK.md).
