- [x] **D-SQRZERO — SQR(0%) returns a zero with leftover digit bytes here; the VG-8020 returns 8 zero bytes**
      🎚️ TIER 6 — the value is 0 on both machines; only the result's bytes (VARPTR / PEEK) differ.
      🤖 **AUTONOMOUS** — measured by [`kmath.py`](../../probes/basic/spec/kmath.py) ->
      [`KMA_run1.out`](../../evidence/KMA_run1.out), rule R-SQR-ASSIGN on
      [SQR.md](../../docs/keywords/SQR.md) (what `R=SQR(x)` stores).
      After `R=-12345`, `R=SQR(N%)` with N% = 0 stores 00 12 34 50 00 00 00 00 here (KMA MI SQR 0) and `R=SQR(-0)`
      00 13 40 50 ... (KMA FX 110): exponent byte 0, the digit bytes whatever the number accumulator held before.
      The reference stores 8 zero bytes. After `R=0` the leftovers are zeros and the two agree (KMA FX 117); a
      single or double zero argument agrees (`SQR(0!)`, KMA FX 118; KMA MS / MD SQR 0).
      Goldfish pass 1 (2026-11-24): the two LET rows are now loaded by SQR.md's rule R-SQR-LET (both agree). The
      leftover digits are not R's own earlier ones: KMA FX 110 leaves 13 40 50 where R held 12 34 50. Stored in a
      single, `T!=SQR(0)` is 00 00 00 00 on both (KMA FY 69).
      ➡️ When picked up: `evmc_sqr` (basic/expr.asm) / `fp_sqrt` (sub/fp_sqrt.asm), the path an INTEGER zero takes
      to a double: it seems to set the exponent byte without clearing the digit bytes (not yet read). The
      acceptance is R-SQR-ASSIGN (2 zerobas cases); through USR the result is a clean zero on both (the leftovers
      there happened to be zeros), so R-SQR-ZERO agrees.
      📎 **2026-12-16:** ATN had the same leftovers (`R=ATN(0%)`, R-ATN-ASSIGN) and now clears all 8 FAC bytes for a
        zero argument (fat_zero, sub/fp_atan.asm); SQR's zero still goes through fsc_pack_zero (sub/fp_sin.asm), which
        writes the exponent byte only -- the likely site.
      ✅ **FIXED AND CLOSED 2026-12-16:** SQR's zero goes through fat_zero (sub/fp_atan.asm), shared with ATN: an
        exponent-0 single keeps its three digit bytes, every other zero (SQR(0%), SQR(-0)) is 8 zero bytes. KMA_run1
        refreshed: R-SQR-ASSIGN holds (KMA MI SQR 0, KMA FX 110); ABS / SGN / INT / FIX / SQR pages agree.
