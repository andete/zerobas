- [ ] **D-TESTSTRATEGY — Formalise the test strategy at a high level, then optimise the whole test system**
      🎚️ TIER 2 — reasonable time: the gate system is rigorous but holds the work back (a scoped gate ~40 min, FULL
      longer; most reds are bookkeeping found late).
      🔭 SCOUT-THEN-ASK — write the strategy down and price each unit, then Joost decides what to cut / merge / move.
      🧭 **JOOST 2026-12-05:** "I do think at some point we should probably formalize the test strategy at high level and
      optimize the whole test system." -- NOT NOW (the approved quick fix, "2", is below); this item is the later,
      whole-system pass.
      ✅ **THE QUICK FIX (2026-12-05, approved):** (a) tools/precommit_bookkeeping.py in the pre-commit hook -- 14 fast
        units (todo marker / citation / items, ram-map, disk-mount, wall-assertion, temp-root, switch-build,
        redundant-load, dead-alias, rom-parts, battery-membership, probe-reach, the citation audit), parallel, ~8 s,
        refuses on a red (bypass ZB_SKIP_BOOKKEEPING=1); chosen from the `RED:` tally of 738 gate logs. (b) pick_gates:
        a Makefile change that only edits DISK_PARTS / SUB_PARTS membership is a ROM change (those files), not
        "the gate harness" (FULL). (c) disk-mount-check: a script that starts no machine is not a hit -- 20 ALLOW
        entries, all edit scripts, went with it.
      📏 **STARTING DATA:** the red tally over scratchpad/gate_wt/*.log (2026-12-05): tiers-md 28, ramatlas 19, todo-marker
        13, todo-citation 12, ram-map 10, disk-mount 10, selftest-check 9, wall-assertion 7, unit-test 6, temp-root 6,
        switch-build 6, redundant-load 4, then a long tail of emulator suites at 1-3 each.
      ➡️ **WHEN PICKED UP:** write the strategy down (what each layer proves: unit, static bookkeeping, emulator
        differential, knives, corpus, RAM atlas; which runs when; what a red costs), then price each unit by run time x
        how often it catches a REAL defect vs bookkeeping, and cut / merge / move to pre-commit accordingly.
