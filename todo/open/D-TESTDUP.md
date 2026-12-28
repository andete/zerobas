- [ ] **D-TESTDUP — the test code: one launcher, programs from disk, no scripts that nothing runs**
      🎚️ TIER 5 — our own tools: no user sees a difference.
      🤖 **AUTONOMOUS** — the removal list goes to Joost first.
      Joost 2026-12-28: "maybe it is a good point to step back and reduce the amount of duplicate test code?", and on the plan: "yes. One thing to keep in
      mind though with this cleanup: running the tests _cannot_ get slower. If anything it should get faster."
      Counted that day: 389 scripts start openMSX with Tcl of their own (69 of them run by `make`), 245 also type with code of their own; 317 test scripts and
      about 1,240 in `evidence/` are used by nothing.
      Rules: one suite at a time; its time is measured before and after, and a slower one does not go in; the recorded answers stay the same; a merged test
      still catches the faults the old ones caught; the removal list goes to Joost before anything is removed.
      1. Everything that starts openMSX goes through one module; `probes/lib/basrun.py` is a layer on it. First the 69 that `make` runs.
      2. Programs come from disk instead of the keyboard, and from tape on a machine without a drive (Joost's idea). First the stored programs of the keyword sweep.
      3. Tests of the same thing are merged.
      4. Scripts that nothing runs are removed (the recorded results stay). Joost: yes, after seeing the list.
