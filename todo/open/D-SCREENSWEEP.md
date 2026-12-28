- [ ] **D-SCREENSWEEP — Screen memory and video registers after each graphics statement, ours against the originals**
      🎚️ TIER 1 — screen: a wrong pixel, colour or mode that a test on the text screen misses.
      🤖 **AUTONOMOUS** — Joost 2026-12-28: "These sound great all 4. Approved after the ram work" (D-FILECELLS first, then these in order).
      ➡️ TO DO: every graphics statement in every screen mode of the generation; after each one a checksum per area of the video memory, the video registers and the palette. A difference is
        looked at as a picture. Checksums only in the repo: the references' letter shapes stay out of it.
      Machines: the six of evidence/diskbasic_cells_probe.py (CF-3300, VG-8020 + HBD-F1, NMS 8250, HB-F700P, FS-A1WSX, FS-A1GT) and ours of the same generation. The originals' answers are
        recorded, so GitHub repeats the check. All originals agree and ours differs: repair it, or list it with the reason. They differ from each other: a list for Joost.
