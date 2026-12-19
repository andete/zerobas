- [x] **D-DIRKEEP — the directory sector kept from mount to mount, as both references: no re-read per operation**
      🎚️ TIER 3 — speed (one disk revolution per CLOSE, FILES, KILL, NAME, OPEN after the first; BASIC and BDOS alike).
      ⚖️ **JOOST 2026-12-19: the cell is $F2ED-$F2EE** (listed free; on the references only their own disk ROM writes
        there). Asked for: a RAM cell (2 B, the tag "FAT_MBUF holds root sector N, clean"). FAT_DIRSEC cannot carry it:
        it is also the root scan's cursor (dir_nextsec steps it before the read, and a scan that ends leaves it naming a
        sector it never read), and every operation resets it.

      📏 **MEASURED (2026-12-19, evidence/AE_closedir.out; CF-3300, VG-8020 + NMS 1200, ours):** both references read
        the root sector once per mount (`R0/2 R0/2 R0/3 R0/4 R0/8`, the 2-second media check) and then keep it: FILES
        twice -> one R0/8; OPEN, KILL of another file, DSKF, CLOSE between -> no read, every entry change written
        straight from the kept sector (`W0/8`); a 3 s pause before CLOSE -> still no read (the write path makes no
        media check); FILES, 3 s, FILES -> a second full mount. The CF-3300's extra `R` after each `W` is its VERIFY.
        Ours reads R0/8 at every directory operation: CLOSE `R0/8 W0/8`, FILES twice -> three R0/8 (mount + 2).
      📏 **THE RULE (2026-12-19, evidence/AE_dirtag.out, both references the same):** every root-sector read checks
        one held-sector tag, searches and entry writes alike. A 7-sector root (100 host-made entries): FILES leaves 13
        held; OPEN F40 (entry in 9) then reads 7, 8, 9, and its second pass 7, 8, 9 again (9 held, 7 a miss); CLOSE
        right after writes 9 unread; but OPEN F40 + PRINT#, FILES, CLOSE reads 9 before the write (13 was held). The
        directory came out whole on both (106 entries, F40's size right). AE_closedir's rows agree (FILES twice: one
        R0/8; KILL after OPEN: no read).
      📏 **NO REFERENCE ADDRESS TO COPY:** no cell in $C000-$FFFF ends each phase on the held sector's number (or its
        root-relative index): the references keep the tag in the RAM their disk ROM allocates below HIMEM, which ours
        does not have. FAT_DIRSEC cannot double as the tag (fat_dir_start / dir_nextsec move it before the read; the
        mount, BUFIN and SFIRST write FAT_MBUF without touching it). So a 2-byte cell of ours: Joost's choice.
      🧭 **DESIGN (not started):** one check in the root-sector read: rs_mbuf's root callers (dir_ldm, fr_entry,
        fat_dir_patch) skip the read when the tag names the sector; set after a good read or write of a root sector
        (fws_mbuf from fdir_wrback / fw_lp's write). Cleared by: any DSKIO through the page-1 bounce (driver.asm's
        dskio_route paths fill FAT_MBUF), fat_mount's media / FAT reads (they land in FAT_MBUF), img_inval (swap,
        FORMAT, DSKO$), a failed write after a patch (fat_dir_patch patches FAT_MBUF before fdir_wrback), and every
        code that writes FAT_MBUF's memory for itself -- SFIRST's page-1 scratch (dsm_p1_pre, its other half), the
        entry builder (kernel-dirsearch.asm), BUFIN's cells at FAT_MBUF + 1.. (kernel-basent.asm, kernel-errtext.asm,
        runtime.asm). List every writer again before the first edit (the flagged-overlap rule). fr_entry's own
        FAT_DIRSEC skip then goes (the tag covers it).
      ➡️ NEXT: Joost's 2-byte RAM cell; then the design above, gated by both probes (AE_closedir: ours reads R0/8 once
        per mount; AE_dirtag: ours reads what the references read).
      ✅ **DONE (2026-12-19).** DIR_TAG ($F2ED) names the sector FAT_MBUF holds as read; rs_mbuf (moved to
        disk/kernel-errtext.asm) skips the read on a hit while the mount is kept (IMG_ST bit 0, which a full mount, a
        swap, FORMAT, DSKO$, the $4010 writes and a failed transfer clear; the full mount reads sector 1 through
        rs_mbuf before img_load sets the bit again). dtag_clr at every other writer of FAT_MBUF: the $4010 bounce,
        CON's line cells, SFIRST's device entry and scratch half (dsm_p1_post), DSKI$ (the buffer is FWBUF),
        fat_media's BPB fields, a failed write from it (fws_mbuf), and WRBLK's product (WRBLK_MULACC = WBUF + 500:
        the first suite run caught it as two BDOSXG directory-image differences). KILL and NAME now patch the entry
        in FAT_MBUF (fat_find left it there) instead of re-reading it into the data buffer; fr_entry's own
        FAT_DIRSEC compare is gone.
        AFTER (evidence/AE_closedir.out, AE_dirtag.out): CLOSE writes the held sector unread, FILES twice reads it
        once, KILL after OPEN reads nothing, a CLOSE after FILES reads its sector then writes -- each as the
        references; the 106-entry directory intact. tests/test_dir_tag.py (mutation-checked); tests 111/111,
        diskbasic acceptance, BDOS acceptance, the disk and console probes, FORMAT, spec-live green.
        Left as found (old ROM the same): doubled commands from the Lost Data re-issue; one extra W0/8 in closedir
        phase 4; the R1/2 data pre-read at dirtag phase 6's CLOSE; our OPEN searches once where the references
        search twice. SNEXT still reads per call (dsm_p1_pre's scratch half): DIR gains nothing yet.
