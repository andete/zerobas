- [x] **D-FCBEXTENT — Sequential writes ignore the FCB's extent and record; FOPEN opens any extent**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/FILES.md R-BF-EXTENT (XB2 4-9): with +12 = $FF (left by FMAKE over a pre-filled
      FCB) the references' WRSEQ answers A 1 and writes nothing, FOPEN answers A $FF (no extent 255); zerobas's write
      and open succeed, so FSIZE reads 1 record against 0. disk/ (wrseq_body, bdos_open: the extent).
      Round 3 (XBFILE3, R-BF-SEQ3 / R-BF-OPEN3) WIDENED it: the references' WRSEQ writes at the FCB's current record
      (+32 AND $7F) -- CR $85 writes record 5 (a 768-byte file), CR $FF record 127 (16384 bytes, then extent 1, CR 0)
      -- and FOPEN refuses an extent the file lacks (+12 1 on a 0-record file); zerobas writes record 0 every time and
      opens any extent. A program that positions by CR (or by extent) writes at the wrong place on zerobas: tier 6
      as filed, but read it again when a corpus program writes files.
      📍 **2026-11-30 (D-COPYSLOW 2.4b-2 S4): HALF OF ROUND 3 IS NOW THE CF-3300's.** SEQWRITE writes at the FCB's
      record R = EX * 128 + CR when R is inside the file or at its end (FOPEN A.DAT of 4 records, two SEQWRITEs ->
      "abCD", 512 B, as the CF-3300: probes/disk/seqwmode_acceptance.py). A record PAST the end -- the gap cases this
      item names (CR $85 / $FF on an empty file, extent $FF) -- still goes AT THE END, by an explicit rule now
      (swr_r, disk/kernel.asm: min(R, size >> 7)): the body extends a chain by one cluster only, and the CF-3300
      fills the gap with clusters (R-BF-SEQ3) or answers 1 (R-BF-EXTENT). Fixing the rest means the gap fill
      (WRBLK's wrblk_position_sec does it) and a disk-full answer before any allocation; FOPEN's extent check is
      untouched.
      📏 **FOPEN'S EXTENT RULE, MEASURED (2026-12-03):** BDOSXD, one FOPEN on a file of a given size with fcbA +12 set
        (build_bdosxd_disk.py's new `--fcba-ex` / `--add NAME.EXT:SIZE`), the CF-3300 against zerobas:
        size 0 / 1 / 16256 with EX 1 and 16383 with EX 2 -> A $FF, HL $00FF (FOPEN's "not found");
        16257 / 16383 / 16384 / 16385 with EX 1 -> A 0. **THE RULE: extent EX opens when the file's record count
        ceil(size / 128) >= EX * 128** -- 16257 / 16256 separate it from a byte threshold (predicted: hit; the two
        earlier guesses, "16384 refused" and "16383 refused", MISSED). zerobas opens every extent ([`AE_fcbex_R127_1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_R127_1.out),
        [`AE_fcbex_R128_1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_R128_1.out), [`AE_fcbex_E0_1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_E0_1.out), [`AE_fcbex_E1_1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_E1_1.out), [`AE_fcbex_X16KM_2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_X16KM_2.out), [`AE_fcbex_a.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_a.out), [`AE_fcbex_b.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_b.out), [`AE_fcbex_c.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_c.out)).
        ➡️ The fix, sized: after mnt_find in fopen_fill_body ($4C29..$4E4B region, 0 B free), `call fx_chk` (3 B);
        fx_chk elsewhere (~28 B): EX = 0 returns; else H = (size + 127) >> 14 against EX, a refusal drops the return
        and goes to ds_none (A $FF, HL $00FF). Room first. (The opened extent's +15 / RC is not measured.)
      🔨 **FOPEN'S HALF FIXED (2026-12-03):** fx_chk (disk/fat.asm), called by fopen_fill_body after mnt_find: EX = +12
        > 0 and (size + 127) >> 14 < EX answers as a miss (ds_none: A $FF, HL $00FF). R127 / R128 / E0 at EX 1 and
        X16KM at EX 2: 0 of 8 bytes different from the CF-3300 ([`AE_fcbex_fix_R127_1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_fix_R127_1.out), [`AE_fcbex_fix_R128_1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_fix_R128_1.out),
        [`AE_fcbex_fix_E0_1.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_fix_E0_1.out), [`AE_fcbex_fix_X16KM_2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fcbex_fix_X16KM_2.out); predicted: hit). Room: nine carves in $47D1..$4C29 / $4C29..$4E4B
        (evidence/fcbex_edit.py@56ad77fd1). docs/bdos/FILES.md and BLOCKS.md: spec_live OK.
      ➡️ LEFT: WRSEQ past the end (the gap fill and the disk-full answer, R-BF-SEQ3 / R-BF-EXTENT's WRSEQ half).
      ✅ **CLOSED 2026-12-28**: WRSEQ takes the whole 16-bit extent (+12 and +14) and grows the file up to a record past the end, or answers 1; FOPEN's +15 counts
        the records in the extent it opens. Five original machines and zerobas agree on 324 rows
        ([`evidence/seqpos_probe.out`](../../evidence/seqpos_probe.out), `make seqpos-acceptance`). What still differs in the page's rules is F (D-F37DREGS).
