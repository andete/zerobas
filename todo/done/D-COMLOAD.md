- [x] **AN MSX-DOS `.COM` LOADS IN 2.5x THE CF-3300'S TIME: RDBLK MOVES ONE BYTE AT A TIME, AND AT RECORD SIZE 1 THE
      PER-RECORD BOOKKEEPING RUNS FOR EVERY BYTE (D-COMLOAD, found 2026-12-02 under D-DISKRUN's YOUMAKOR row).**
      🎚️ TIER 5 — on-par speed: inside T2's 10x. Every program COMMAND.COM starts is loaded this way.
      🤖 **AUTONOMOUS** — black box: emulated seconds from the typed name to the next prompt, the CF-3300 the reference.
      MEASURED ([comload_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/comload_probe.py), [AE_comload.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_comload.out); a
      53376 B BIG.COM -- YOUMAKOR's M.COM's size -- whose first byte is RET, typed at A>): **CF-3300 7.75 s, zerobas
      19.26 s (2.5x)**; the FDC reads are the same in number (the CF-3300 107 across its two windows, zerobas 107).
      WHERE (zerobas only, YOUMAKOR's own load, evidence/AE_fray_s3race.out@a5bdd1314's method): COMMAND.COM issues ONE random
      block read (BDOS $27, record size 1, count = the file's size, DTA $0100); each sector's read is quick (motor on,
      read, motor off within ~20 ms) and then ~130 ms pass with the drive idle before the next -- CPU time. k47b2_body
      (disk/kernel.asm) moves the file a byte at a time: k47b2_xfer_rec's record bookkeeping (a 16-bit compare, a
      reload of RDBLK_CNT), k47b2_nextbyte's 4-byte BYTESLEFT test, rdblk_getbyte and dta_put_cnt per byte, 512 times
      a sector at RS = 1.
      ➡️ IDEA (not measured): a run copy -- when the record size is 1 (or for whole records inside the sector), take
      min(bytes left in the sector buffer, records still owed x RS, BYTESLEFT) in one LDIR (through P1_BLIT when the DTA
      is in page 1, D-P1WRITE), then the per-byte path for the record that straddles a sector or the file's end.
      Predict before building; the time between sectors is the witness (one revolution is ~200 ms, a sector passes
      every ~22 ms: under ~20 ms of work catches the next).
      🔨 **2026-12-02 BUILT, NOT YET MEASURED ON THE MACHINE: a run copy, k47b2_run (disk/kernel.asm).** At the
      byte loop it copies n = min(255, BYTESLEFT, the bytes left in SECTOR_BUF, the bytes owed -- this record's
      CNT, or at RS = 1 REQ - DONE) in one LDIR (P1_BLIT for a page-1 DTA) and moves BYTESLEFT / CNT / DONE /
      BUFPOS / DST as the byte path would; n = 0 (the buffer used up -- the refill stays rdblk_getbyte's --,
      BYTESLEFT 0, the EOF / zero-pad tail, a DTA in a 16 KB page's last 256 bytes) is the byte path. Estimate at
      RS = 1: ~385 000 T a sector before (~750 T a byte), ~15 000 T after (one refill byte, three runs of
      255 + 255 + 1 at ~1 050 T + 21 T a byte) -- ~107 ms -> ~4 ms at 3.58 MHz, under the ~20 ms window.
      Room: 139 B of pad (dsk_aged, ig_dpb and wrblk_size_max / to_wrbytes / copy4 moved out of the $75A5
      region; kr_copy / kr_avail / kr_clip in the pads before $4E4B / $47B2 / $509F). Unit test
      [test_comload_run.py](../../tests/test_comload_run.py): every row run twice, as built and with k47b2_run
      trapped to "nothing moved", identical in DTA / A / HL / BC / FCB / cells / sector reads, runs counted.
      Residuals: the 256 bytes before each 16 KB page boundary still go a byte at a time (a .COM from $0100
      crosses three -- ~3 revolutions); a DTA overlapping SECTOR_BUF or the RDBLK cells is the one input where
      the run and the byte path can differ. ➡️ NEXT: the witness -- comload_probe.py@75c35e018's BIG.COM time, and the
      gap between sector reads.
      ✅ **MEASURED AND CLOSED (2026-12-02):** the run copy (b79a4e813) on the machine -- the 53376 B BIG.COM loads in
      **6.01 s** (was 19.26 s; the CF-3300 7.75 s), the same 107 sector reads ([AE_comload_fix1.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_comload_fix1.out)). 🔮 "~8.4 s":
      MISS, faster -- the per-sector work now fits between sectors. Suites green: bdos, bdos-cfhost, bdosf37d, copy,
      catcopy, dossession, p1dta, p1multi, wcache, wrblkalt, seqmix, diskbasic, programs, nobasic, bdosunop, fcb0,
      ctlout, dosdrvbx; 108 unit files (tests/test_comload_run.py: every result identical to the byte path, the runs
      counted). Left as the agent named them, not filed: the 256 bytes before each 16 KB boundary still go byte by
      byte; a one-record RS = 1 read costs a little more than before.
