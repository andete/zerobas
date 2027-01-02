- [x] **D-COPYMOTOR — A 32 KB COPY under MSX-DOS takes 4x longer since the motor stays on between DSKIOs**
      🎚️ TIER 2 — reasonable time: a regression in the cbios-disk-rom-3 release, the plainest thing MSX-DOS does.
      🤖 **AUTONOMOUS** — black box: emulated seconds from the typed COPY to "1 file copied", the CF-3300 the reference.
      📏 REPORTED (C-BIOS, 2026-12-11, same C-BIOS ROMs, only the disk ROM swapped; openMSX, throttle off):
        `COPY BIG.BIN B2.BIN`, 32768 bytes: MSX1_EU_DISK 7.60 s with cbios-disk-rom-2, 31.00 s with -3; MSX2+_EU_DISK
        9.30 / 31.60; MSX2_JP_DISK 8.10 / 31.00. The copy is byte-identical, and the 2 s idle motor-off works.
        MOTOR_CNT ($F1BF) reads 0 nearly throughout the COPY, a 100 now and then.
      🔍 THE ONE DSKIO CHANGE between the tags (git diff cbios-disk-rom-2 cbios-disk-rom-3 -- disk/driver.asm): DSKIO's
        end loads MOTOR_CNT where it called mtoff. MOTOR_CNT reading 0 fits fdc_prep clearing it at each next
        DSKIO: the motor is NOT going off mid-COPY; it now keeps spinning between sector calls.
      💭 HYPOTHESIS (unmeasured): the COPY issues one DSKIO per sector (D-COPYSLOW: 241 reads / 139 writes for 32 KB).
        With the motor dropped between calls, openMSX may restart the disk's rotation at the next motor-on, so the
        wanted sector comes up quickly; kept spinning, each call waits for the sector to come round (about 0.2 s a
        revolution: ~130 calls x ~0.18 s fits the 23 s). Then rom-2's speed was an emulator effect (a real drive
        would spin up each call), and the cost is the per-sector calls, which is what D-COPYSLOW's step 2 is about.
      ➡️ Measure first: (1) the same COPY on the CF-3300 and on both tags (evidence/copytime_probe.py@75c35e018); (2) the FDC
        command times against the index pulse on rom-3, which would show the rotational wait per sector.
      📏 **MEASURED (2026-12-11)** ([`AE_copymotor.out`](../../evidence/AE_copymotor.out); copytime_probe.py@75c35e018 on the C-BIOS
        host with only the disk ROM swapped; the FDC commands and the drive latch, with machine time): COPY of 32 KB
        CF-3300 21.8 s, cbios-disk-rom-2 10.0 s, cbios-disk-rom-3 33.5 s. Both tags issue the SAME commands
        (83 reads, 72 writes, 11 seeks); only the time between them differs:
        - rom-3: consecutive data-sector reads are 221 ms apart -- one full revolution each. The FAT engine asks
          DSKIO for ONE sector a call (read_sector: B = 1), and the work between two calls takes longer than the
          gap before the next sector, so every sector waits for the disk to come round.
        - rom-2: the same reads 25-30 ms apart, with the latch dropping the motor ($00) and raising it ($0D) between
          every two. openMSX stops the disk turning while the motor is off, so the next sector is still under the
          head when it comes back on. On a real drive the disk keeps turning (and spins up again each call), so
          rom-2's 10 s was an emulator effect; it is not the target.
        - CF-3300: data reads 19-21 ms apart (each next sector as it passes; ~32 ms at a track step); data writes
          alternate ~21 / ~220 ms (it catches every other). Its motor latch ($49) stays on.
        🔮 The hypothesis above: HIT (one revolution per single-sector call; motor-off froze the emulated disk).
      📏 **PROTOTYPE (2026-12-11, a scratch worktree, not committed):** RDBLK at RS = 1 reads each whole sector straight
        into the DTA (frs_to), and fdc_prep's 0.9 ms fdc_settle is gone: COPY 33.5 -> 27.8 s, the data reads 12.9 -> 8.1 s,
        byte-identical. Outside page 1 each next sector is caught (20-21 ms); about 1 in 7 still misses when the frame
        interrupt lands in the gap (with DI held, none miss -- not a fix: the clock and keys stop). A page-1 DTA misses
        every sector: dskio's bounce copy (512 B into place, ~3 ms) overruns the gap. The writes are untouched (64 x 220 ms).
      📏 **HOW THE CF-3300 MOVES A TPA SECTOR (2026-12-11)** ([`AE_copyslots.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copyslots.out): the slot
        in each page and PC / HL at every FDC command write; register values and slot state only): every data-sector
        read, write and step for COPY's buffer (HL in page 0 or 1: 126 reads, 63 writes, 11 steps) is issued at the
        FDC's page-2 window $BF80-$BFBF, with page 1 = RAM (3-0), page 2 = its own slot (3-1), and PC in page-3 RAM
        ($EFE0 reads, $F095 writes, $F142 steps). Its own buffers ($E595-$EF95) go through $7F80-$7FBF from page 1.
        So it runs its transfer loop from page-3 RAM with the interface in page 2 and the TPA whole in pages 0-1: no
        bounce copy for a page-1 buffer. Ours issues all 166 at $7F80-$7FBF with the ROM in page 1.
      📏 **THE NMS 1200 DOES THE SAME (2026-12-11)** ([`AE_copyslots_nms.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_copyslots_nms.out); a stock
        VG-8020 with the NMS 1200 as an extension, keys typed at fixed times): with openMSX's own NMS 1200 extension (the
        interface in page 1 only) MSX-DOS never reaches A> -- after the boot's last command it loops in page-3 RAM with
        slot 1 in page 2. With the interface mapped in pages 1-2 (a diagnostic copy), MSX-DOS boots and the COPY takes 9.5 s
        from the typed line: every data read, write and step for the TPA buffer goes to $BFF8 with page 1 = RAM, page 2 =
        the NMS 1200 and PC in page-3 RAM ($F013-$F0BA), each next sector caught, reads and writes alike (20-21 ms).
        So both references move TPA sectors from page-3 RAM through the interface's page-2 window, and the NMS 1200's
        own ROM needs that window to boot MSX-DOS. Our REF_VG_8020_NMS_1200 copies the stock extension's page-1-only
        mapping: that, not the screen, is the "blank screen at A>" noted in probes/disk/foreignbasic_acceptance.py.
      📏 **BY THE DTA'S PAGE, BOTH REFERENCES ALIKE (2026-12-11)** ([`AE_pagecase.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_pagecase.out);
        evidence/pagecase/pagecase.com@3934b4f4d: RDBLK / WRBLK of 1024 bytes at $1000, $3F00, $5000, $7F00, $9000):
        - a sector wholly in pages 0-1 (across $4000 too): the page-2 window from page-3 RAM (CF-3300 read $EFE0 / write
          $F095, NMS 1200 $F015 / $F013), page 1 = RAM;
        - a sector wholly in page 2: from the ROM through the page-1 registers, straight into place (HL in page 2);
        - a sector across $8000 ($7F00-$80FF): from the ROM into a page-3 buffer (HL in page 3), moved from / to place;
        - the CF-3300 reads each written sector back (a write is followed by a read of it); the NMS 1200 does not.
        Code fetched in $EF95-$F1C8 (addresses only): CF-3300 $EF95-$EFF9, $F005-$F023, $F026-$F036, $F043-$F05A,
        $F079-$F0C5, $F0F2-$F148, $F15C-$F175; NMS 1200 $EF97-$F040, $F045-$F05B, $F07E-$F0C0, $F0CF, $F0D2, $F10B-$F114.
        Both write all of $EF95..$F194 during a COPY. Ours there: RND_HSEC / DBUF_DIRTY / BSV_* $EFEC-$EFF5, P1_BLIT
        $EFFE-$F018, the stack $F038-$F067, SLOT6_CTRL $F0A0, INIT_HIMEM $F195. The placement is Joost's call.
      📏 **THE REFERENCES' TRANSFER CODE IS COPIED IN PER CALL (2026-12-11)** ([`AE_pagecase_ram.out`](../../evidence/AE_pagecase_ram.out),
        per page-case marker, addresses only): in every RDBLK / WRBLK whose sectors go through the page-2 window, the
        CF-3300 writes $EF95-$F17C and the NMS 1200 $EF97-$F137 afresh and then runs code inside that span; a call with
        the DTA in page 2 writes and runs nothing there. A call with a sector across $8000 writes the whole 512 bytes
        ($EF95-$F194 / $EF97-$F196, the sector's page-3 buffer). So both keep one 512-byte area just above their sector
        buffers that is the transfer code's scratch and the across-$8000 buffer, rewritten each call: nothing persistent
        lives there. Ours keeps persistent cells in that span (RND_HSEC, DBUF_DIRTY, FCH_RECLENS, P1_BLIT, SLOT6_CTRL)
        beside boot-only and Disk-BASIC-statement scratch. The C-BIOS boot stack ($F0A0 down, the VG-8020's INIT SP
        $F08E) also passes through it, at boot only.
      📏 **A PARTIAL SECTOR: A RESIDENT MOVER IN THE FIXED AREA (2026-12-11)** ([`AE_pagecase_bytes.out`](../../evidence/AE_pagecase_bytes.out);
        RDBLK / WRBLK of 100 bytes at $1000 / $5000 / $9000): on both references every byte into or out of the DTA is
        moved by code at PC $F1DD with all four pages RAM -- for page 0, 1 and 2 alike -- and nothing is written or run
        in $EF95-$F1C8 for these calls. The mover is resident in the published fixed area (the fetches at $F1D9-$F1E1 in
        docs/archive/disk/expansion-protocol.md), installed at INIT: ram-atlas $F1D6-$F22B is written by both references'
        disk ROM at INIT / H.RUNC and by none of ours. Ours: P1_BLIT (27 B, installed at INIT at $EFFE, in the per-call
        scratch) for page 1 only, a plain LDIR for the other pages.
      📏 **BOTH REFERENCES OPEN THE WINDOW ONCE PER CALL, WITH ENASLT (2026-12-12)** ([`AE_pagecase_slotw.out`](../../evidence/AE_pagecase_slotw.out);
        RDBLK / WRBLK of 1024 bytes at $1000, slot writes and BIOS-entry arrivals): the seek goes to the page-1
        registers from the ROM; then two ENASLT calls ($0024, the slot writes made from page-3 RAM: CF-3300 $DEA5,
        NMS 1200 $DEA0) put page 2 on the interface and page 1 on the RAM; both sectors' commands go to the page-2
        registers ($BFB8 / $BFF8) from page-3 code (CF-3300 $EFE0 read / $F095 write, NMS 1200 $F015 / $F013); two more
        ENASLT calls close it. One switch pair per BDOS call, around all its sectors: about 0.1 ms per ENASLT on the
        NMS 1200, 0.35 ms on the CF-3300 (expanded slot). Ours to time: our `$0024` under MSX-DOS is BR_ENASLT.
      📏 **A PARTIAL SECTOR: PAGE 1 SWITCHED WITH ENASLT A FEW TIMES PER CALL (2026-12-12)** ([`AE_pagecase_slotw2.out`](../../evidence/AE_pagecase_slotw2.out);
        RDBLK / WRBLK of 100 bytes at $1000 / $5000 / $9000): both references call ENASLT ($0024) 6-8 times per call
        whatever the DTA's page -- page 1 flipped between their ROM and the RAM (CF-3300 $FFFF 04 / 00, NMS 1200 $A8
        F7 / FF), never per byte. Ours since 45313e9d3: P1_BLIT is RAMAD1 in / LDIR / our slot back through $0024,
        one pair per call; under MSX-DOS $0024's pages 0-2 are switched in page-3 RAM (br_pnin), no BIOS bridge.
      ➡️ THE FIX is the per-sector calls, not the motor: read / write a run of consecutive sectors of a cluster in ONE
        DSKIO (straight into / out of the DTA when the transfer covers whole sectors), so the driver's own loop takes
        each next sector as it passes. Estimate: the 64 + 64 data sectors at ~22 ms instead of ~221 ms, the COPY
        about 7-9 s -- below the CF-3300's 21.8 s and near rom-2's. The FAT engine is shared with zerobas BASIC.
        Not the fix: dropping the motor at each DSKIO's end again (fast only in openMSX; the spin-up D-MOTORTIMI removed).
      📏 **STEP 3: THE TRANSFER WINDOW ON ENASLT, RUN READS (2026-12-12)** ([`AE_copy_step3.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/AE_copy_step3.out),
        [`AE_copy_step3_gaps.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/AE_copy_step3_gaps.out), [`AE_copy_dta.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/AE_copy_dta.out),
        [`AE_copy_persector.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/AE_copy_persector.out), [`AE_step3_acceptances.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/AE_step3_acceptances.out)):
        COPY reads its 32 KB with ONE RDBLK into $0100-$80FF (half the sectors in page 1, one across $8000) and writes
        it with one WRBLK from $012D. The transfer block (the byte loops, at XFER $EF95 when the sector is in pages 0-1)
        runs with page 2 on this ROM and page 1 on the RAM, opened per sector through $0024; alone it changed nothing
        (33.0 s: one DSKIO per sector still loses a revolution per sector). kr_whole then reads a run of whole sectors
        -- the rest of the cluster and every following cluster that is also next on the disk -- with one DSKIO: the 64
        data reads take 3.7 s instead of 12.5 s, COPY 24.5 s (33.8 s before, CF-3300 21.8 s), the copy's SHA-1 right.
        Left: the page-1 half still loses one revolution every third sector (the per-sector window is slower than the
        gap -- the once-per-call window would close it), and the 64 writes, one revolution each (~13 s): the same run
        treatment in WRBLK.
      🔴 **STEP 3 WROTE A GARBAGE SECTOR UNDER MSX-DOS (found 2026-12-12, fixed the same day)** ([`AE_xfer_rndhsec.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/AE_xfer_rndhsec.out)):
        the transfer block's copy at $EF95 ran over RND_HSEC ($EFEC), which every read_sector reads, under MSX-DOS too;
        the next read then wrote FAT_MBUF to the garbage "held" sector ($7EFD, the driver's 14:2). ram-map-check had
        flagged the overlap and it was cleared on a wrong argument (only BASIC's cells considered). XFER is now
        $F0C5..$F154, past every kept cell, and disk.asm refuses a block over RND_HSEC. cbios-disk-rom-3 predates the copy.
      ⏸️ **RUN WRITES PARKED (2026-12-12)** ([`wrrun_parked.patch`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/wrrun_parked.patch)): wr_run writes whole
        sectors straight from the DTA with one DSKIO per run (extending the chain as it goes). On a scratch build with FORMAT
        stubbed for room, COPY took 17.0 s with the copy byte-identical; it needs ~79 B more than the $75A5 region has, and no
        code that does not belong in the disk ROM covers that (the C-BIOS-gap candidates, ERAFNK in CALL SYSTEM and HOKVLD,
        are ~30 B and wait on C-BIOS). ⚖️ Joost: 23.5 s against the CF-3300's 21.8 s is close enough; the patch waits for bytes.
      ⚖️ Joost (2026-12-12): step 3 stays (the page-1 transfer window is not dropped to fund other work); code leaves the
        disk ROM only if it never belonged there -- the ROM stays compatible. The bytes came from cleanups instead:
        the date prompt's helpers (513d3b1), one swap-prompt text (5906fd3), the date line through INLIN (74bb79303),
        and routines moved into free pads.
      ACCEPTANCE (C-BIOS's ask): the COPY back near the rom-2 times on those three configs, the 2 s idle motor-off
        kept; on a new tag if Joost wants one.
      ✅ **CLOSED 2026-12-18** (Joost: "go ahead with closing D-COPYMOTOR"): the 32 KB COPY takes 17.8 s on the CF-3300
        with our disk ROM and 16.8 s on C-BIOS MSX1 EU, against the CF-3300's own 21.8 s (31.0 s with
        cbios-disk-rom-3 when C-BIOS reported it), the copy byte-identical, the 2 s idle motor-off kept
        ([AE_copy_close.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/AE_copy_close.out)). Run reads (step 3) and run writes
        (D-COPYRUNWRITES) did it. rom-2's 7-10 s was an emulator effect, not the target (above); Joost ruled a time
        near the CF-3300's enough. Not measured here: C-BIOS's MSX2 JP and MSX2+ EU configs (no such machine with
        this disk ROM locally) -- the disk ROM is the same, C-BIOS's takeover measures them.

