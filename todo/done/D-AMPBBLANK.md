- [x] **D-AMPBBLANK — a blank behind a `&B` number ends the expression on the VG-8020**

  🎚️ TIER 6 — zerobas accepts more than the reference; a program that runs on the VG-8020 runs here too.

  🤖 **AUTONOMOUS** — measured: evidence/ampb_blank.out.

  `PRINT &B101 +1` prints 5 and then 1 there, `IF &B1 THEN` and `(&B101 )` are Syntax errors. `&H` and `&O` do not do this.
  The digits are read as text there, and the blank behind them is what the expression reader sees next. Here the operator loop
  (basic/expr.asm: cl_after) skips blanks first. A faithful version leaves the loop when the operand was a `&B` number and a blank follows.
      ✅ **CLOSED 2026-12-27**: kept as it is. Measured again, the same. A program that works on the VG-8020 works here. On [the page of known differences](../../docs/known-differences.md).
