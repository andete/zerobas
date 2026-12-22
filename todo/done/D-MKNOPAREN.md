- [x] **D-MKNOPAREN — MKI$ / MKS$ / MKD$ without a parenthesis: error 24 on zerobas, 2 on the references**
      (Found 2026-11-24 by D-KWSPEC's conversion unit.)
      🎚️ TIER 6 — an error code; both refuse the statement.
      🤖 **AUTONOMOUS** — measured by [`kmkcv.py`](../../probes/basic/spec/kmkcv.py) groups FX / DFX ->
      [`KMC_run1.out`](../../evidence/KMC_run1.out); rules R-MKI-SYNTAX, R-MKS-SYNTAX, R-MKD-SYNTAX on
      [MKI$.md](../../docs/keywords/MKI$.md) and its siblings: KMC FX 5, 18, 31 and DFX 5, 18, 31 (zerobas NODISK and
      DISK alike). The other functions' `F` without a parenthesis (`R=CVI`, `R=ABS` ...) are 2 on zerobas too, so it
      is the three MK*$ tokens' own path.
      ➡️ When picked up: the MK*$ dispatch must require `(` and raise 2, as the one-argument functions do. The
      acceptance is the three SYNTAX rules.
      ✅ **FIXED 2026-12-23** by the one evaluator (D-LOADERBASIC step 4): the three MK*$ tokens are reached like every other function. The three
      SYNTAX rules hold.
      Checked live: `spec_live.py --keywords`.
