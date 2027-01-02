- [x] **D-SCREENSWEEP — Screen memory and video registers after each graphics statement, ours against the originals**
      🎚️ TIER 1 — screen: a wrong pixel, colour or mode that a test on the text screen misses.
      🤖 **AUTONOMOUS** — Joost 2026-12-28: "These sound great all 4. Approved after the ram work" (D-FILECELLS first, then these in order).
      ➡️ TO DO: every graphics statement in every screen mode of the generation; after each one a checksum per area of the video memory, the video registers and the palette. A difference is
        looked at as a picture. Checksums only in the repo: the references' letter shapes stay out of it.
      Machines: the six of evidence/diskbasic_cells_probe.py@75c35e018 (CF-3300, VG-8020 + HBD-F1, NMS 8250, HB-F700P, FS-A1WSX, FS-A1GT) and ours of the same generation. The originals' answers are
        recorded, so GitHub repeats the check. All originals agree and ours differs: repair it, or list it with the reason. They differ from each other: a list for Joost.
      ✅ **CLOSED 2026-12-28**: [`probes/basic/screensweep.py`](../../probes/basic/screensweep.py): 7078 statements, by hand and drawn at random, in every screen mode of the four generations; the
        originals agree with each other, and after the repairs ours is the same in all of them. Repaired: `PAINT` in `SCREEN 5` and up goes through a picture in the originals' order
        ([`paintorder2_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/paintorder2_probe.py), 40 pictures) with its rule for the last column; `PAINT` everywhere does not go back left from dots that had the colour; `PAINT` in
        `SCREEN 10` stopped wrongly at a 16 KB edge; `DRAW` and `CIRCLE`'s radius lines set a level line from the other end; `CIRCLE` draws a radius a second time where the originals do; a dot in
        `SCREEN 10` clears the operation. On GitHub: `make screensweep-acceptance`, 4378 statements.
