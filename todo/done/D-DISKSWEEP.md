- [x] **D-DISKSWEEP — The disk after every disk statement, byte for byte against the originals**
      🎚️ TIER 1 — disk contents: a wrong date, size, entry order or leftover byte shows on another machine.
      🤖 **AUTONOMOUS** — Joost 2026-12-28: "These sound great all 4. Approved after the ram work" (D-FILECELLS first, then these in order).
      ➡️ TO DO: the same program on a copy of the same disk on every machine, with the clock at the same time; the image compared after each statement: boot sector, FAT, directory, data.
        OPEN in every mode, SAVE (all forms), BSAVE, COPY, NAME, KILL, PUT, DSKO$, on an empty, a full and a fragmented disk.
      Machines: the six of evidence/diskbasic_cells_probe.py@75c35e018 (CF-3300, VG-8020 + HBD-F1, NMS 8250, HB-F700P, FS-A1WSX, FS-A1GT) and ours of the same generation. The originals' answers are
        recorded, so GitHub repeats the check. All originals agree and ours differs: repair it, or list it with the reason. They differ from each other: a list for Joost.
      ✅ **CLOSED 2026-12-28**: 159 statements on four kinds of disk, on six original machines and ours of four generations: every byte of the FAT, the directory and the files equal;
        recorded, `make disksweep-acceptance` on GitHub (7 s). Repaired: with a full directory (112 files) SAVE, OPEN, COPY and BSAVE of a new file did nothing and said `Ok`; now
        `Too many files` (67), as there. The hand-overs `cbios-handover-1` and `-2` have the same lines, so C-BIOS 0.37 and 0.38 lose such a SAVE too. Not compared, with the reason, in
        probes/disk/disksweep_cases.py: PRINT#'s comma, BSAVE ,S over unprotected memory, never written random records, and what follows a file's end.
