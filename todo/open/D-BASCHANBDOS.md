- [ ] **D-BASCHANBDOS — Disk BASIC's file channels as FCB clients of the kernel, as the CF-3300's**
      🎚️ TIER 2 — the disk ROM's room (D-BUFINTEMPLATE needs ~190 B) and one file engine instead of two.
      🤖 **AUTONOMOUS** — slice by slice, each checked against the Disk BASIC suites and the CF-3300.
      🧭 **JOOST 2026-12-19:** "yes" to moving BASIC's channels onto the kernel's FCB functions, PRINT# / INPUT#
        through WRBLK / RDBLK first.

      **MEASURED (evidence/AE_basbdos.out, AE_basbdos_regs.out; entry counts and registers at the kernel's
      entries, the FCB and DTA in RAM):** the CF-3300's Disk BASIC keeps an FCB in each file block and the 256 B
      buffer as the DTA, record size 1 (the random record is a byte offset).
        - OPEN: SFIRST on a scratch FCB, then FMAKE (OUTPUT, random) or FOPEN (INPUT, APPEND).
        - PRINT#: WRBLK HL = 256 per full buffer; CLOSE writes the rest (WRBLK HL = the fill), then FCLOSE.
        - INPUT#: RDBLK HL = 256 per buffer.
        - APPEND: RDBLK of the last block (A = 1, HL = what was there), the block rewritten by WRBLK from there.
        - PUT / GET: record size := LEN, RR := the record number - 1, WRBLK / RDBLK HL = 1.
      Ours: the channels already hold FCB rows, but write / read / GET / PUT / OPEN / CLOSE go to the FAT layer
      by a path of their own (dout_write, dwr_copy, fat_rand_get / put, frnd_*, frl_*, fat_dir_create / update).

      ✅ **SLICE 1a (2026-12-19): PRINT#'s record writer is WRBLK.** dout_write sets the DTA to the record and calls
        wrblk_body with the channel's FCB and the fill; the private writer (dwr_copy, dwr_half2, dk_clus,
        dwr_secidx: the half-sector hold) is gone. ~110 B freed. Disk BASIC acceptance 35/35, unit 112, copy,
        recbig, dosbasic, fat_error_disposition, append, asavechan, seqmix, lof, seqwmode pass. Times
        (evidence/AE_printspeed.out): PRINT# 15.7 KB 27.5 -> 28.1 s (CF-3300 26.6 s); PUT x100 3.24 -> 3.64 s (4.15 s).
        diskbasic_probe_chancost reads MANGLED on every zerobas row, on HEAD's ROM too: an apparatus fault, not this.
      📏 Still private and slower than the CF-3300 (AE_printspeed.out): INPUT$ 15.7 KB 39.9 s (24.4 s), GET x100
        21.9 s (3.3 s). The table in disk/docs/overview/file-channels.md (first FDC command to last) predates
        slice 1a: re-measure its PRINT# row.
      ✅ **SLICE 1b (2026-12-19): INPUT#'s record fill is RDBLK.** din_fill sets the DTA to the record and calls
        k47b2_body with the channel's FCB and 256 (IX saved: RDBLK leaves it on the DPB); the byte-at-a-time copy
        through k47b2_nextbyte is gone. 24 B freed. The same suites pass. INPUT$'s time is unchanged (39.8 s): the
        cost is per byte, not per fill -- H.INDS runs once per byte and each entry finds the row again (dout_blk's
        subtract-37 loop) before the peek / take: a speed item of its own.
      ➡️ NEXT: slice 2, GET / PUT through RDBLK / WRBLK (record size := LEN, RR := the record - 1, HL = 1), which
        retires fat_rand_get / put, frnd_*, frl_* (GET is 6.7x the CF-3300's time today); then OPEN / CLOSE.
