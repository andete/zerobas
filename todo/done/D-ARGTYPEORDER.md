- [x] **D-ARGTYPEORDER — `ABS("A"` without `)` is Syntax error on the VG-8020, Type mismatch here**
      🎚️ TIER 6 — a malformed call that is also wrongly typed; only the error code differs.
      🤖 **AUTONOMOUS** — measured by [`kmath.py`](../../probes/basic/spec/kmath.py) (group FY) ->
      [`KMA_run1.out`](../../evidence/KMA_run1.out). Rule R-*-ORDER on [ABS.md](../../docs/keywords/ABS.md),
      [SGN.md](../../docs/keywords/SGN.md), [INT.md](../../docs/keywords/INT.md), [FIX.md](../../docs/keywords/FIX.md),
      [SQR.md](../../docs/keywords/SQR.md): on the reference the argument is evaluated first (`F(1/0` and
      `F(1/0,2)` raise its own error 11, on both machines), then the `)` is required, then the type is checked:
      `F("A"` and `F("A",2)` are error 2 there. zerobas raises 13 for both, for all five functions (10 cases: KMA FY
      1, 3, 8, 10, 15, 17, 22, 24, 29, 31). `F("A")` (closed) is 13 on both (KMA FX 0 ...).
      RND too (D-KWSPEC's RND unit, 2026-11-24): `RND("A"` and `RND("A",2)` are 2 there, 13 here; `RND(1/0` is 11
      on both (R-RND-CHECKS on [RND.md](../../docs/keywords/RND.md), KRN FX 12-14,
      [`krnd.py`](../../probes/basic/spec/krnd.py)).
      Not measured for the other functions that share the argument reader (EXP ... ATN, CINT ...). Related, not the
      same: D-TMORDER (where an operator's type mismatch is raised), D-CLOSESPACE.
      ➡️ When picked up: `ev_mc_arg` in basic/expr.asm (the shared math-function argument reader) -- the type test
      seems to come before the `)` test (not yet read). The acceptance is R-ABS-ORDER ... R-SQR-ORDER and the control
      "the argument's type checked before the `)` (13) -- zerobas's rule" in
      [`kmath_controls.py`](../../probes/basic/spec/kmath_controls.py).
      ✅ **FIXED 2026-12-23** by the one evaluator (D-LOADERBASIC step 4): every function reads its argument, requires the `)`, then looks at the
      type. The ORDER rules hold on ABS, SGN, INT, FIX, SQR, CINT, CSNG, CDBL and RND.
      Checked live: `spec_live.py --keywords`.
