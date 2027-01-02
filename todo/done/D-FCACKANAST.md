- [x] **D-FCACKANAST — FILES wrote $FCAC (KANAST) and $FCAE (FLBMEM) under MS-BASIC: a Japanese MSX2 typed kana**
      🎚️ TIER 1 — Disk BASIC unusable from the keyboard after the first FILES on a Japanese MSX2.
      (Filed and fixed 2026-12-20, from C-BIOS's report while accepting cbios-disk-rom-6.)

      📍 **REPORTED:** the disk ROM as a cartridge on the Canon V-25: KANAST 00 before FILES, 02 after; every
        typed key then comes out as kana.
      📏 **MEASURED (evidence/AE_sysvarwrites.out, evidence/sysvarwrites_probe.py@3934b4f4d):** every system-area cell
        ($F380-$FFFF) the disk interface writes during a run of Disk BASIC statements on an empty disk, ours
        against the Sony HBD-F1, on the VG-8020 and the V-25. FILES was the only statement that left a cell
        changed: $FCAC = 02 (the FILES selector, zerobas BASIC's DISKOP_OP) and $FCAE = 01 (DISKOP_STATUS);
        the HBD-F1 leaves both 00. On the VG-8020 the main ROM clears $FCAC again; the V-25 keeps it.
      ✅ **FIXED:** FILES / LFILES keep the selector in FILES_OP ($EFEB, the unused FILES_ENTIDX) and the result
        in FILES_HIT (FILES_HASPAT's cell, once the listing has read it): both inside the disk ROM's claim. The
        disk ROM no longer names DISKOP_OP or DISKOP_STATUS. On the V-25 KANAST and FLBMEM stay 00 across FILES
        and LFILES, and PRINT 123 types as typed. Gates: 26/26 suites, unit tests, nobasic-all 12/12, diskguard
        GREEN, spec-live, asm warnings, disk-standalone-check.
      ➡️ **LEFT (the audit's other ours-only cells):** $FC9A (DISKOP_ERR; RTYCNT under MS-BASIC, only 00
        written in the run) is D-RTYCNTERR. The rest are not a host's state taken over: BUF ($F55E-$F567,
        BASIC's line-input scratch), VALTYP / DAC (a function's value), CSRY / CSRX / SCNCNT while the boot date
        prompt prints (the CF-3300 asks it too, the HBD-F1 does not), HOKVLD, and SLTTBL3 with $FFFF.
