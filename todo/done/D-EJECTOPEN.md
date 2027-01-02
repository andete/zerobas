- [x] **D-EJECTOPEN — OPEN FOR INPUT of an existing file with the disk taken out said nothing; both references Disk offline**
      🎚️ TIER 2 — a lost I/O error (found while measuring the DOS project's held-directory report).
      🤖 **AUTONOMOUS** — measured, then fixed.
      📏 **MEASURED (2026-12-19, evidence/AE_ejecthold.out@a5bdd1314; CF-3300, VG-8020 + NMS 1200, ours):** right after an
        eject, all three trust the held root sector for ~60 interrupts after the last sector command: a missing
        name's OPEN / KILL says File not found and FILES lists the old directory, with no FDC command; later, the
        media check reads and Disk offline follows. The one difference: OPEN FOR INPUT of a file that exists then
        found its entry, failed the first data read, and ours left that failure pending (no error at OPEN or CLOSE);
        both references say Disk offline at the OPEN.
      ✅ **DONE (2026-12-19).** msn_in raises DISKOP_ERR after din_open_fcb's read-ahead (an empty file or a Ctrl-Z
        first byte still opens). AFTER: every row of AE_ejecthold.out the same as both references. Room 541 -> 535 B.
