- [ ] **D-GOSUBT5 — GOSUB's KEYWORD-ALONE TIME WENT 0.78× → 1.1× THE VG-8020's IN 11 DAYS, AND IT HAS NO DISK REFERENCE TO BLAME**
      🎚️ TIER 5 — on-par speed: a core statement crossing 1× (slower than the reference).
      🤖 **AUTONOMOUS** — measure first; no ruling needed.
      📏 **SEEN (2026-12-04, the daily sweep, scratchpad/AE_sweeps_1204.out; docs/tier-status.md before / after):** GOSUB's
        T5 cell 0.78× → 1.1×, RETURN's 0.89× → 0.67× the same run. The previous kwtime ran on bbed95c66 (11 days earlier).
        D-RUNT5NOISE's mechanism (a CF-3300 disk row's wobble, amplified by the twin subtraction) does not apply: GOSUB's
        reference is the VG-8020 with no disk.
      🧭 **SUSPECT (not measured):** D-FOREIGNBASIC step 1a (2026-12-03) put NEWSTT at its published $4601 -- if GOSUB's
        path now crosses a pinned `jp` per statement it pays it there; RETURN falling at the same time argues for noise
        or a shared baseline instead.
      ➡️ **STEPS:** (1) `make kwtime KW=GOSUB` (or the kwtime harness on GOSUB / RETURN alone) three times on HEAD -- is
        1.1× stable? (2) the same on bbed95c66 -- the zerobas-side ms of the row and its twin, both builds; (3) if it moved,
        bisect the 11 days on the zerobas ms (the reference replays from the cache).
