- [x] **D-NEGTINY — A negative result one power of ten too small is 0 here, and -1E-65 on the originals**
      🎚️ TIER 3 — reason: only at the very edge of the number range.
      🤖 **AUTONOMOUS** — `X#=1D-64:Y#=1.1D-64:PRINT X#-Y#` prints `-1E-65` on the VG-8020, the NMS 8250 and the FS-A1GT, with `SGN` -1; ours prints 0.
      A positive result that small is 0 on both, and so is `-X#/10`. `ABS` of the odd number is 0. So a negative difference (and `X#*-.1`) keeps its sign and digits
      with the exponent just below the range. To do: measure where the originals do it (`-`, `*`, `/`, singles, two powers too small), then decide.
      ✅ **CLOSED 2026-12-29**: measured on four originals (the same on all). A negative difference or product of exactly one power too small is `-1E-65`, whatever its digits; a negative difference further down is "Overflow"; a quotient is 0. No program can depend on that, and 0 is the better answer, so ours stays; it is in [known-differences.md](../../docs/known-differences.md).
