- [ ] **D-PAINTCOL255 — PAINT fills a pocket at column 255 that the VG-8020 leaves**
      🎚️ TIER 6 — one column at the screen's edge, in 2 of 448 random pictures.
      🤖 **AUTONOMOUS** — measure which pictures.
      `python3 evidence/paint_random.py 448`, cases 108 and 266: only pixels at x=255 differ, right of a line at x=254. 22 simple pockets
      at both edges (a box to x=254, a line at x=254 or x=1, the seed inside or outside) are the same on both, so the order in which the
      rows are visited matters too.
