- [ ] **D-DIRKEEP — the directory sector kept from mount to mount, as both references: no re-read per operation**
      🎚️ TIER 3 — speed (one disk revolution per CLOSE, FILES, KILL, NAME, OPEN after the first; BASIC and BDOS alike).
      🙋 **NEEDS-JOOST** — a RAM cell (2 B, the tag "FAT_MBUF holds root sector N, clean"). FAT_DIRSEC cannot carry it:
        it is also the root scan's cursor (dir_nextsec steps it before the read, and a scan that ends leaves it naming a
        sector it never read), and every operation resets it.

      📏 **MEASURED (2026-12-19, evidence/AE_closedir.out; CF-3300, VG-8020 + NMS 1200, ours):** both references read
        the root sector once per mount (`R0/2 R0/2 R0/3 R0/4 R0/8`, the 2-second media check) and then keep it: FILES
        twice -> one R0/8; OPEN, KILL of another file, DSKF, CLOSE between -> no read, every entry change written
        straight from the kept sector (`W0/8`); a 3 s pause before CLOSE -> still no read (the write path makes no
        media check); FILES, 3 s, FILES -> a second full mount. The CF-3300's extra `R` after each `W` is its VERIFY.
        Ours reads R0/8 at every directory operation: CLOSE `R0/8 W0/8`, FILES twice -> three R0/8 (mount + 2).
      🧭 **DESIGN (not started):** the tag set by rs_mbuf after a good read of a root sector and by fdir_wrback after a
        good write; rs_mbuf skips the read on a hit. Cleared by: any DSKIO through the page-1 bounce (driver.asm's
        dskio_route paths fill FAT_MBUF), fat_mount's media / FAT reads (they land in FAT_MBUF), img_inval (swap,
        FORMAT, DSKO$), a failed write after a patch (fat_dir_patch patches FAT_MBUF before fdir_wrback), and every
        code that writes FAT_MBUF's memory for itself -- SFIRST's page-1 scratch (dsm_p1_pre, its other half), the
        entry builder (kernel-dirsearch.asm), BUFIN's cells at FAT_MBUF + 1.. (kernel-basent.asm, kernel-errtext.asm,
        runtime.asm). List every writer again before the first edit (the flagged-overlap rule).
      ➡️ NEXT: Joost's RAM cell; then the design above, with the probe's nine phases as the gate (ours should read R0/8
        once per mount).
