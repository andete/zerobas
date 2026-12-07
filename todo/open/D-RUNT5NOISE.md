- [ ] **D-RUNT5NOISE — RUN's T5 ratio flips between runs, so tiers-md-check goes red after kwtime re-runs**
      (The three T5 readings (1.1x, 1.5x, 1.7x) were on 2026-09-28.)
      🎚️ APPARATUS — a red that carries no information about the ROM.
      🤖 **AUTONOMOUS** — find why RUN's keyword-alone reading is unstable (its row
      re-runs a program, so the twin subtraction may be timing the reboot of the run
      rather than RUN itself) and either stabilise it or report it as `~`.
      📏 Three readings in one day, one ROM: 1.1× (07:40), 1.5× (15:30), 1.7× (the
      batch-10 FULL run, `scratchpad/b10_scoped.out`). Twice today the only red in a
      battery was this cell, and each time the fix was regenerating the doc.
      📏 **2026-09-29 — NOT RUN ALONE, AND THE NOISE IS THE REFERENCE'S:** FIELD's T5
      went 1.94× → 8.66× between two runs with zerobas's `fieldkw` identical to
      0.01 ms (2128.9) and the CF-3300's row moving 4012 → 3821 ms, because the second
      run re-measured the reference instead of replaying its cache
      ([`noasto_kwtime.out`](../../scratchpad/noasto_kwtime.out) against
      [`copywild_kwtime.out`](../../scratchpad/copywild_kwtime.out)). The twin subtraction
      makes a ~5% reference wobble a 4.5× swing in the cell. Four other disk keywords
      moved the same run (BLOAD, DSKO$, KILL, LSET). So the fix is not RUN-specific:
      a T5 cell whose REFERENCE side is a disk row needs either several reference
      samples or a stability rule before it is shown as a number.
      📏 **2026-12-04 -- AGAIN, IN THE DAILY SWEEP** (scratchpad/AE_sweeps_1204.out, the first kwtime since bbed95c66,
        11 days): FIELD's T5 0.25× -> 1.2×, and the disk rows moved both ways the same run -- OPEN 0.46 -> 0.34, DSKF 1.1 ->
        0.63, KILL 1.0 -> 0.67, BLOAD 1.0 -> 0.52, BSAVE 0.39 -> 0.53, FILES 0.28 -> 0.61. Not separated from a real change
        (11 days of disk-ROM work lie between); the disk-row mechanism above predicts exactly such a spread.
