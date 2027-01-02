- [x] **D-DISKCARVE — Two fixes wait on disk-ROM bytes that are not there**
      🎚️ BUDGET — disk-ROM carve: the space D-SDSBOOT's ENASLT bridge (TIER 1, ~14 B in the
      int_h_hiram template, disk/runtime.asm) and the D-FATRES re-do (TIER 5, LOAD 3x the
      CF-3300; evidence/fatres_wip.patch@a5bdd1314, ~150 B in fragments, no longer applies) both need.
      🤖 **AUTONOMOUS** — a carve changes no behaviour; the battery and the disk collection settle it.
      📏 `make basic-reloc` (2026-11-07): disk.rom's only free run of 16 B or more is the FDC
      window ($7F7F-$7FD0), which code cannot use; the pads D-FATRES used were filled since
      (D-COPYALL, D-LOADRUN, D-LOADFAT). The main ROM's carve tools (jr_mapper, dupspan_indep,
      carve_scout) read only the main image.
      ✅ **FIRST CUT (2026-11-07): 23 B for D-SDSBOOT's bridge.** [`jr_mapper_disk.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/jr_mapper_disk.py) (the main
      mapper pointed at disk.rom: [`diskcarve_jr.out`](../../evidence/diskcarve_jr.out), 9 sites, 1 in the region needed) and the
      pad roster (57 pads, 478 B, the largest 15): cpmver / stime / gtime (15 B) into the
      $4ECF pad and verify (2 B) into the $55F4 pad, both empty and never entered
      ([`padwatch_4ede.out`](../../evidence/padwatch_4ede.out), the ten DOS suites, positive control $4775 caught); the dirin /
      dskrst `jp` veneers removed (their one caller each jumps to the target). The $782B..$7F7C
      region took the bridge fix with 1 B to spare (2026-11-07).
      ✅ **SECOND CUT (2026-11-07, after Joost: "if we still need more room in the disk rom, that
      might be worth spending time on?"): 57 B from duplicate spans.** [`dupspan_disk.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/dupspan_disk.py) (the main
      tool pointed at disk.rom: [`diskcarve_dupspan.out`](../../evidence/diskcarve_dupspan.out), 30 byte-identical groups, a measured safe
      net of 96 B on 2026-11-07, all page 1). (1) disk/kernel-wrblk.asm's wroe_have_valid was a 47-byte PARALLEL
      COPY of the shared body's sector computation (basic/fat-prim-body.inc, now labelled
      frs_sector; SECTOR_BUF = FAT_DBUF in the disk build) -- now `jp frs_sector`: the $75A5
      pad 6 -> 52 B. (2) ffb_miss and fdel_miss were byte-identical to fren_miss: their five
      callers jump there (fdel's three `jr` became `jp`): $4E4B pad 5 -> 13, $7F7C pad 1 -> 6.
      The FAT / WRBLK unit tests are green (2026-11-07).
      ✅ **THIRD CUT (2026-11-07): 124 B more, from copies the label scan cannot see.** A plain
      repeated-byte scan over disk.rom ([`diskcarve_ngram.out`](../../evidence/diskcarve_ngram.out), sequences of 12 B or more, label
      boundaries ignored) found what dupspan_disk could not: (1) pg0_mainrom_in was a 66-byte
      copy of the bridge template's own page-0 switch (br_mainin_tmpl: EXPTBL into C, then
      br_p0in_tmpl -- the EXPTBL read before rather than after saving $A8, the same registers
      clobbered); it is `jp br_mainin_tmpl` now, the template's ROM bytes running in place
      (straight-line, absolute references only, the page they run in): $7F7C pad 6 -> 74.
      (2) the 19-instruction FAT12 locate (cluster -> FAT sector, parity, byte index) stood
      inline in getalloc's scan, fat_have_free_cluster's loop and fat_write_fat_entry_hot:
      one fat_locate in front of the $75A5 pin, three calls -- $4C29 7 -> 37, $7F7C 74 -> 104,
      $75A5 52 -> 48 (the helper's 34 B). basic/fat-prim-body.inc keeps its own three copies
      (the sub ROM assembles it). FAT / WRBLK unit tests green (2026-11-07).
      📏 **The four cuts together: ~204 B (2026-11-07)**, ~181 B of it free in pads now -- the
      largest 104 B in front of $7F7C -- against D-FATRES's ~150 B. The ngram scan lists more
      (the fdc_read_phys / fdc_write_phys prefix 34 B, the getalloc / fat_have_free_cluster
      scan bodies 60 B, rename / delete tails).
      📏 Verified on the FULL battery (250/250) + the excluded five; the disk collection
      ([`diskcorpus_dc5.out`](../../evidence/diskcorpus_dc5.out)) moved two rows, both explained: ss-final (the known interrupt-
      timing row, D-DISKRUN) and GAUNT -- bisected to the pg0_mainrom_in change, where the
      screen is IDENTICAL on both builds and only the classifier's one PC sample differed
      (evidence/gaunt_trans_good.out@a5bdd1314 / _bad.out: the same transfers into disk.rom; a 10 T
      `jp` in the old routine did not flip it, so not timing either). That found the
      classifier fault D-SDSBOOT's reopening records.
      ➡️ D-FATRES's room is there now; what blocks it is its own three reds (DI gaps, the
      FAT_DEFER staleness, MSX-DOS's use of $DE8D..) -- re-apply evidence/fatres_wip.patch@a5bdd1314 by
      hand onto today's tree first. The pads are FRAGMENTS (the largest 104 B).
      Next: the remaining safe groups (dirioin_done / const_notready +7, the `3effc9` tails,
      the `32aefc37c9` group), then a scan for a duplicate disk.rom routine already in the sub
      ROM, then a disk-ROM `jp` -> `jr` and duplicate-span scan over disk/*.asm (a freed byte is
      usable only in its own pinned region: rank the regions the two fixes need); then
      evictions of cold disk code into the sub ROM, as D-ROMSIZE did for main. The rule for every
      pad that takes code: `padwatch.py --also=` it first (D-PADSLIDE).
      ✅ **2026-12-02 (for D-WPFILE (b)): dskio_ext moved, 14 B into the $607B..$75A5 region.** dupspan_disk on
        today's ROM ([`AE_dc_dupspan.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_dc_dupspan.out)): 17 B safe net, NONE of it in that region. jp -> jr there, measured
        with REAL rebuilds (delete the ROM before each: same-second make kept a stale ROM and "built"): 1 B. So a MOVE:
        dskio_ext (absolute jumps only, one absolute caller, a `jp` before it) into the $4FA7..$4FB7 pad, which
        `padwatch.py` showed nothing enters ([`AE_dc_padwatch.out`](../../evidence/AE_dc_padwatch.out)). That pad is used now (3 B left); the disk ROM's
        usable holes: one, 16 B before $47D1 (`check_disk_walls.py`; re-read it, never quote).
      ✅ **THE SECOND RE-READ PASS (2026-12-02, Joost: "probably a few more fixes are going to need space ... I prefer
        both"):** four read-only reviewers re-read the ROM in slices -- ~300 B proposed, every row kept in
        [`AE_rr2_candidates.md`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_rr2_candidates.md) with its status. Applied one at a time with a REAL rebuild (evidence/carve_apply.py@75c35e018,
        [`AE_rr2_apply1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_rr2_apply1.out)), each re-checked against the source first: wrblk_full's reserve 3 B, slice D #2 #3 #8 #9 #10
        #11 #13 #14, slice B #13, slice C #1 #9 #12 -- the $75A5 region's pad 7 -> 37 B. The D-DISKREREAD reserve's
        "three inline fat_locate copies" were already gone (D-COPYSLOW's RAM FAT image). Spent at once: D-CTLOUTPUT's
        ^C (cc_basic, 11 B). Open rows: the list; slice A #3 (br_mainin_tmpl) moves RAM addresses -- its own slice.
      ✅ **THE THIRD RE-READ PASS (2026-12-16, Joost: "go ahead with carving room for D-FCBDEVNAMES"): 118 B.**
        Four read-only reviewers again; each row re-checked against the source and applied alone with a real rebuild
        (evidence/carve_apply.py@75c35e018). Rows and status: [`FCBDEV_carve_candidates.md`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/FCBDEV_carve_candidates.md).
        The pads 164 -> 282 B: $7FC0 76 (64 of it the FDC window), $75A5 35, $5FE5 24, $4E4B 21, $5C11 18, $53A7 17.
        Unit tests, the disk and no-disk acceptance suites, the BDOS and DOS-session suites green. Open rows: slice A #7,
        B #14 / #14b, C #5, D #4 (about 10 B).
      📎 **2026-12-17, FOURTH PASS (synergies)**: Joost "do another carve pass first" (for D-FCBDEVNAMES's CON
        read), then "look at what code does at a higher level, find possible synergies, and then dive down
        again". Applied +258 B (dense BDOS table, defragmenting moves, console / init and file-path synergies);
        the pads of 5 B or more 161 -> ~340 B. The measured but unapplied reserve (~390 B, each with its open
        question) is in [`DISKCARVE_pass4.md`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/DISKCARVE_pass4.md).
      ✅ **CLOSED (2026-12-19, Joost: "go ahead with D-DISKCARVE"): both fixes it waited for are settled.**
        D-SDSBOOT's bridge was paid by the first cut and closed (68a6d2986, ddf44524f). D-FATRES was re-done and
        parked (00a216d2b: the resident FAT bought 4 %), and LOAD no longer needs it: on RDBLK since D-BASDUP slice
        5a, LOAD 3.5 KB takes 0.97 s against the CF-3300's 1.38 s, BLOAD 4 KB 0.94 s both
        (evidence/AE_loadspeed.out). Room measured today (`make basic-reloc`, the pads): 553 B, about 490 usable
        (padend_7FC0's 90 includes the 64-byte FDC window); the largest usable runs 46 ($4E4B), 39 ($75A5), 37
        ($41EF). The unapplied reserve stays listed in evidence/DISKCARVE_pass4.md@a5bdd1314; the rule for the next fix that
        needs bytes is synergy first, at its design (D-BASDUP gave 103 B that way), a carve last.
