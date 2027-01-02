- [x] **D-NOMEDIAID — A FAT without an MSX media ID: zerobas reads it through the BPB, the CF-3300 does not**
      (Found 2026-12-01 by D-COPYSLOW step 3's M4.)
      🎚️ TIER 6 — every edge: only a non-standard disk reaches it.
      MEASURED ([bpbrule_probe.py](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/bpbrule_probe.py) B3F / B4F, [AE_m4_bigfat.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_m4_bigfat.out); a 720 KB disk, FAT starting with $F0, a valid BPB):
        3 sectors per FAT -- the CF-3300 boots it and runs its AUTOEXEC.BAS (the standard layout's place), then FILES
        says "Disk I/O error"; zerobas reads it fully. 4 sectors per FAT -- the CF-3300 does not find the program (the
        date question): unreadable; zerobas reads it fully.
      zerobas's fallback (fat_geom_read, disk/kernel.asm: no media ID in sector 1 -> the boot sector's BPB) was an own
      choice of D-MEDIAID ("no other clue"); the CF has none. D-COPYSLOW step 3 refuses a FAT over 3 sectors (its image
      holds 1536 B) -- the 4-sector half then matches; the 3-sector half (boot finds the program, FILES errs) stays.
      🤖 **AUTONOMOUS** — what the CF's "Disk I/O error" is (which DSKIO code; whether a media check refuses the ID)
      can be measured black-box before a fix.
      ✅ **CLOSED 2026-12-28**: zerobas refuses such a disk now (`Disk I/O error` for every statement), as the Sony HB-F700P does. Measured
        with $00, $E5, $F0 and $F7 as the FAT's first byte on a 720 KB disk, `FILES`, `DSKF`, `RUN`, `OPEN ... FOR OUTPUT` in that order: the
        VG-8020 with an HBD-F1 reads it all, the CF-3300 fails only the second statement, the NMS 8250 and the FS-A1WSX the first and the
        third. The originals have no common rule; refusing always is one of theirs.
