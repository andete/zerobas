- [x] **D-KNIFEROWS — A knife harness scores the rows a crashed probe never printed as unmoved**
      🎚️ APPARATUS — knife harness completeness
      🙋 **NEEDS-JOOST** — may the fourteen `evidence/*_knives.py` go? No make target and no other script runs them (2026-12-30); each belongs to a measurement that is done. A later one is made anew with `probes/basic/kwknife.py`.
      The `*_knives.py` harnesses in `evidence/` share one template
      (`readflt_knives.py` onward): they compare only the rows a cut run
      printed with the baseline, so a probe that dies part-way reports its
      missing rows as unmoved. K-CS4 said "moved nothing" that way and a
      load-bearing store was removed on the strength of it
      ([`callsystem_knives_r1.out`](../../evidence/callsystem_knives_r1.out)).
      [`callsystem_knives.py`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/callsystem_knives.py) now refuses an
      incomplete run; give the other harnesses the same check (a FAIL can only
      hide an over-move there, never fake a PASS, but that is still blindness).
      ✅ **CLOSED 2027-01-02**: the harnesses are gone from `evidence/`, on Joost's yes. A later one is made with `probes/basic/kwknife.py`. The part on SEQREAD is D-SEQREADMOVE now.
