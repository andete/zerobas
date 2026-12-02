- [ ] **BDOS WRBLK WITH A RECORD COUNT OF 0 MAY STAMP THE PREVIOUS WRBLK'S CLUSTER CACHE INTO THIS FCB (+28..+31) (D-WRBLK0STALE -- found by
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
