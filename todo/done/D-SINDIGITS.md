- [x] **D-SINDIGITS — SIN is up to 6.1 units of the 14th digit off the reduced angle's sine; VG-8020 1.9**
      🎚️ TIER 5 — the last printed digit of SIN / TAN differs, and zerobas's is the further from the true value
      too; Joost's 2026-07-13 ruling accepted last-digit differences on the ground that zerobas is the more accurate.
      🤖 **AUTONOMOUS** — measured by [`ktrans.py`](../../probes/basic/spec/ktrans.py) ->
      [`KTR_run1.out`](../../evidence/KTR_run1.out), rules R-SIN-NEAR (bound 2; 2.5 before goldfish pass 1) and
      R-TAN-NEAR (bound 6) on
      [SIN.md](../../docs/keywords/SIN.md) / [TAN.md](../../docs/keywords/TAN.md).
      SIN(.01!) 2.6 units, SIN(3.33333!) 3.9, SIN(2.718281828459#) 5.6 (.41078129050281 here, .41078129050287 there,
      the true sine .41078129050295), SIN(3.3333333333333#) 6.1; TAN(2.718281828459#) 6.1, TAN(3.3333333333333#) 6.4
      (8 cases at bound 2.5). Goldfish pass 1 (2026-11-24) set the bound to the reference's measured worst rounded
      up, 2 (SIN 1.86, COS 1.95 over 544 results): 17 SIN cases now fall outside it (2.1 to 6.1 units: also SIN of
      +-1E-6, +-.001, +-.1, 1D-5, 2.75 ...) and 3 TAN; zerobas's COS stays within 1.24 (`ktrans_controls.py --zb`).
      ➡️ When picked up: the sine polynomial of `sn_kernel` (sub/fp_sin.asm) for reduced angles near a quarter turn
      or in its second half (not yet read); R-SIN-NEAR is the acceptance.
      📏 **2026-12-15, after D-TRIGHALF's fix (q := 4f no longer rounded):** the large cases were the same lost digit
        -- SIN(2.718281828459#), SIN(3.3333333333333#), SIN(3.33333!) and the 3 TAN cases now hold. Left: 13 R-SIN-NEAR
        cases, all small angles (+-1E-6, +-.001, .01, +-.1 single and double, +-1D-5), 2.07 to 2.58 units (SIN(.01):
        digit bytes ..41 67 here, ..41 70 on the VG-8020); R-TAN-NEAR holds. So the polynomial near r = 0 is what is
        left, f < 1/8 (n = 0) where nothing was rounded before either.
      ✅ **FIXED AND CLOSED 2026-12-15:** the 13 small-angle cases lost their digits where r := 2 pi d, rounded to 14
        digits, sits a decade above sin(r) (SIN(.01): up to 5 units of the result). sn_kernel's sine branch now works in
        turns: d := f - n/4 (exact), result d*S(d^2), S(w) = sin(2 pi sqrt w)/sqrt w a new own fit (SIN_COEF, deg 6,
        tools/gen_math_coeffs.py); the cosine branch keeps C(r^2) (in turns its larger coefficients cost 2.3 units);
        only the branch taken runs. A host model of the kernel in zerobas's own arithmetic, checked against zerobas's
        printed results first ([`sinturns_score.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/sinturns_score.out)): worst 1.43 (sine) and 1.40
        (cosine) over 8414 angles, the VG-8020's measured worst 1.86; before, 2.58. spec-live on KTR_run1: R-SIN-NEAR
        holds on every case; R-SIN-USE now holds too (the old kernel ran the cosine polynomial last, so SIN(0)'s FAC
        kept C's 1.0 in its mantissa bytes; now 0 * S leaves them zero). tanbig / math / float acceptance PASS.
