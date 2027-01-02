- [x] **D-WRBLKGAP — WRBLK past the end: the new-cluster sector keeps disk bytes; references use DOS buffer**
      🎚️ TIER 6 — every edge (filed 2026-11-22).
      🤖 **AUTONOMOUS** — docs/bdos/BLOCKS.md R-BK-ROUND5 (evidence/XBBLK5_run1.out, run2.out XK5 10 / 15): WRBLK
      1 x 1 at RR 2000 on an 896-byte file through $F37D; read back, the VG-8020 + NMS 1200 and the CF-3300 both show
      bytes 1536 .. 2000 as the file's sector 0 (the last sector transferred, as case 9 left it) with byte 2000 in
      it; zerobas shows zeros. Round 6 (R-BK-ROUND6, evidence/XBBLK6_run1.out, run2.out XK6 11 / 15) names
      both sides: over a deleted file's cluster, zerobas shows that file's bytes (the DISK's -- the zeros above
      were the blank image), the references the LAST sector transferred (G's sector 1, not sector 0) with the
      new byte in it. The rest of the gap agrees on all three (older bytes in allocated sectors, the disk's in a
      skipped new one). A program that writes a sparse record and reads the gap sees different garbage.
      disk/ (the write path's partial sector in a new cluster: start from the buffer, do not read the disk).
      📏 **ITS FDC FACE (2026-12-03, D-BLKIOPERCALL's held sector):** four WRBLK calls of one 128 B record into a new
        file's first sector -- the CF-3300 issues no FDC command during them ([`AE_fdcseq_partial.out`](../../evidence/AE_fdcseq_partial.out)); zerobas ONE, the
        read of that freshly claimed sector (R79/6, [`AE_fdcseq_partial_hold.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_fdcseq_partial_hold.out)) -- wroe_read reads a sector the call
        starts mid-way or ends short of, a cluster wroe_ext just claimed included. The same rule as the bytes above:
        the references build that sector from the DOS buffer, not from the disk, so one fix answers both.
      ✅ **FIXED by D-WRPASTEOF (2026-12-19, f761e7461):** a part-written sector past the file's end is no longer read;
        it is built from the data buffer, as the references. spec-live: R-BK-ROUND5 and R-BK-ROUND6 hold on zerobas
        (docs/bdos/BLOCKS.md's run files refreshed). Its FDC face went with it (no read of the freshly claimed sector).
