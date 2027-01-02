- [x] **The negative-EXP deviation is wider than §12.9 recorded, and it is deliberate** Re-measured 2026-08-31 by D-NGRAM14,
      [`docs/archive/spec-basic-ngram14.md`](../../docs/archive/spec-basic-ngram14.md) §5, rows in
      `evidence/ngram14_probe.py@75c35e018`.
      [`docs/archive/spec-basic-mathpack-slice2.md`](../../docs/archive/spec-basic-mathpack-slice2.md)
      §12.9 recorded ONE argument (`EXP(-200)`) as a disposition BUG in the
      reference, with zerobas correctly returning the true 0. These rows show
      the whole negative tail behaves that way — `EXP(-150)`, `-175`, `-180`,
      `-200`, `-1E30`, `-1E38` all read `ERR 6` on both references and `0` here,
      while `EXP(-100)` (still representable) reads `3.72E-44` on all three and
      `EXP(1E30)` (a real overflow) reads `ERR 6` on all three.
      🎯 **AND IT IS PRODUCED BY TWO DIFFERENT PATHS.** K-N14B moves
      `EXP(-175/-180/-200)` and NOT `EXP(-1E30)`/`EXP(-1E38)`: the extreme
      arguments raise from `evmc_exp_huge` in the main ROM before the overflow ROM is
      dispatched at all, the rest from `fp_exp` in `overflow/mathfn.asm`.
      Worth knowing whenever §12.9 is revisited.
      🔴 **D-EXPNEG "FIXED" THIS TO MATCH THE REFERENCES AND WAS REVERTED IN
      FULL** — `math-acceptance` encodes the §12.9 decision and went red.
      Nothing here is owed; this entry exists so the next reader finds the
      MEASUREMENT rather than repeating the mistake.
      ✅ **CLOSED 2026-12-26: the references are followed** (Joost). Measured on the VG-8020, the NMS 8250 and the FS-A1WSX, all three
      the same: 0 down to a result of 1E-65, `Overflow` to 1E-129 (x = -149.67 to -297.03), 0 again to x = -75453, `Overflow` from -75454.
      `^` follows where it goes through `EXP`. 104 rows in `make argspace-acceptance` (`probes/basic/expneg_measure.bas`).
      🎚️ TIER 3 — an error where zerobas gave 0
