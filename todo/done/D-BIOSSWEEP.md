- [x] **D-BIOSSWEEP — Every BIOS call: registers and cells after it, ours against the originals**
      🎚️ TIER 2 — BIOS: a program that uses what a call leaves in a register or a cell; C-BIOS gets the repairs too.
      🤖 **AUTONOMOUS** — Joost 2026-12-28: "These sound great all 4. Approved after the ram work" (D-FILECELLS first, then these in order).
      ➡️ TO DO: our own small program in RAM calls each published entry with a few inputs; recorded: AF, BC, DE, HL, IX, IY after the return, and the cells of `$F39A`-`$FD98` it writes.
        Per generation its own list of entries. docs/bios has per page what is measured already: the sweep starts with what those pages leave open.
      Machines: the six of evidence/diskbasic_cells_probe.py@75c35e018 (CF-3300, VG-8020 + HBD-F1, NMS 8250, HB-F700P, FS-A1WSX, FS-A1GT) and ours of the same generation. The originals' answers are
        recorded, so GitHub repeats the check. All originals agree and ours differs: repair it, or list it with the reason. They differ from each other: a list for Joost.
      ➡️ SEEN 2026-12-28 (statesweep): `PAD(0)` leaves a value in `$F866`-`$F867` and PAINT a 0 in `$F866` on all six originals, not on ours (GTPAD, SCANR); the FS-A1WSX and FS-A1GT hold
        `$40` in `KANAMD` (`$FCAD`) and in `MODE`: the keyboard's kana layout pin, which ours never reads.
      ✅ **CLOSED 2026-12-28**: about 250 published calls and inputs (main ROM, sub-ROM), each twice with opposite registers, on six original machines and ours of four generations; recorded,
        `make biossweep-acceptance` on GitHub (a few seconds). Every answer agreed. Repaired, where all the originals keep a register and ours did not, or leave a cell or the interrupts otherwise:
        ERAFNK (BC, HL), CHGCLR (DE, HL), TAPOUT (C, E), EOL (BC, L), CLS (BC), the sub-ROM's CHGCLR, GETPAT, WRTVDP, INSLNO, INIPLT, NVBXFL, PUTCHR, BEEP and NEWPAD; POSIT sets `TTYPOS`; TOTEXT
        and GETPAT leave interrupts on. What stays otherwise, each with its reason: EXCEPT in probes/bios/biossweep_cases.py (GTPAD's B and HL would cost 8 bytes in a full place; the kana layout pin and
        the values both sides leave in a destroyed register are not part of the check).
