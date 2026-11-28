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
