- [ ] **AN MSX-DOS `.COM` LOADS IN 2.5x THE CF-3300'S TIME: RDBLK MOVES ONE BYTE AT A TIME, AND AT RECORD SIZE 1 THE
      PER-RECORD BOOKKEEPING RUNS FOR EVERY BYTE (D-COMLOAD, found 2026-12-02 under D-DISKRUN's YOUMAKOR row).**
      🎚️ TIER 5 — on-par speed: inside T2's 10x. Every program COMMAND.COM starts is loaded this way.
      🤖 **AUTONOMOUS** — black box: emulated seconds from the typed name to the next prompt, the CF-3300 the reference.
      MEASURED ([comload_probe.py](../../scratchpad/comload_probe.py), [AE_comload.out](../../scratchpad/AE_comload.out); a
      53376 B BIG.COM -- YOUMAKOR's M.COM's size -- whose first byte is RET, typed at A>): **CF-3300 7.75 s, zerobas
      19.26 s (2.5x)**; the FDC reads are the same in number (the CF-3300 107 across its two windows, zerobas 107).
      WHERE (zerobas only, YOUMAKOR's own load, scratchpad/AE_fray_s3race.out's method): COMMAND.COM issues ONE random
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
