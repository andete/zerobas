- [x] **D-TESTSTRATEGY — Formalise the test strategy at a high level, then optimise the whole test system**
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
        a Makefile change that only edits DISK_PARTS / OVF_PARTS membership is a ROM change (those files), not
        "the gate harness" (FULL). (c) disk-mount-check: a script that starts no machine is not a hit -- 20 ALLOW
        entries, all edit scripts, went with it.
      📏 **STARTING DATA:** the red tally over evidence/gate_wt/*.log (2026-12-05): tiers-md 28, ramatlas 19, todo-marker
        13, todo-citation 12, ram-map 10, disk-mount 10, selftest-check 9, wall-assertion 7, unit-test 6, temp-root 6,
        switch-build 6, redundant-load 4, then a long tail of emulator suites at 1-3 each.
      ➡️ **WHEN PICKED UP:** write the strategy down (what each layer proves: unit, static bookkeeping, emulator
        differential, knives, corpus, RAM atlas; which runs when; what a red costs), then price each unit by run time x
        how often it catches a REAL defect vs bookkeeping, and cut / merge / move to pre-commit accordingly.
      🧭 **JOOST 2026-12-12 (picked up):** the apparatus feels like overcomplicated machinery. Direction: "the
        approach where we permanently record reference results which we can then compare with our code is a clean
        approach. We just have to make sure we make qualitative tests that have lasting value." So: reference answers
        recorded once into the repository (re-recorded on purpose when a test program changes), zerobas compared
        against them, which needs no reference ROM and so can run on GitHub. A test earns its place by testing
        behaviour that stays true (what a statement prints, which error, an edge case), not a number that moves with
        the layout.
      📏 **EXPERIMENTS (2026-12-12):** (1) the reference cache was 2,013 MB, of which 35 MB were reference answers;
        every entry predating the last harness edit was unreachable (its key holds the harness bytes and the openMSX
        version) and was deleted: 33,104 entries, 2.1 MB left. (2) branch exp/ci-emu: openMSX 21.0 from apt boots
        zerobas headless on GitHub's Ubuntu runner, `PRINT 1+1` reads ` 2`; 10 s of emulated time in ~1 s; the job
        2 min 23 s, mostly the ROM build.
      📏 **DONE SO FAR (2026-12-12/13):** probes/lib/recorded.py (ZEROBAS_RECORDED=record|replay) and two suites recorded:
        prec-acceptance and kwsweep (997 row verdicts identical to a live run; replay 1.9 s); the CI job `recorded` runs
        both on every push from tests/recorded/ (kwsweep 63 s on the runner, same tally as local).
      📏 **TRIAGE (2026-12-13, static read, scratch/suite_triage.md):** of 256 feature suites, 156 record as they are,
        39 need one hook in probe_refcache.cached_run, 23 are MSX-DOS / direct-Tcl probes, 8 small one-offs, 19 are
        zerobas-only, 9 drop candidates, 2 unsure.
      🧭 **JOOST 2026-12-13:** the 9 drop candidates: "yes, drop them" (deffn-strict, nobasic, ramatlas, ramfree,
        floorcensus, gosuboom, wcache, ceiling, diskalias). The suites that need an MSX-DOS boot disk: "this will have
        to wait till there is an opensource msxdos.sys+command.com" -- they stay local until then.
      📏 **RECORDED (2026-12-13, 710f414f7):** kwsweep plus 213 suites replay on every push in two parallel jobs,
        recorded-a and recorded-b (about 7 min each on the runner, both green); cached_run and settle timings are
        recorded too. Not on GitHub: the MSX-DOS suites (bufinctl, callsystem, diskguard) and foreignbasic, whose
        machines are built from the reference BASIC ROM. Left: the record-after-change group (perf-pin-check, sound,
        beep, play-trace, input, strout, lstout, gicini, diskascii, wrblkalt, verifyread, geteject, biosl, ctlout and
        the other non-DOS ones in scratch/suite_triage.tsv), then the gate simplification to commit / push / nightly.
      🧭 **JOOST 2026-12-13 — three runs:** commit hook; push = GitHub CI is the gate ("Yes" to GitHub replacing the
        local static gate); morning run: "Nightly can run when I look at the session in the morning on work days"
        (`make local`). The scoped, FULL and daily tiers, pick_gates.py, the hand-kept emulator list and the
        battery-membership exclusions are retired; membership is now tests/suites.txt + the static tier
        (tools/local_run.py --check).
      ✅ **CLOSED 2027-01-02**: there are three runs (the commit hook, GitHub at each push, the local run), one table of tests (`tests/suites.txt`), and the tests are in `probes/` by subject. Each check on the repository was held against what it had caught in 1,000 runs: 31 of 52 stay.
