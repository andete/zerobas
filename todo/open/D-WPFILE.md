- [ ] **WRITING A FILE ON A WRITE-PROTECTED DISK: ZEROBAS RAISES THE DISK ERROR FOUR TIMES WHERE THE CF-3300 RAISES IT
      TWICE -- AT WRSEQ TOO, AND TWICE AT FCLOSE (D-WPFILE, found 2026-12-02 by D-DISKCONTRACT gap 2's BDOSXW).**
      🎚️ TIER 3 — common errors: a write-protected disk is the everyday disk error; under COMMAND.COM each handler
      call is one "Write protect error ... Abort, Retry, Ignore?" for the user to answer.
      🤖 **AUTONOMOUS** — black box against the CF-3300; the gated row is in place (pinned).
      📏 New exerciser BDOSXW (probes/disk/bdosxw.asm, build_bdosxw_disk.py; `bdos-acceptance` row BDOSXW): on a
      write-protected disk, FOPEN a file the disk holds (WPFILE.DAT, 1024 B), WRSEQ 128 B, WRBLK 512 B (record size 1),
      FCLOSE; the program's own DISKVE handler records its entry registers and the BDOS function in progress, and
      answers Ignore ([`AE_g2_xw_bytes2.out`](../../scratchpad/AE_g2_xw_bytes2.out)):
        the CF-3300   handler calls: WRBLK, FCLOSE                 (2)
        zerobas       handler calls: WRSEQ, WRBLK, FCLOSE, FCLOSE  (4)
      Every call's registers agree (A = 0 drive A:, B = 1, C = $01 write / write-protect, the same DE / HL); every
      BDOS return agrees (FOPEN / WRSEQ / WRBLK / FCLOSE all A = 0 after Ignore). So the CF-3300's WRSEQ only fills its
      buffer (the sector goes out later), and its FCLOSE meets ONE failing write where ours meets two.
      PINNED: the 17 handler-slot / count bytes in disk_bdos_acceptance.py's ALLOWLIST["BDOSXW"]; everything else in
      the row is gated.
      ➡️ Find where ours writes at WRSEQ (the D-COPYSLOW per-call state / the sector buffer's flush) and which two
      writes FCLOSE makes; measure first what the CF-3300 does with Retry at each (BDOSXW --answers) before changing
      the flush rule -- the buffered sector must still reach the disk on a writable one (bdos-acceptance's other rows).
