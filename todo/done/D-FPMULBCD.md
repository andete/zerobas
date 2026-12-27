- [x] **D-FPMULBCD — fp_mul with an invalid BCD digit (> 9): the new loop's leftmost cell can differ**
      (Found 2026-10-31 by D-REREAD batch 5.)
      🎚️ TIER 6 — only reachable through `CVD` / `CVS` of arbitrary bytes or a POKE
      into a float variable.
      🤖 **AUTONOMOUS** — measure first: what the VG-8020 prints for a product of a
      double whose mantissa holds a nibble above 9 (`CVD` of a crafted string). Valid
      digits give identical results (the batch-5 model; test_fpdiv_fast). The OLD
      loop could also write one byte BELOW MULPROD in pass 0 with such a digit; the
      new one cannot.
      ✅ **CLOSED 2026-12-26, not repaired**: measured, 24 products of six such numbers
      ([`badbcd_probe.out`](../../evidence/badbcd_probe.out)): 7 agree, 17 do not. No program makes such a number without poking it; it is
      listed under the differences of [numbers.md](../../docs/concepts/numbers.md).
