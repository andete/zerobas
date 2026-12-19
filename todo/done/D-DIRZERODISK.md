- [x] **D-DIRZERODISK — FILES / DIR on an unformatted (all-zero) disk say File not found; the references a disk error**
      🎚️ TIER 2 — a wrong answer on a likely case (a blank disk in the drive).
      🤖 **AUTONOMOUS** — measure BASIC's FILES on an all-zero disk on both references first, then fix.
      📏 **REPORTED (2026-12-19, the DOS project, MSXDOS.SYS 1.03 + COMMAND.COM 1.08, DIR on an all-zero disk):**
        CF-3300: "Disk error reading drive A" / "Abort, Retry, Ignore?" (R: the same error; A ends).
        VG-8020 + HBD-F1, NMS 8250: "Unsupported media type error reading drive A", back at A> with no question.
        zerobas (old and new ROMs alike): "File not found".
        A style split: the VG-8020's answer ships (Joost's rule), once BASIC's rows are measured too.
      📏 **MEASURED (2026-12-19, evidence/AE_zerodisk.out; CF-3300, VG-8020 + NMS 1200, ours):** in BASIC both
        references read logical sector 1 only and answer 69 Disk I/O error to FILES, OPEN (in / out), KILL, DSKF
        and LOAD -- on an all-zero disk AND on a good disk whose FAT media byte is $00 (its BPB is never read).
        Ours read the boot sector for a BPB as a fallback (an unmeasured own choice): FILES said File not found,
        OPEN / KILL / LOAD raised error 0, DSKF printed 0, and the good-BPB disk listed its files.
        Back to back (inside the ~60-interrupt media-check window) the references then reuse the previous disk's
        layout and a zero FAT (DSKF 712, OPEN FOR OUTPUT writes); a typed statement never meets that, and ours
        answers 69 again there.
      ✅ **DONE (2026-12-19).** fat_geom_read fails the mount on a first byte that is no media ID with DSKIO's
        "other error" (DISKOP_ERR 69); the boot-sector fallback is gone. hk_dskf raises the mount's error instead
        of printing GETALLOC's 0 (lost since D-BASDUP slice 3). AFTER: all 12 rows the same as both references.
        tests/test_mediaid.py's fallback rows now expect Cy, one read, 69. Room 535 -> 529 B.
        Under MSX-DOS (the report's rows: CF-3300 "Disk error" + the question, VG-8020 "Unsupported media type"
        without one) not re-measured here: the DOS project re-runs its script on this commit.
