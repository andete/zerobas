- [x] **D-SEQ64K — A sequential file past 65280 B loses its tail on our disk ROM**
      🎚️ TIER 6 — every edge, but data loss: first in line (filed 2026-12-09).
      🤖 **AUTONOMOUS** — a fix and the measured row.

      `PRINT #` to a file opened FOR OUTPUT stops growing the file at 65280 B (255 records of 256 B); the rest
      is dropped without an error. 270 lines of 250 B: the reference reads back 270 lines and LOF 68041, ours 260
      lines and LOF 65280 (evidence/AE_diskmsent_r123.out@a5bdd1314). The write keeps a 16-bit random record and size:
      disk/kernel-chanout.asm dout_write, "the random record (64 KB max: the size's high word stays 0)".
      Fix: a 24-bit random record (+33..35) and size (+16..18) on the sequential path, then the same row on
      ZB_FOREIGN_VG_8020 and C-BIOS_MSX1_EU_REPACK_DISK. Check APPEND and LOC past 64 KB too.
      Also seen: writing those 68 KB takes our disk ROM over 60 s of emulated time where the NMS 1200 needs less.
      Measure both before calling it a difference.
      ✅ **DONE (2026-12-09):** dout_write and msn_app (APPEND) are 24-bit. 270 lines read back as 270, LOF 68041,
      APPEND past 64 KB and at record and cluster edges as the reference, on both BASICs
      (evidence/AE_seq64k.out@a5bdd1314). The write speed is still to be measured.
