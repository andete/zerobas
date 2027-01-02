- [x] **DISK BASIC: THE CF-3300 OPENS DISK FILES ONLY AS #1-#6 ("Bad file number" for #7+, EVEN WITH MAXFILES=15); ZEROBAS OPENS
      ALL 15 (D-DISKFNUM6).**
      🎚️ TIER 6 — every error (a program that opens a disk file as #7 or higher errors on the reference and runs here).
      🤖 **AUTONOMOUS** — black box, the CF-3300 the reference; screen only.
      MEASURED 2026-11-28 (D-COPYSLOW U1, [bfiles_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/bfiles_probe.py), [AE_bfiles_u1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_bfiles_u1.out)): MAXFILES=15 (Ok on both), then
      OPEN of a disk file AS #7 or AS #15 with nothing else open: CF-3300 "Bad file number" (and PRINT #15 "File not
      OPEN"), zerobas opens it. #1-#6 open on both; "CRT:" AS #7 opens on both, so the limit is the disk's: the CF keeps
      a disk channel as one of SIX 37-byte MSX-DOS FCBs at $DEB5-$DF92. Not yet measured: the VG-8020 + NMS 1200's limit
      (a second reference, may differ); whether the CF refuses at OPEN only or at MAXFILES time in some other path.
      Fix belongs to D-COPYSLOW's staged redesign, step 1 (the channel table into the CF's six FCB slots) -- not alone.
      ⚠️ **LOST AND FIXED AGAIN (2026-12-28).** The LOAD family's move to MS-BASIC's channel convention (79d936670) dropped the check, so #7
      and up opened again. FCB 7 starts at $DF93, and drive B's FAT image at $DF94: with a file open on B:, an OPEN of #7 and a PRINT to B:
      reset a two-drive machine and left B:'s disk unreadable (Disk I/O error, [disk7_driveb.out](../../evidence/disk7_driveb.out)). `dout_row` (disk/fat.asm) refuses the number now, 52 as on
      the CF-3300, the same bytes. Found while checking the files page. Seven rows in `make badfnum-acceptance` (six_*).
