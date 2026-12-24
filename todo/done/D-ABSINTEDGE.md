- [x] **D-ABSINTEDGE — `ABS(-32768%)` is a single on the VG-8020 and a double here**
      🎚️ TIER 6 — one value at one edge, and only its TYPE differs: both machines give 32768.
      🤖 **AUTONOMOUS** — measured by [`kmath.py`](../../probes/basic/spec/kmath.py) ->
      [`KMA_run1.out`](../../evidence/KMA_run1.out), which sees a result's type through the probe's own USR
      routine (VALTYP and DAC as USR receives them). Rule R-ABS-INT on [ABS.md](../../docs/keywords/ABS.md): every
      other integer gives an integer, and -32768%, whose 32768 is no integer, gives the SINGLE 32768 (45 32 76 80) on
      the reference -- here the DOUBLE 32768 (KMA MI ABS -32768; KMA FX 16, `ABS(&H8000)`). The value is the same, so
      PRINT, `/` and assignment cannot tell them apart (a scratch check of `ABS(A%)/B!` printed the same on both);
      a USR routine reading VALTYP, or the precision of a later single-only step, can.
      Goldfish pass 1 (2026-11-24, group FY): stored in a variable the difference vanishes -- `T%=ABS(&H8000)` is
      Overflow (6) and `T!=ABS(&H8000)` the single 32768 on both machines (KMA FY 51, 52; rule R-ABS-TARGET).
      ➡️ When picked up: `evmc_abs` in basic/expr.asm (the -32768 path). The acceptance is R-ABS-INT and its control
      "ABS(-32768%) the DOUBLE 32768 -- zerobas's rule" in
      [`kmath_controls.py`](../../probes/basic/spec/kmath_controls.py) (FALSE on 1 of the reference's cases).
      ✅ DONE 2026-12-24: the VG-8020 and the CF-3300 give the single 32768 for ABS, unary minus, `*` and `\`, and a double
      for `+` and `-`; also `x - (-32768)` with x >= 0 is a double there. All alike here now
      ([`int_edge_type.out`](../../evidence/int_edge_type.out)), through one shared ending (`int_signed`, basic/float-arith.asm).
