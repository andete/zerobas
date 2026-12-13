- [x] **D-GATEFAST — the static gate takes about 5 minutes; Joost's target is about 1 minute**
      (Joost 2026-12-12: "the static gate is run a lot so it should take no more then perhaps 1 minute"; not urgent.)
      🎚️ APPARATUS — every pushed fix waits on `tools/gate_wt.py --tier static`. The 45313e9d3 run: wall 315 s (11 s build
      + 303 s gates), CPU 1464 s over 67 units. Largest: kwsweep 154 s wall / 307 s CPU, spec-live 444 s CPU, unit-test
      433 s CPU, selftest-check 95 s CPU, tiers-md-check 35 s wall, patch-freshness-check 19 s, latch-check 12 s
      (the gate log of 45313e9d3).
      📏 The reported wall leaves out the run's front: 45313e9d3's log was written 06:34:22 .. 06:46:31 (729 s) while it
        reports "wall 584s (13s build + 571s gates)", so ~145 s went to the worktree, the repacked + pristine C-BIOS
        build and the repack before the clock starts. That run also shared the machine with a 3-core desktop load
        (load average 30 on 10 cores); unit-test ran twice (a red unit is retried serially). Measure start to end.
      🤖 **AUTONOMOUS** — measure where the wall time goes (the critical path, not the CPU sum); then, per unit: cache on
      its inputs' hashes (a unit whose inputs did not change since its last green does not rerun), split kwsweep /
      spec-live / unit-test into parallel shards, or move a slow unit to FULL when a static unit covers the same
      invariant. A unit leaves STATIC only with Joost's yes. ACCEPTANCE: a static gate on a typical one-commit change
      in about 60 s wall, every row it ran before still covered.
      ✅ **SUPERSEDED (2026-12-13, D-TESTSTRATEGY):** the static tier now runs on GitHub on every push and nothing waits
        on it locally; the morning run runs it in full. No local gate to make faster.
