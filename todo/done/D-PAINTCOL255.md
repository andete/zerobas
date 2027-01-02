- [x] **D-PAINTCOL255 — PAINT fills a pocket at column 255 that the VG-8020 leaves**
      🎚️ TIER 6 — one column at the screen's edge, in 2 of 448 random pictures.
      🤖 **AUTONOMOUS** — measure which pictures.
      `python3 evidence/paint_random.py@3934b4f4d 448`, cases 108 and 266: only pixels at x=255 differ, right of a line at x=254. 22 simple pockets
      at both edges (a box to x=254, a line at x=254 or x=1, the seed inside or outside) are the same on both, so the order in which the
      rows are visited matters too.
      ✅ **DONE 2026-12-25**: it was the order. The VG-8020 takes a stretch that sticks out to the right back from one pixel too far to the left when it ended at the
        screen's edge (evidence/paintorder_probe.out). `PAINT` in sub/paint.asm goes the same way now: 0 of the 448 pictures differ.
