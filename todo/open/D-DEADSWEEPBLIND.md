- [ ] **D-DEADSWEEPBLIND — tools/check_dead_code.py misses dead code and would call live DOS entries dead**
      🎚️ APPARATUS — the `deadcode` gate's own model of the disk ROM.
      🤖 **AUTONOMOUS** — fix the three parse gaps and the seed gap, then re-run the sweep on HEAD.
      Found 2026-12-08 while classifying what the private channel convention leaves (D-FOREIGNCHAN): with the
        private hook rows dropped the sweep reported 154 dead spans; a re-run of its own model with these gaps
        patched found 54 more (822 B), and two of the 154 are live.
      - A label and its terminator on one line (`k_5C11: ret`, disk/kernel-chanrand.asm) is not read as a
        terminator, so everything after it stays live.
      - A `ds $XXXX - $` pad after a `ret` is read as falling through into the next label (kept rnd_parse, rnp_flt).
      - An empty label falls through into the next one (basent_tramp_end into sav_fits, disk/kernel-basent.asm).
      - Pinned MSX-DOS kernel entries whose label is not `k_XXXX` are not seeded: setdta_cache ($5058) and getalloc
        ($505D) were reported dead. Seed every label that directly follows a `ds $XXXX - $` pad.
      Done when: the gaps have selftest arms, and the sweep on HEAD reports what it reported before (0 dead) or
        each new finding is deleted or explained.
