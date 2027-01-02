- [x] **D-RUNT5NOISE — RUN's T5 ratio flips between runs, so tiers-md-check goes red after kwtime re-runs**
      (The three T5 readings (1.1x, 1.5x, 1.7x) were on 2026-09-28.)
      🎚️ APPARATUS — a red that carries no information about the ROM.
      🤖 **AUTONOMOUS** — find why RUN's keyword-alone reading is unstable (its row
      re-runs a program, so the twin subtraction may be timing the reboot of the run
      rather than RUN itself) and either stabilise it or report it as `~`.
      📏 Three readings in one day, one ROM: 1.1× (07:40), 1.5× (15:30), 1.7× (the
      batch-10 FULL run, `evidence/b10_scoped.out@a5bdd1314`). Twice today the only red in a
      battery was this cell, and each time the fix was regenerating the doc.
      📏 **2026-09-29 — NOT RUN ALONE, AND THE NOISE IS THE REFERENCE'S:** FIELD's T5
      went 1.94× → 8.66× between two runs with zerobas's `fieldkw` identical to
      0.01 ms (2128.9) and the CF-3300's row moving 4012 → 3821 ms, because the second
      run re-measured the reference instead of replaying its cache
      ([`noasto_kwtime.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/noasto_kwtime.out) against
      [`copywild_kwtime.out`](../../evidence/copywild_kwtime.out)). The twin subtraction
      makes a ~5% reference wobble a 4.5× swing in the cell. Four other disk keywords
      moved the same run (BLOAD, DSKO$, KILL, LSET). So the fix is not RUN-specific:
      a T5 cell whose REFERENCE side is a disk row needs either several reference
      samples or a stability rule before it is shown as a number.
      📏 **2026-12-04 -- AGAIN, IN THE DAILY SWEEP** (evidence/AE_sweeps_1204.out@a5bdd1314, the first kwtime since bbed95c66,
        11 days): FIELD's T5 0.25× -> 1.2×, and the disk rows moved both ways the same run -- OPEN 0.46 -> 0.34, DSKF 1.1 ->
        0.63, KILL 1.0 -> 0.67, BLOAD 1.0 -> 0.52, BSAVE 0.39 -> 0.53, FILES 0.28 -> 0.61. Not separated from a real change
        (11 days of disk-ROM work lie between); the disk-row mechanism above predicts exactly such a spread.
      📏 **2026-12-15 -- NOT NOISE: THE READING DEPENDS ON WHICH ROWS RAN BEFORE IT.** Nine rows (fieldkw kill dskf files
        bload rset cvi inputkw runkw) timed three times with the cache off, alone (`--only`): identical to the microsecond on
        both machines, every run. The same rows inside the full sweep read otherwise (fieldkw's reference 3546 ms alone,
        4609 ms in the batch; runkw's T5 0.96 alone, 1.16 in the batch), and today's two full runs agreed on all 171 T5
        readings (the second served the reference from the refcache). So a row's time is a function of the batch: a disk
        row runs on the disk state the rows before it left (files written, FAT and directory layout), and its twin is
        measured in another batch. Adding or reordering a row, or either machine laying files out differently, moves the
        later rows' readings with nothing changed in them.
        ➡️ FIX DIRECTION: each disk row (row and twin) on the same fresh image -- an image swap between cases (openMSX's
        `diska` command in the case's Tcl) rather than a reboot per row; then a change in one row cannot move another's
        reading. RUN (a plain row) moves too: check whether its program's state carries over the same way.
      ✅ FIXED (2026-12-15): kwtime's disk groups boot once per case on the image as shipped (run_cases copies the
        fixture for each launch), four boots at a time (KWTIME_CASE_JOBS; the readings are emulated time). The 188 disk
        rows run twice that way read identically, all OK; a row's time no longer depends on the rows around it (kill's
        reference 2833 ms batched, 3088 ms on a clean image; dskf and cvi as when run alone). Cost: the disk groups take
        ~470 s of the sweep. The plain rows stay batched: with the same rows and ROMs they read the same every run (all
        171 T5 readings identical between today's two runs); RUN's 0.96 alone vs 1.16 batched is that batch's own,
        steady value, not a flip.
