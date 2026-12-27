- [x] **D-DOS2KDOS1SYS — MSX-DOS 1 does not start on our MSX-DOS 2 kernel**
      🎚️ TIER 1 — a disk with MSX-DOS 1 on it leaves the screen black: on an MSX2 with `dos2.rom` every such disk, on our turbo R machines one whose boot sector has
      VOL_ID (made for MSX-DOS 2, or by openMSX). Kernels 2.20 and 2.31 start MSXDOS.SYS 1.03 with COMMAND.COM 1.08 from the same disk.
      🤖 **AUTONOMOUS** — the cause: MSXDOS.SYS 1 calls the disk ROM in page 1 at its fixed addresses, first $4030, then the BDOS functions one by one
      ([the list](../../disk/docs/index-by-address.md), some 50). `disk.rom` has them all, `disk2/` none, so the machine goes back to the kernel's start and round again.
      To do: the same addresses in bank 0 of `dos2.rom` (8.9 KB free there), each leading to the kernel's function. What each has to do is in the disk ROM's pages.
      Before that, measure on 2.20 what MSXDOS.SYS 1.03 gets there: the memory's top from $4030, the default drive, the DTA.
      Red until then: `make dosall-acceptance`, its four turbo R rows. zerobas-dos 1.0's MSXDOS.SYS stops after its first line on 2.20 as well.
      ✅ **DONE** 2026-12-27: bank 3 of `dos2.rom` has the addresses ([disk2/dos1sys.asm](../../disk2/dos1sys.asm)), and MSXDOS.SYS 1.03 with COMMAND.COM 1.08 does the same as on
      2.20 in 46 screens of short sessions and the 32 rows of dossession (`make dos2-check-dos1`); the four turbo R rows of dosall now compare with the FS-A1GT. Found on the way and
      repaired: a read by FCB from CON stopped after one line; a close by FCB asked "wrong disk" twice; functions 18h, 2Ch and 2Eh gave another A at `$F37D`; `$4022` called by a BASIC
      program crashed. The recordings: [the addresses](../../evidence/dos2k_entries_220.out), [the words for a break](../../evidence/dos2k_break_220.out).
