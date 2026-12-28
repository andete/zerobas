- [ ] **D-BIOSSWEEP — Every BIOS call: registers and cells after it, ours against the originals**
      🎚️ TIER 2 — BIOS: a program that uses what a call leaves in a register or a cell; C-BIOS gets the repairs too.
      🤖 **AUTONOMOUS** — Joost 2026-12-28: "These sound great all 4. Approved after the ram work" (D-FILECELLS first, then these in order).
      ➡️ TO DO: our own small program in RAM calls each published entry with a few inputs; recorded: AF, BC, DE, HL, IX, IY after the return, and the cells of `$F39A`-`$FD98` it writes.
        Per generation its own list of entries. docs/bios has per page what is measured already: the sweep starts with what those pages leave open.
      Machines: the six of evidence/diskbasic_cells_probe.py (CF-3300, VG-8020 + HBD-F1, NMS 8250, HB-F700P, FS-A1WSX, FS-A1GT) and ours of the same generation. The originals' answers are
        recorded, so GitHub repeats the check. All originals agree and ours differs: repair it, or list it with the reason. They differ from each other: a list for Joost.
