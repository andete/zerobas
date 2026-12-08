- [x] **D-DEADSWEEPBLIND — tools/check_dead_code.py misses dead code and would call live DOS entries dead**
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
      ✅ **DONE (2026-12-08):** fixes 17 (a label and its instruction on one line), 18 (a pin pad is not the span's
        last instruction) and 19 (every label after a pin pad is a seed, in all three builds: main's published
        CHRGTR / FRMEVL / NEWSTT / ERROR / READYR / FRESTR entries were live only by falling out of their pads),
        with selftest arms for 17 and 18, and 20 (an empty label that ends a measured run, basent_tramp_end, does not
        fall through). On HEAD:
        0 dead in all three builds; the 822 B the patched model found went with the LOAD family's sweep.

