- [ ] **D-WRZERHL — WRZER WITH HL 2 AND RECORD SIZE $0180 WRITES ANOTHER SIZE, CLUSTERS AND DTA THAN THE REFERENCES**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/BLOCKS.md R-BK-ROUND4 (scratchpad/XBBLK4_run1.out, run2.out XK4 12 .. 17): WRZER
      ($28) through $F37D at RR 5 with HL 2 and +14 / +15 $0180 on a 384-byte file: the VG-8020 + NMS 1200 and the
      CF-3300 write the DTA's 128-byte record 5 (size 768, one cluster, the DTA left); zerobas makes the size 1280,
      links clusters 3 and 1 at +28 / +30 and leaves the DTA's first bytes 0. Round 2 (WRZER with HL 1 and record
      size 1) agrees on all three, so HL 2 or +15 nonzero moves it -- which one is the first thing to measure.
      disk/ (WRZER's record count / record size).
      📏 **SEPARATED (2026-12-03): THE RECORD SIZE, NOT HL.** scratchpad/xbblk4_v1.asm / v2.asm (XBBLK4 with case 12
        changed), `--row cf3300`: RS 128 with HL 2 -- case 12 the CF-3300's (0 bytes differ); RS $0180 with HL 1 -- 18
        bytes differ, as run 2 ([`AE_wzhl_v1.out`](../../scratchpad/AE_wzhl_v1.out), [`AE_wzhl_v2.out`](../../scratchpad/AE_wzhl_v2.out); predicted "the record size": hit). Cause: wrzer_body's zero
        fill (wz_lp) writes through wrblk_body, which takes its record size from +14 / +15 -- 384 B records for $0180;
        the references write 128-byte records whatever the size (R-BK-ROUND2) and leave +14 0, +15 kept (R-BK-ROUND4).
        wrrnd_ext's own `ld (ix+15), a` (0) also loses +15 on that path.
      ➡️ The fix, sized: the $47D1 entry to a wrapper -- fcb_ix, push +15, +15 := 0 (wrrnd_body already clears +14),
        call wrzer_body, then `pop bc / ld (ix+15), b / ret` (A, F, HL kept) -- ~19 B; no region has it (the largest pad
        14 B): a carve first. Then XBBLK4 run 2 again and BLOCKS.md's R-BK-ROUND4.
