- [x] **D-TMORDER — A type mismatch is raised at a different point of the expression than on the VG-8020**
      (Found 2026-10-24 by D-DEFERRSTUDY.)
      🎚️ TIER 6 — which side effects happen before a type mismatch
      🤖 **AUTONOMOUS** — the reference settles it; ten cases are already measured.
      📏 [`tmorder_run.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/tmorder_run.out) ([`spec-basic-deferr-study.md`](../../docs/archive/spec-basic-deferr-study.md) §2b),
      a USR call counter after the mismatch: the VG-8020 runs it in `1+"X"+USR(0)`,
      `1-"X"+USR(0)`, `1+"X"+USR(0)+1` (count 1) where zerobas raises first (0), and
      raises at once in `"X"+1+USR(0)` (0) where zerobas runs on (1). The other six
      variations agree (0). The error itself is the same everywhere; only what runs
      before it differs, so it is latent until an operand has a side effect.
      📏 **2026-12-26** ([`oldedges_probe.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/oldedges_probe.out)): `"X"+1+USR(0)` agrees now (0 on both); the first three still differ.
      📏 **2026-12-27, the rule** ([`joinorder_probe.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/joinorder_probe.out), 40 expressions): a string with a `+` behind it is joined
      with the next operand at once, whatever operator waits on its left. So the error can be another one as well: `X=1+"X"+` is Missing operand,
      `1+"X"+(1/0)` Division by zero, and `1+"X"+NOT 0` is no error.
      ✅ **CLOSED 2026-12-27**: the evaluator joins there too (basic/expr.asm, cl_join): 40 of 40 as the VG-8020, the NMS 8250 and the FS-A1GT; 45 rows in evalmix-acceptance.
