- [ ] **DRIVE B's FAT IS NOT CACHED: ITS IMAGE AT $DF94 (THE CF-3300's) IS UNUSED, AND A B: LISTING READS THE FAT 5x (D-DRVBIMAGE,
      filed 2026-12-02 when D-DOSDRVBX closed -- the condition of Joost's Q8 ruling).**
      🎚️ TIER 5 — on-par speed (a one-drive user working on B:), and RAM-location parity with the CF-3300.
      🤖 **AUTONOMOUS** — 🏗️ RULED (Joost 2026-12-01, D-COPYSLOW Q8): *"After D-DOSDRVBX"* -- step 3 cached drive A
      only. D-DOSDRVBX closed 2026-12-02, so this is its turn.
      MEASURED (scratchpad/sessops_probe.py SESS=driveb, [AE_dosdrvbx_fix.out](../../scratchpad/AE_dosdrvbx_fix.out)): during `DIR B:MSX*.*` zerobas reads drive B's FAT
      sectors 5 times (22 FAT reads against the CF-3300's 6) and loads them over DRIVE A's image span ($E595); the
      CF-3300 keeps B's image at $DF94-$E593 (docs/disk/work-area.md) and A's at $E595, each loaded once. The work
      area (IMG_ST bit 0 = "drive A's image valid", img_load only with DSK_CURDRV = 0, every swap invalidates) is drive
      A's alone today (disk/kernel.asm mnt_keep, img_load / img_inval / img_flush). Before building: check what zerobas
      keeps in $DF94-$E593 now (`make ram-map-check`, docs/ram-map.md, the RAM atlas) and measure the CF-3300's B-image
      state cell (as IMG_ST's $E594 was) -- address-only, no reference code.
