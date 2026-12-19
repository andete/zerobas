- [x] **D-DIRSNEXT — SNEXT reads the root sector at every call: MSX-DOS DIR re-reads per entry**
      🎚️ TIER 3 — speed (DIR, and any SFIRST / SNEXT loop: one disk revolution per entry found).
      🤖 **AUTONOMOUS** — measure the references first, then a design from what they do.
      (Filed 2026-12-19, found while closing D-DIRKEEP.)

      📍 **WHY OURS RE-READS:** dsm_p1_pre (disk/kernel-console.asm) builds each found FCB in the other half of
        FAT_MBUF, so dsm_p1_post drops the held-sector tag (DIR_TAG) and snext_body clears FAT_DIRSEC: the next
        SNEXT reads its sector again. D-DIRKEEP's hold therefore does not reach DIR.
      🔮 **UNMEASURED:** that the references read each root sector once per DIR (their tag would hold across SNEXT
        calls, as it holds across CLOSE / FILES / KILL in evidence/AE_dirtag.out).
      🔧 **DESIGN APPLIED (2026-12-19, with D-BASDUP slice 4):** dsm_p1_pre / post fill a DTA outside page 1 in place
        and keep DIR_TAG; only a page-1 DTA still uses the FAT_MBUF scratch. BASIC's FILES (on SFIRST / SNEXT now)
        reads each root sector once, as the CF-3300's FILES does (evidence/AE_dirtag.out). Still unmeasured: the
        references' DIR (COMMAND.COM's DTA is $0080, not page 1, so ours now reads once there too).
      ➡️ NEXT: log the FDC commands of `DIR` on a disk with a two-sector root (the CF-3300, the VG-8020 + NMS 1200,
        ours; the MSX-DOS boot disk is local only, so the run file holds the FDC lines, no listing). If the
        references read once: move the found-FCB scratch out of FAT_MBUF (a place they use: measure, RAM is
        Joost's call) or build it straight in the DTA when that is not in page 1, then keep the tag.
      📏 **MEASURED (2026-12-19, evidence/AE_dirsnext.out; MSX-DOS DIR twice on the reference DOS disk with the
        root filled to 40 entries, every FDC command timed):** the CF-3300 reads the media sector and the FAT at
        SFIRST, then each root sector once, 2.7 s apart in the second DIR (the screen scrolls) without a check of
        the disk between them; the VG-8020 + HBD-F1 reads each root sector once and no FAT. Ours read each root
        sector once in the first DIR (the slice-4 design), but in the second DIR SNEXT's fat_mount found the last
        command over 1 s old and mounted again, twice: 19 reads against the CF-3300's 9.
        🔮 "the references read each root sector once per DIR" -- HELD, on both.
      ✅ **FIXED (2026-12-19):** snext_body keeps a mount SFIRST left loaded (IMG_ST bit 0) however old: the drive
        select, then the geometry from the DPB (dpb_geo), no read; SFIRST (the search index 0) mounts as before.
        AFTER: both DIRs read the CF-3300's sequence (media sector, FAT, the 5 root sectors once), 9 reads each;
        the second DIR 5.09 s (CF-3300 7.27 s). Room 613 -> 596 B.
