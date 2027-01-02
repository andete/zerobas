- [x] **D-DRVBIMAGE — Drive B's FAT is not cached: its $DF94 image is unused, a B: listing reads it 5x**
      🎚️ TIER 6 — RAM-location parity with the CF-3300 only (re-tagged 2026-12-02 from TIER 5: step 1 made B's FAT
      reads the CF's count, and step 2 saves no read -- the CF-3300 reloads A's FAT after the swap back too).
      🤖 **AUTONOMOUS** — 🏗️ RULED (Joost 2026-12-01, D-COPYSLOW Q8): *"After D-DOSDRVBX"* -- step 3 cached drive A
      only. D-DOSDRVBX closed 2026-12-02, so this is its turn.
      MEASURED (evidence/sessops_probe.py@75c35e018 SESS=driveb, [AE_dosdrvbx_fix.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dosdrvbx_fix.out)): during `DIR B:MSX*.*` zerobas reads drive B's FAT
      sectors 5 times (22 FAT reads against the CF-3300's 6) and loads them over DRIVE A's image span ($E595); the
      CF-3300 keeps B's image at $DF94-$E593 (docs/disk/work-area.md) and A's at $E595, each loaded once. The work
      area (IMG_ST bit 0 = "drive A's image valid", img_load only with DSK_CURDRV = 0, every swap invalidates) is drive
      A's alone today (disk/kernel-dskfmt.asm mnt_keep, img_load / img_inval / img_flush). Before building: check what zerobas
      keeps in $DF94-$E593 now (`make ram-map-check`, docs/ram-map.md, the RAM atlas) and measure the CF-3300's B-image
      state cell (as IMG_ST's $E594 was) -- address-only, no reference code.
      🔨 **STEP 1 (2026-12-02), -4 B: drive B's loaded image is VALID too.** The span at $E595 is the current
        drive's (every change of DSK_CURDRV after INIT is a swap prompt that flushes and drops it; dpb_geo reads
        dpb_ptr's, the current drive's DPB), but img_load's il_kept left IMG_ST bit 0 clear for B, so every B: mount
        reloaded the FAT. il_kept's B refusal went; B still writes through (fwe_b) and mnt_if keeps B's rule.
        After: `DIR B:MSX*.*` reads B's FAT 6 times, the CF-3300's count, from 22 ([`AE_drvb1_ours.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_drvb1_ours.out), sessops_probe.py@75c35e018
        SESS=driveb; predicted "toward 6": hit). The other track-0 reads in that step stay 6 against the CF's 3.
      ➡️ STEP 2, open: B's image at its own span $DF94-$E593 (free in zerobas, under HIMEM's $DF93) with its own
        state -- a RAM-map change (FULL gate); room first (the disk ROM has no 16 B run free). Measure the CF-3300's
        B-image state cell first (address only). 📏 NOT A SPEED STEP: in the same session the CF-3300 reads A's FAT
        in full again after the swap back (`keya FATr=6`, [`AE_dosdrvbx_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dosdrvbx_fix.out)) -- the key takes longer than DSKCHG's
        2 s -- so a kept A image would save it nothing; what is left is where the bytes sit (a PEEK of $DF94).
      ✅ **STEP 2 DONE 2026-12-18** (Joost: *"yes, give B: its own FAT image at $DF94"*, after asking whether keeping
        A's span was the less correct choice -- it was): drive B's FAT is loaded into FAT_IMG_B ($DF94-$E593, the
        CF-3300's), A's stays at FAT_IMG ($E595); img_base (disk/kernel-basent.asm) picks by DSK_CURDRV for img_load,
        fat_entaddr and ALLOC's IY, and B's write-through (fwe_b) writes from B's image. IMG_ST stays the one state
        cell (only the current drive's image is valid; every swap drops it, as before). An assert pins B's image to
        three sectors right under IMG_ST. Free in zerobas: two drives put HIMEM at $DF93 (every file slot under it);
        CTRL held means one drive, no B:. +3 B of ROM net (img_base 12 B in the $5FE5 pad).
        After: ALLOCIXIY matches byte for byte with no allowlist (IY $DF94 for B), and $DF94.. holds the same FAT
        bytes on both machines ([ALLOCIXIY_run.out](../../evidence/ALLOCIXIY_run.out)). tests/test_fat_write_fat_entry.py
        now tells B's image from A's. Suites green: unit 111/111, dosdrvbx, bdos, dossession, copy, catcopy, diskbasic,
        dosbasic, wrblkalt, p1dta, dskio, bdosf37d, fmtdos, dosmode.

