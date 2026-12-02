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
      📏 **WHICH CALL MAKES WHICH WRITE (2026-12-02).** BDOSXW gained `--steps` (build_bdosxw_disk.py: drop records);
      [`wpfile_steps.py`](../../scratchpad/wpfile_steps.py) -> [`AE_wpfile_steps.out`](../../scratchpad/AE_wpfile_steps.out), handler calls by the BDOS function in progress:
        FCLOSE alone (nothing written)   CF-3300 none                 zerobas none
        WRSEQ + FCLOSE                   CF-3300 FCLOSE x2            zerobas WRSEQ, FCLOSE x2
        WRBLK + FCLOSE                   CF-3300 WRBLK, FCLOSE        zerobas WRBLK, FCLOSE x2
      So TWO differences: (a) the CF-3300's WRSEQ only dirties its sector buffer -- FCLOSE writes it (the data,
      then the entry: 2) -- where ours writes through at WRSEQ; (b) after a WRBLK (written through on both, nothing
      left dirty) the CF-3300's FCLOSE writes ONE sector, ours TWO. [`wpfile_fdc.py`](../../scratchpad/wpfile_fdc.py) (a write watchpoint on
      the WD2793 command register, each command with the program's `curfn`; [`AE_wpfile_fdc.out`](../../scratchpad/AE_wpfile_fdc.out),
      [`AE_wpfile_fdc_rw.out`](../../scratchpad/AE_wpfile_fdc_rw.out)): ours' FCLOSE writes the SAME sector twice, on a WRITABLE disk too -- it is not an
      error-path retry. ⚠️ The CF-3300's own data writes do not show at $7FB8 (WRBLK's data reached its image with no
      command logged there): its counts in that log are incomplete; only ours' are whole.
      🔍 (b)'s CAUSE, read in our source: close_read (disk/kernel.asm) calls cr_chkdir -> cr_dir -> cr_copy1/2 ->
      fat_dir_update (basic/fat-prim-body.inc -- SHARED with sub.rom), which writes the entry (dated today) and
      flushes the FAT; close_read then patches the FCB's own time / date (+22 / +20) into the same FAT_MBUF sector
      and writes it AGAIN (fdir_wrback). One write carrying all four fields is the CF-3300's. The order to keep:
      the entry, then the FAT (img_flush), as measured for CLOSE / SAVE (D-COPYSLOW S3). COPY's hkc_fin patches
      after fat_dir_update the same way -- probably the same double write; not measured.
      ➡️ (b) first (smaller, mechanical): one entry write at FCLOSE, without changing sub.rom's copy of the shared
      body -- price it against the disk ROM's wall first (`check_disk_walls.py`). (a) is a write-back buffer for
      WRSEQ: larger; measure what the CF-3300 does on a sector change and on FCLOSE with Retry before designing it.
