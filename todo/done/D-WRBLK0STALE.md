- [x] **BDOS WRBLK WITH A RECORD COUNT OF 0 MAY STAMP THE PREVIOUS WRBLK'S CLUSTER CACHE INTO THIS FCB (+28..+31) (D-WRBLK0STALE -- found by
      reading, NOT yet measured).**
      🎚️ TIER 3 — common errors, provisional: WRBLK with HL = 0 is MSX-DOS's way to set a file's size (extend / truncate),
      so the path is ordinary; a wrong +28..+31 cluster cache could send a later RDBLK / WRBLK of that file to the wrong
      cluster. Re-tier once measured.
      🤖 **AUTONOMOUS** — black box first: a BDOS exerciser (bdos-acceptance's style) doing WRBLK on file A, then WRBLK with
      HL = 0 on file B, then RDBLK of B; compare B's FCB +28..+31 and the data read with the CF-3300.
      FOUND 2026-11-28 by D-COPYSLOW's per-call analysis: wrblk_body jumps to wrblk_zero_path (disk/kernel.asm, ~4372)
      BEFORE it clears WRBLK_CURVALID (~4406); the zero path reaches wrblk_fcb_keep, which reads CURVALID (~8180) and, if an
      earlier WRBLK left it 1, writes that call's FAT_CURCLUS / WRBLK_CURSEC into this FCB's +28..+31 (wfk_cache, ~8187).
      READ THE LINES FIRST -- the numbers are from the analysis, and the fix may be one `xor a / ld (WRBLK_CURVALID),a`
      moved ahead of the zero-count branch.
      📏 **MEASURED (2026-12-02; new probes/bios/spec/xbblk12.asm on the `disk` and `cf3300` rows -- two files through one
      FCB, WRBLK with HL 0 to grow / shrink, ALLOC's free count after each; [AE_xbblk12_disk.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xbblk12_disk.out),
      [AE_xbblk12_cf3300.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xbblk12_cf3300.out); rounds 1-2 without ALLOC: [AE_xbblk12_r1_disk.out](../../evidence/AE_xbblk12_r1_disk.out), [AE_xbblk12_r1_cf3300.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xbblk12_r1_cf3300.out)) -- BIGGER
      THAN FILED.** Free clusters (713 on the empty disk) and the FCB after each call:
        step (HL 0)               VG-8020 + NMS 1200 / CF-3300              zerobas
        B empty -> 100 B          a cluster allocated: +26 6, free 708      NO cluster: +26 0, free 709; then RDBLK
                                                                            of B's 100 B answers A 1 (nothing read)
        B 100 -> 3000 B           grown to 3 clusters: free 706             nothing allocated: free 709
        A 4096 -> 6000 B          grown to 6 clusters: free 704             nothing allocated: free 709
        A 6000 -> 1500 B          VG: freed to 2 (708); CF-3300: NOT freed  freed (711) -- the VG-8020's
                                  (706) -- the references SPLIT
        +28..+31 after each       the FIRST cluster and index 0 (6/0, 2/0)  stale: the last WRBLK's (5/3, 0/3)
      🔮 "the stale cache": HIT; "the CF leaves +28 0": MISS (it resets to the first cluster); the missing allocation
      was not predicted -- a file grown by HL 0 reads back NOTHING here, a size with no chain. RE-TIERED: stays TIER 3, now
      a data error, not only a cache. The shrink split (does the CF-3300 free at FCLOSE?) is not measured; zerobas keeps
      the VG-8020's.
      ➡️ FIX: (1) the zero path GROWS the chain to cover the new size, allocating the first cluster of an empty file
      (+26); (2) after any HL 0 call, +28 := +26 and +30 := 0 (not the CURVALID cache -- which also closes the filed
      staleness).
      FIXED 2026-12-02 (unit-tested, NOT yet gated on the machine): MEASURED first on both references (VG-8020 +
      NMS 1200, CF-3300): an HL-0 GROW allocates the chain the new size needs (empty -> 100 B: one cluster, +26 = it;
      100 -> 3000: 3; 4 clusters -> 6000: 6) -- zerobas allocated nothing -- and after EVERY HL-0 call both leave
      +28/+29 = +26, +30/+31 = 0. The shrink split (VG-8020 frees at once, CF-3300 not in that call) is kept as the
      VG-8020's. Now: wrblk_zero_path's grow calls wzp_grow (disk/fat.asm) -> wzg_pos (disk/pageenv.asm) ->
      wrblk_position_sec to the new size's last sector -- the record path's own walk / wroe_ext extension, with
      WRBLK_REC = 0 / WRBLK_CNT = $FFFF so wroe_read reads no data sector (none is written); the FAT stays a dirty
      image, flushed by rrnd_finish. Disk full mid-grow = wrblk_full (A = 1), the record path's exit; >= 16 MB is
      disk full. wzp_seed (disk/pageenv.asm) writes +28..+31 and clears WRBLK_CURVALID; the CURVALID := 0 at the
      head of wrblk_body moved ABOVE the zero-count branch. tests/test_wrblk_zero_grow.py (11 checks fail on the old
      ROM). STILL OPEN: the black-box re-run of the probe on zerobas (bdos-acceptance style), then close.
      ✅ **MEASURED ON THE MACHINE AFTER THE FIX (2026-12-02; xbblk12 on both rows, [AE_xbblk12_fix_disk.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xbblk12_fix_disk.out),
      [AE_xbblk12_fix_cf3300.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xbblk12_fix_cf3300.out)):** zerobas's free counts, +26 and +28..+31 now equal the VG-8020's in
      every case (708 / 706 / 704 / 708; B's +26 6 and the cache 6/0, A's 2/0) and RDBLK reads B's 100 bytes (A 0);
      against the CF-3300 only the shrink's count differs (the references' split). 🔮 "zerobas = the VG-8020 on every
      decoded field": HIT. Now round 12 of docs/bdos/BLOCKS.md (probes/bios/spec/xbblk_rules.py; runs
      evidence/XBBLK12_run1.out / _run2.out): R-BK-ZEROGROW (A 0, the cache at the first cluster, the grows allocate
      708 / 706 / 704, the read) and R-BK-FCB12 (the FCB the same on both references) -- both hold on the references and
      on zerobas; the shrink's split declared UNSTABLE. spec-live re-runs them every gate.
      ✅ **CLOSED 2026-12-02 (evening):** the "STILL OPEN" above was met by the after-fix measurement just above (xbblk12
        on both rows, zerobas = the VG-8020 on every decoded field) and its rules R-BK-ZEROGROW / R-BK-FCB12, which
        spec-live re-runs every gate. Nothing left but the references' own shrink split (UNSTABLE, kept as the
        VG-8020's).
