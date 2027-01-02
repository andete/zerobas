- [x] **DSKIO WITH A MEDIA BYTE THAT IS NONE ($EE): THE CF-3300 REFUSES IT -- A 12, CY 1 -- WITH A DISK OR WITHOUT;
      ZEROBAS TRANSFERS (D-DSKIOMEDIA, found 2026-12-02 by D-DISKCONTRACT gap 8).**
      🎚️ TIER 6 — every error: a bad parameter from the caller.
      🤖 **AUTONOMOUS** — black box against the CF-3300.
      📏 Found on the empty-drive DSKFMT run (dskfmt.asm `--waitkey`, the drive emptied at t=30): after the first
      read fails the program reads on with media $EE (its unread buffer's fill) -- the CF-3300 answers 12 seven times,
      zerobas 2 (not ready) ([`AE_g8_fmtempty.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g8_fmtempty.out)). Separated with a disk PRESENT: phydioerr-acceptance's new row
      `read_badmedia` (sector 0, C $EE): the CF-3300 [R F 1 A 12 B 1], zerobas [R F 0 A 0 B 0] -- it reads the sector
      ([`AE_badmedia.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_badmedia.out); predicted: hit). So the CF-3300 checks the media byte BEFORE the drive, zerobas not at
      all. PINNED in disk_probe_phydioerr.py's KNOWN.
      ➡️ Which media bytes the CF-3300 takes ($F8..$FF? $F0?) -- a row per byte -- then dskio's check in front of
      the drive test (disk/driver.asm), answering 12.
      📏 **The rule (2026-12-02, evidence/media_sweep.py@75c35e018 over disk_probe_phydioerr's read(), ZEROBAS_REFCACHE=0):**
        PHYDIO READ of sector 0 with C = $00, $EE, $F0..$FF: the CF-3300 refuses every byte BELOW $F8 -- [R F 1 A 12
        B 1], with B as asked -- and reads with each of $F8..$FF; zerobas reads with all 18 ([`AE_media_sweep.out`](../../evidence/AE_media_sweep.out);
        predicted "below $F8 refused": hit). 
      🔬 **Where, from our source:** dskio's own `cp $F8` (disk/driver.asm) is a FEATURE for zerobas's internal callers --
        fat-prim passes C 0, "not a media ID, keep DSK_MEDIA" -- so the refusal belongs on the PUBLIC path only:
        dskio_ext (disk/kernel.asm, the $4010 entry: nothing in zerobas calls $4010). ~12 B there (push af / ld a,c /
        cp $F8 / jr c / pop af; the refusal: pop af / ld a,12 / scf / ret), and its region (before $4FB8) has 0 B --
        a carve first, or dskio_ext moved whole into room.
      🔨 **FIXED (2026-12-02):** dskio_ext (disk/kernel.asm, the $4010 entry) refuses C below $F8 -- A 12, Cy 1, B as
        asked -- before the write's img_inval; zerobas's own C 0 calls go to dskio directly. Room before $4FB8 (the third
        read-only reviewer pass, each row re-read): bdos_setdta_body's second store through setdta_cache_body (2 B),
        fat_media's BPB writer by a shared fmd_02c (5 B), co_ctl's `or a` after const_body (1 B), wr_sbuf's hold clear
        through dbuf_drop (3 B). After: the 18-byte media sweep SAME on all ([`AE_media_sweep_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_media_sweep_fix.out)); phydioerr-acceptance's
        read_badmedia SAME, its KNOWN pin removed ([`AE_md_phydioerr-acceptance.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_md_phydioerr-acceptance.out)). Predicted: hit.
      ✅ **CLOSED 2026-12-02.**
