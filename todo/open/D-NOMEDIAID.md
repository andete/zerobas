- [ ] **A DISK WHOSE FAT DOES NOT START WITH AN MSX MEDIA ID: ZEROBAS READS IT THROUGH THE BPB, THE CF-3300 DOES NOT
      (D-NOMEDIAID, found 2026-12-01 by D-COPYSLOW step 3's M4).**
      🎚️ TIER 6 — every edge: only a non-standard disk reaches it.
      MEASURED ([bpbrule_probe.py](../../scratchpad/bpbrule_probe.py) B3F / B4F, [AE_m4_bigfat.out](../../scratchpad/AE_m4_bigfat.out); a 720 KB disk, FAT starting with $F0, a valid BPB):
        3 sectors per FAT -- the CF-3300 boots it and runs its AUTOEXEC.BAS (the standard layout's place), then FILES
        says "Disk I/O error"; zerobas reads it fully. 4 sectors per FAT -- the CF-3300 does not find the program (the
        date question): unreadable; zerobas reads it fully.
      zerobas's fallback (fat_geom_read, disk/kernel.asm: no media ID in sector 1 -> the boot sector's BPB) was an own
      choice of D-MEDIAID ("no other clue"); the CF has none. D-COPYSLOW step 3 refuses a FAT over 3 sectors (its image
      holds 1536 B) -- the 4-sector half then matches; the 3-sector half (boot finds the program, FILES errs) stays.
      🤖 **AUTONOMOUS** — what the CF's "Disk I/O error" is (which DSKIO code; whether a media check refuses the ID)
      can be measured black-box before a fix.
