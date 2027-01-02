- [x] **A WRBLK / WRRND THAT DOES NOT FIT: THE CF-3300 WRITES NOTHING; ZEROBAS WRITES WHAT FITS AND LEAVES ITS CLUSTERS
      IN THE FAT -- LOST CLUSTERS, OR A FILE'S DATA OVERWRITTEN (D-FULLWRITE, found 2026-12-02 by D-DISKCONTRACT gap 8).**
      🎚️ TIER 3 — common errors: a disk running full is an everyday error, and what zerobas leaves behind outlives the run
      (free space lost for good until a disk check; a file's old bytes replaced by a write that reported failure).
      🤖 **AUTONOMOUS** — black box against the CF-3300 (BDOSXG, `probes/disk/bdosxg.asm`, the images compared with
      `probes/disk/img_cmp.py` after `disk_probe_diff.py capture --keep-disks`).
      📏 **The rows (2 clusters free, 1 KB clusters):**
      - **WRBLK 8 x 512 B on a fresh file** ([`AE_g8_wrblk.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g8_wrblk.out), [`AE_g8_wrblk_img.out`](../../evidence/AE_g8_wrblk_img.out)): the CF-3300 A 1 **HL 0**, only the
        directory sector changes (the empty entry FMAKE made); zerobas A 1 **HL 8**, and the FAT holds 713 -> 714 (EOC)
        with 4 data sectors written -- a chain no entry points to (the FCB's first cluster stays 0): **lost clusters**.
        FCB +24: zerobas $40, the CF-3300 0.
      - **WRRND record 40 on a fresh file** ([`AE_g8_wrrnd.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g8_wrrnd.out), [`AE_g8_wrrnd_img.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g8_wrrnd_img.out)): the CF-3300 A 1 L 1, nothing but the
        directory; zerobas A 1 L $28, the same orphaned 713 -> 714 (no data written), FCB +24 $40, CR 0 where the CF-3300
        leaves $28.
      - **WRSEQ x 40** ([`AE_g8_wrseq.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g8_wrseq.out), [`AE_g8_wrseq_img.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g8_wrseq_img.out)): SAME -- 16 records written on both, the images
        byte-identical. Sequential writing is not affected.
      - **THE SEPARATING ROW -- WRBLK 2 x 512 (fits, 1 cluster), then WRBLK 8 x 512 from record 0 with other bytes**
        ([`AE_g8_twice.out`](../../evidence/AE_g8_twice.out), [`AE_g8_twice_img.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g8_twice_img.out)): the CF-3300's second WRBLK A 1 HL 0, and its
        file's cluster still holds the FIRST write's bytes, the FAT one cluster. zerobas HL 8, the cluster overwritten
        with the second write's bytes, a second cluster linked. Two rules fitted the first rows -- "check the whole
        request before writing" and "allocate, then roll back on failure"; this row separates them: **the CF-3300
        checks first** (rolling back the allocation would still have overwritten the existing cluster).
      🔬 **zerobas's side, from our source:** wrblk_body (disk/kernel.asm) writes sector by sector, allocating through
      wrblk_position_sec; a failure mid-way jumps to wrblk_full with the clusters already in the RAM FAT image, which
      FCLOSE's img_flush then writes out. WRRND extends through frnd_locate / frl_ext the same way. BASIC's PUT shares
      frnd_locate -- measure it too.
      ➡️ A free-space check before the first write in WRBLK and WRRND (clusters needed past the chain's end vs
      fat_count_upto), answering as the CF-3300 (A 1, HL 0 / L 1, nothing written, no FAT change); then the HL / +24 /
      CR residue. Gate it: BDOSXG's rows into bdos-acceptance with the image comparison.
      🔨 **FIXED, THE DAMAGE (2026-12-02): `wrblk_fits` (disk/kernel.asm)** -- before wrblk_body writes a byte, the
        clusters the request reaches less those the chain has, against `fat_count_upto`; short -> `wrblk_full`,
        which now answers A 1, **HL 0** (it answered HL = the request). WRRND past the end goes through wrblk_body, so
        it is covered too. Room: D-DISKCARVE's re-read candidates D 4-7, B 8, C 4-7 (+36 B before $75A5,
        evidence/AE_rr2_candidates.md@a5bdd1314); tests/test_img_flush.py's dir_stamp_date stub keeps the routine's new exit HL.
        After ([`AE_fw_wrblk.out`](../../evidence/AE_fw_wrblk.out), [`AE_fw_wrblk_img.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fw_wrblk_img.out), [`AE_fw_wrrnd.out`](../../evidence/AE_fw_wrrnd.out), [`AE_fw_wrrnd_img.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fw_wrrnd_img.out), [`AE_fw_twice.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fw_twice.out),
        [`AE_fw_twice_img.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fw_twice_img.out)): **the images byte-identical on all three rows**; the separating row 0 bytes
        different, gated as bdos-acceptance row **BDOSXG-TWICE** ([`AE_fw_twice_acc.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fw_twice_acc.out)). Predicted: images SAME on
        all three (hit), WRBLK's registers SAME (partial MISS: +24 below).
      ➡️ LEFT (tier 6 residue, the refusal's registers / FCB): (1) FCB +24 -- after a refused write on a file never
        written, zerobas keeps FMAKE's $40, the CF-3300 0 (both rows); (2) WRRND's refusal: L $28 (zerobas) vs 1, CR 0
        vs $28 -- in the $7F7C region (2 B free); (3) BASIC's PUT on a full disk (frnd_locate / frl_ext extend
        cluster by cluster: the same leak?) -- MEASURED, below; (4) WRBLK HL 0 growing the size (wzp_grow) on a full disk;
        (5) the gate compares no IMAGE yet (img_cmp by hand).
      📏 **(3) BASIC's PUT, 2026-12-02: THE SAME LEAK** (`probes/disk/disk_probe_putfull.py`, test720.dsk left with 2
        clusters free; `OPEN"T.DAT"AS#1LEN=128 ... PUT#1,40`, CLOSE, PRINT DSKF(0)) ([`AE_putfull.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_putfull.out)): both print
        `Disk full`; then the CF-3300's DSKF(0) is **2**, its FAT untouched, T.DAT's entry cluster 0; zerobas's DSKF(0)
        is **0**, the FAT holds 713 -> 714, and T.DAT's entry points at 713 with size 0 (predicted: hit). The cause is
        frnd_locate's extension (frl_alloc for an empty file, frl_ext at the chain's end -- both need GP_CLIDX + 1
        clusters at that point), not wrblk_body. ➡️ The same check there (a helper, ~12 B, + 4 B at each site);
        the regions ($4C29..$4E4B holds frl_ext, 0 B free; $46E6 holds frl_alloc, 2 B) need a carve first.
      🔨 **(3) FIXED (2026-12-02): `frl_fits` (disk/kernel.asm)** -- frl_alloc (an empty file) and frl_ext (the
        chain's end) first ask fcf_count for GP_CLIDX + 1 free clusters over the RAM image (no mount: frnd_locate has
        walked it); short -> fac_full (ERR 66 pending), nothing claimed. frl_ext's loop moved to frl_xlp, so the count
        runs once per PUT. After: `Disk full`, DSKF(0) **2**, the images byte-identical ([`AE_putfull_fix.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_putfull_fix.out);
        predicted: hit). tests/test_rand_extend.py's `full` row PINNED THE LEAK (chain 12) -- it now wants chain 0,
        66 pending, the image clean. Room: fopen_fill_body's record count as (size + 127) >> 7 (12 B), dpb_fill's
        shift loop and sector-size word (8 B) in the $4C29..$4E4B region; hr_rdmain moved to the $4EDE pad
        (frl_alloc's region). The candidates came from a read-only reviewer pass and were re-read before applying.
      🔨 **(4) MEASURED AND FIXED (2026-12-02): WRBLK HL 0 growing the size** (BDOSXG `--op wrblk --count 0 --recsz
        128 --wrr 40`: a 5-cluster size, 2 free). Before: the CF-3300 A 1, nothing claimed; zerobas A 1 with 713 -> 714
        left in the FAT ([`AE_fw_grow.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fw_grow.out), [`AE_fw_grow_img.out`](../../evidence/AE_fw_grow_img.out); predicted: hit). wzp_grow (disk/fat.asm) now enters
        wrblk_fits at its sector step (wf_sec) before wzg_pos walks; after: the images byte-identical
        ([`AE_fw_grow_fix.out`](../../evidence/AE_fw_grow_fix.out), [`AE_fw_grow_fix_img.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fw_grow_fix_img.out); predicted: hit), FCB +24 the one byte left. Room: wzp_grow's
        borrow test `or a` / `jr nz` (1 B) and the $4C29 pad (3 B, now 0).
      ➡️ LEFT: (1) FCB +24 after a refused write (every refusal row); (2) WRRND's refusal L / CR; (5) an image gate.
      ✅ **CLOSED 2026-12-02:** the damage is fixed and measured; the register / FCB residue moved to D-REFUSALREGS (tier 6).
