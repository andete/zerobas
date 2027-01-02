- [x] **WRITING A FILE ON A WRITE-PROTECTED DISK: ZEROBAS RAISES THE DISK ERROR FOUR TIMES WHERE THE CF-3300 RAISES IT
      TWICE -- AT WRSEQ TOO, AND TWICE AT FCLOSE (D-WPFILE, found 2026-12-02 by D-DISKCONTRACT gap 2's BDOSXW).**
      🎚️ TIER 3 — common errors: a write-protected disk is the everyday disk error; under COMMAND.COM each handler
      call is one "Write protect error ... Abort, Retry, Ignore?" for the user to answer.
      🤖 **AUTONOMOUS** — black box against the CF-3300; the gated row is in place (pinned).
      📏 New exerciser BDOSXW (probes/disk/bdosxw.asm, build_bdosxw_disk.py; `bdos-acceptance` row BDOSXW): on a
      write-protected disk, FOPEN a file the disk holds (WPFILE.DAT, 1024 B), WRSEQ 128 B, WRBLK 512 B (record size 1),
      FCLOSE; the program's own DISKVE handler records its entry registers and the BDOS function in progress, and
      answers Ignore ([`AE_g2_xw_bytes2.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_g2_xw_bytes2.out)):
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
      [`wpfile_steps.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/wpfile_steps.py) -> [`AE_wpfile_steps.out`](../../evidence/AE_wpfile_steps.out), handler calls by the BDOS function in progress:
        FCLOSE alone (nothing written)   CF-3300 none                 zerobas none
        WRSEQ + FCLOSE                   CF-3300 FCLOSE x2            zerobas WRSEQ, FCLOSE x2
        WRBLK + FCLOSE                   CF-3300 WRBLK, FCLOSE        zerobas WRBLK, FCLOSE x2
      So TWO differences: (a) the CF-3300's WRSEQ only dirties its sector buffer -- FCLOSE writes it (the data,
      then the entry: 2) -- where ours writes through at WRSEQ; (b) after a WRBLK (written through on both, nothing
      left dirty) the CF-3300's FCLOSE writes ONE sector, ours TWO. [`wpfile_fdc.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/wpfile_fdc.py) (a write watchpoint on
      the WD2793 command register, each command with the program's `curfn`; [`AE_wpfile_fdc.out`](../../evidence/AE_wpfile_fdc.out),
      [`AE_wpfile_fdc_rw.out`](../../evidence/AE_wpfile_fdc_rw.out)): ours' FCLOSE writes the SAME sector twice, on a WRITABLE disk too -- it is not an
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
      💰 **(b) PRICED, NOT BUILT (2026-12-02): it needs ~3-4 B the disk ROM does not have.** The fix shape: split
        fat_dir_update (basic/fat-prim-body.inc -- assembled into disk.rom ONLY now; sub.rom's copy went 2026-10-19) into
        `fat_dir_patch` (no write; it can end `jp copy4`, LDIR keeps Cy) and the write tail `fdu_write` (fdir_wrback,
        then img_flush); cr_copy2 -> `jp fat_dir_patch`, close_read's `call fdir_wrback` -> `call fdu_write` (0 B
        there). Cost: `call fat_dir_patch / ret c` = +4 B in the region before the $75A5 pin, whose pad is 0 B;
        fat_dir_update $6B99, cr_chkdir $72FE and close_read $580E all sit in pads of 0 B. jp -> jr, measured with REAL
        rebuilds: ONE in reach in that region (fat-prim-body.inc line 221, `jp nc, fm_keep`), none in kernel.asm's part.
        ➡️ Needs a carve of ~3 B more in the $607B..$75A5 region first (D-DISKCARVE's kind of work, tier 2 -- above
        this item). 🔴 APPARATUS LESSON on the way: a trial loop that rewrites a source and runs `make` in the same
        second gets a STALE ROM and "builds" -- make compares mtimes; two "compatible" lists (7 and 2 conversions) were
        that. Delete the target before each trial build.
      ✅ **(b) FIXED 2026-12-02 -- FCLOSE writes the entry ONCE.** The room: D-DISKCARVE moved dskio_ext (14 B, the
        $4010 entry's wrapper, entered only by init.asm's absolute `jp`) from in front of the $75A5 pin into the empty
        pad before $4FB8 (`padwatch.py` first: nothing enters $4FA7..$4FB7, the $4775 control fires 185x --
        [`AE_dc_padwatch.out`](../../evidence/AE_dc_padwatch.out)). Then the split as priced: fat_dir_update = `call fat_dir_patch` / fdu_write;
        cr_copy2 -> `jp fat_dir_patch`; close_read -> `call fdu_write`. 🔮 per variant: WRBLK + FCLOSE matches,
        WRSEQ + FCLOSE and the four-call run still one over: HIT, all three ([`AE_wpfile_steps_after.out`](../../evidence/AE_wpfile_steps_after.out)).
        Green: bdos-acceptance 34/34, dosdate, dossession 25/25, diskbasic 35/35, unit-test
        (evidence/AE_wpfb_*.out). BDOSXW's pins 17 -> 10 ([`AE_wpfb_xw_bytes.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_wpfb_xw_bytes.out)): what is left is (a), WRSEQ's write-through.
        ➡️ (a) next: what the CF-3300 does on a sector CHANGE between WRSEQs (and with Retry) before designing a
        write-back buffer.
      📏 **(a) THE CF-3300's RULE, MEASURED (2026-12-02).** BDOSXW gained `--wrseq-n` (record 1 is N WRSEQs;
        wpfile_steps.py@75c35e018 takes STEPS:N): WRSEQ x N, then FCLOSE, write-protected, Ignore --
        N = 2 and 4: the CF-3300's handler calls FCLOSE, FCLOSE (2) ([`AE_wpfile_wrseqn.out`](../../evidence/AE_wpfile_wrseqn.out));
        N = 5 (the 5th record crosses into the file's 2nd sector): WRSEQ, FCLOSE, FCLOSE (3)
        ([`AE_wpfile_wrseq5_stock.out`](../../evidence/AE_wpfile_wrseq5_stock.out), the stock alone -- ours, writing through, makes 6 calls and trips the program's
        hang guard, as predicted). 🔮 "the dirty sector goes out when the writes LEAVE it": HIT. So the CF-3300: WRSEQ
        fills a buffered sector; moving to another sector writes the dirty one (its error surfaces at THAT WRSEQ);
        FCLOSE writes a dirty one, then the entry. Ours writes every record through.
        🏗️ **RULED (Joost 2026-12-02): "Match the CF-3300"** -- build the write-back sector as the CF-3300 has it,
        losing an unclosed file's last sector included: measure the remaining flush points first, carve the ROM room,
        then implement. (Asked 2026-12-02:) a write-back sector for WRSEQ changes what
        a program that never closes keeps (the CF-3300 loses its last sector; ours keeps it), needs ROM room the disk
        ROM does not have (16 B usable), and flush points beyond FCLOSE (a read of the same file, another file, a disk
        swap, DSKIO direct, MSX-DOS's warm boot) that each need measuring.
      📏 **(a)'s FLUSH POINTS, MEASURED (2026-12-02)** -- BDOSXW's record 2 is now any BDOS call (`--op2 FN[:DE[:HL]]`;
        wpfile_steps.py@75c35e018 STEPS:N:OP2). WRSEQ x 1, then X, then FCLOSE, protected, Ignore -- does the CF-3300 write its
        dirty sector AT X? ([`AE_wpfile_flushpts.out`](../../evidence/AE_wpfile_flushpts.out)):
          RDSEQ, the same file                  no  (FCLOSE, FCLOSE)          🔮 no: HIT
          FOPEN another file (COMMAND.COM)      no                            🔮 yes: MISS
          SFIRST                                no                            🔮 yes: MISS
          RDABS sector 0                        no                            🔮 yes: MISS
          DSKRST ($0D)                          YES (DSKRST, then FCLOSE's entry write alone)   🔮 yes: HIT
        So the CF-3300's file sector is a buffer of its OWN: directory work and absolute reads do not disturb it; only
        leaving the sector, DSKRST and FCLOSE write it. For us: the dirty sector must survive every other user of
        our sector buffers (FAT_DBUF / FAT_MBUF / SECTOR_BUF are shared), and DSKRST must flush it.
        NOT measured yet: two files written in turn (one buffer or one per file?); RDABS of the DIRTY sector itself
        (the disk's old bytes, or the buffer's?); MSX-DOS's warm boot with the file unclosed (ruled: lost, as the
        CF-3300 -- confirm it is lost). BDOSXW's data moved past its $0500 pin (wrpat, op2..fcb2); its pins follow
        regs ($02AC).
      📏 **THE LAST TWO, MEASURED (2026-12-02).** (1) RDABS of the DIRTY sector itself (WPFILE.DAT's sector 686): the
        CF-3300 returns the DISK's bytes (05 0C 13 ..), not the buffered WRSEQ record -- RDABS bypasses the buffer
        ([`AE_wpfile_rdabsdirty.out`](../../evidence/AE_wpfile_rdabsdirty.out)). (2) Two files in turn (BDOSXW `--op2pre 1`: FOPEN COMMAND.COM, then
        WRSEQ to it as record 2): the CF-3300's handler calls WRSEQ, FCLOSE, FCLOSE -- the 2nd file's WRSEQ writes the
        1st file's dirty sector (ONE data buffer for all files), and FCLOSE of the 1st file writes whatever is dirty
        (the 2nd file's sector), then its entry ([`AE_wpfile_twofiles.out`](../../evidence/AE_wpfile_twofiles.out)). 🔮 one shared buffer: HIT; FCLOSE 1 call:
        MISS (it is 2).
        **THE CF-3300's RULE, WHOLE:** one data-sector buffer for all files; WRSEQ dirties it; it is written when a
        WRSEQ moves to another sector (any file's), at any FCLOSE, at DSKRST, and by WRBLK (which then leaves it
        clean); FOPEN / SFIRST / RDSEQ / RDABS leave it dirty, and RDABS reads the disk, not the buffer.
        🔧 **BUILD NOTES (our side, read 2026-12-02):** FAT_DBUF = SECTOR_BUF $ED95 (the CF-3300's B6), FAT_MBUF = WBUF
        $EB95 (B4) -- the CF-3300 has a THIRD at $EF95. SECTOR_BUF is NOT data-only here: cr_chkdir reads the
        directory sector into it (rs_dbuf) and img_flush reads each FAT copy back into it. So a dirty sector there
        would be clobbered by work the CF-3300 does without writing it: audit every SECTOR_BUF / FAT_DBUF user first,
        and look at $EF95 (what ours keeps there) as the dedicated data buffer. Needs RAM cells (dirty + sector) ->
        the RAM map and a FULL gate; ROM room (16 B usable today).
      🔍 **THE SECTOR_BUF AUDIT (2026-12-02, a read-only agent over disk/*.asm + basic/fat-prim-body.inc + pageenv.asm).**
        SECTOR_BUF ($ED95, = FAT_DBUF / FSECTOR_BUF) is NOT a data-only buffer. Besides file data it takes: the
        mount's FAT / boot sector (fat_geom_read, disk/kernel.asm@f523f45:276-289, on every fat_mount the 2 s skip misses --
        FOPEN, SFIRST/SNEXT, FMAKE, FSIZE, FREN, FDEL, GETALLOC, RDRND/WRRND, and via mnt_if RDBLK / RDSEQ / WRBLK /
        WRSEQ / FCLOSE); directory sectors (fat_find ff_secloop, dirscan_match, fr_entry, fren_wild, fdel_relocate,
        cr_chkdir); SFIRST's DTA scratch (dsm_p1_pre); the FAT read-back verify (img_wr from img_flush: FCLOSE,
        DSKRST, every random call's end, FDEL, the img_inval callers); RDABS's page-1 bounce (driver.asm `dskio_next`);
        BASENT's trampoline (bb_mark). Cache assumptions on it: DBUF_TAG (srd_load), WRBLK's delta-0 sector, WRRND's
        patched sector, fr_entry's FAT_DIRSEC skip, dpb_boot_b, hdl_direct (BASIC); DRVTBL+7 PUBLISHES $ED95 to outside
        code (init.asm `drvtbl_tmpl`). The FCLOSE order matters: cr_chkdir reads the directory into it BEFORE fdu_write.
        So two designs: (1) the dirty sector stays in SECTOR_BUF -- every non-data user above moves to FAT_MBUF or
        flushes first: ~15 routines, ROM the disk ROM does not have (16 B usable); (2) a DEDICATED 512 B buffer at
        the CF-3300's third span $EF95..$F194 -- small code, but our cells live there ($EFA7.. FCH_RECLENS, GP_RECNO
        $EFCB, the B5 cells, $EFEC.. RND_HSEC, P1_BLIT $EFFE ..) under the 2026-12-01 layout ("zerobas keeps no
        buffer there", Plan Q3 "re-home it for now") -- a RAM-layout move. ⛔ Asked Joost which (2026-12-02).
        🏗️ **Joost 2026-12-02: "Investigate what reference does"** -- measure the CF-3300's own buffer use first
        (black box: its buffers $EB95 / $ED95 / $EF95 are work-area RAM, readable): which buffer holds the dirty WRSEQ
        sector, and where FOPEN / SFIRST / RDABS / the mount put their sectors.
      📏 **WHAT THE REFERENCE DOES (2026-12-02, as Joost asked):** [`wpfile_bufs.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/wpfile_bufs.py) -> [`AE_wpfile_bufs.out`](../../evidence/AE_wpfile_bufs.out) --
        BDOSXW on a writable disk, no FCLOSE, the span $EB95..$F194 read at the anchor and each 512 B buffer
        classified (work-area RAM; CLEAN-ROOM: a buffer that is not a recognisable sector is reported as "other", no
        bytes -- a span may hold the reference's RAM-resident code):
          the CF-3300  $EB95 = the DIRECTORY sector, in every scenario (FOPEN's, then COMMAND.COM's / SFIRST's);
                       $ED95 = the FILE DATA: WRSEQ's record there, and it STAYS through FOPEN of another file,
                       SFIRST, RDABS sector 0 and RDSEQ; $EF95 = never a sector in any scenario.
          zerobas      $ED95 takes BOTH: the directory sector after FOPEN / SFIRST (the WRSEQ record is gone),
                       file data after WRSEQ; $EB95 untouched in these flows.
        So the CF-3300 keeps $ED95 data-only and reads directories into $EB95 -- design (1) of the audit, done its
        way: our directory reads (and the mount's sector, the FAT read-back, the other non-data users the audit lists)
        move to FAT_MBUF $EB95; $ED95 becomes the write-back data buffer; $EF95 is not needed (our cells there stay).
        ➡️ NEXT: the move, user by user, each measured against the CF-3300 with this probe; ROM room first.
      🗺️ **(a)'s PLAN, step by step (2026-12-02; each step its own commit, ours re-measured with wpfile_bufs.py@75c35e018):**
        S1. DIRECTORY reads -> FAT_MBUF ($EB95), the CF-3300's place: fat_find (fat-prim-body ff_secloop / ff_found's
            slot_rec base), fcb_dirloc (kernel `ld de, SECTOR_BUF`), FOPEN's entry reads, fr_entry / fren_wild (FREN),
            fdel_relocate's write (wr_sbuf -> an MBUF write), dirscan_match + dsm_p1_pre's scratch halves (SFIRST /
            SNEXT), cr_chkdir (FCLOSE); BASIC's NAME (hkn_stamp), COPY (hkm_sec), LOAD (hd_rest / hd_last), FILES.
            Mostly byte-neutral swaps (rs_dbuf -> rs_mbuf, FAT_DBUF -> FAT_MBUF). 🔮 ours' $EB95 = DIR after FOPEN /
            SFIRST, $ED95 keeps WRSEQ's record (still written through). Watch: MBUF is also D-PUTCACHE's held PUT
            sector (RND_HSEC, flushed by read_sector's rh_check before any other read) and fat_dir_patch's sector.
        S2. The MOUNT's sectors (fat_geom_read, fat_mount's BPB reads, fat_media, dpb_fill) -> FAT_MBUF.
        S3. RDABS's page-1 bounce (driver.asm dskio_next) -> FAT_MBUF (DSKI$ already uses WBUF = MBUF).
        S4. The WRITE-BACK itself: a dirty flag + its sector; WRSEQ marks instead of writing; written when a WRSEQ moves
            to another sector, at FCLOSE (before cr_chkdir), DSKRST, WRBLK, and by read_sector before it loads
            another sector into SECTOR_BUF (the rh_check pattern) -- and before img_flush's read-back, which keeps
            SECTOR_BUF. RAM cells -> the RAM map + FULL. ROM room: carve first (16 B usable today).
        S5. BDOSXW's pins drop to 0; re-run wpfile_steps / flushpts / twofiles: all as the CF-3300.
      ✅ **S1 DONE (2026-12-02): the DOS directory reads go to FAT_MBUF ($EB95).** fat_find (ff_secloop, ff_found's
        slot_rec base), fcb_dirloc, fr_entry, fren_wild's write, fdel_relocate's write (fws_mbuf), dirscan_match and
        dsm_p1_pre's scratch halves (SFIRST / SNEXT), cr_chkdir -- byte-neutral swaps (16 B usable still). The BASIC-side
        readers that do their OWN directory reads (NAME's hkn_stamp, COPY's hkm_sec, FILES, LOAD's hd_*) stay on
        FAT_DBUF for now. 🔮 ours' buffers read as the CF-3300's in all 7 wpfile_bufs scenarios: HIT
        ([`AE_wpfile_bufs_s1.out`](../../evidence/AE_wpfile_bufs_s1.out)). Green: unit-test (108; tests/test_loadrun.py counted a read not into FAT_DBUF as a
        data sector "in place" -- the directory read is now one: it excludes FAT_MBUF), bdos / bdos-cfhost /
        bdos-nobasic 34/34, dossession 25/25, dosmode 6/6, diskbasic 35/35, fat-error (evidence/AE_s1_*.out).
        ➡️ S2 next: the mount's sectors.
      ✅ **S2 DONE (2026-12-02): the mount's sectors go to FAT_MBUF.** fat_geom_read reads through `rd_mbuf` (the old
        rd_dbuf tail, retargeted; its data-buffer callers -- dout_secread, NAME's hkn_stamp, COPY's hkm_sec, FILES --
        call rs_dbuf directly, the same 3 B), fat_media / the BPB synthesis, fat_mount's 8 BPB reads and dpb_fill's 4
        all read FAT_MBUF. Byte-neutral (16 B usable). tests/test_getdpb.py staged its boot sector in SECTOR_BUF: now
        FAT_MBUF. 🔮 ours' buffers unchanged from S1 in the 7 scenarios: HIT ([`AE_wpfile_bufs_s2.out`](../../evidence/AE_wpfile_bufs_s2.out)). Green:
        unit-test 108, bdos x3 hosts, dossession, dosmode, diskbasic, fat-error, bootkeys, diskguard (12 SAME + the 2
        KNOWN D-CARTCLAIM rows) -- evidence/AE_s2_*.out. ➡️ S3: RDABS's page-1 bounce.
      ✅ **S3 DONE (2026-12-02): DSKIO's page-1 bounce reads through FAT_MBUF.** dskio_next (driver.asm): a read
        whose destination is in $4000-$7FFF lands in $EB95, then P1_BLIT copies it -- not in $ED95, where a WRSEQ's
        dirty sector will wait. Byte-neutral. (Where the CF-3300 bounces a page-1 RDABS is not measured; DSKI$ already
        reads to $EB95 = WBUF.) 🔮 green: HIT -- unit-test, p1dta / p1multi / p1vec, bdos 34/34, dossession 25/25
        (evidence/AE_wps3_*.out). ➡️ S4: the write-back itself (ROM room and RAM cells first).
      🧩 **S4 DESIGN (2026-12-02, read from the code; not built):**
        STATE: DBUF_DIRTY, a word = the dirty data sector, 0 = clean (a data sector is never sector 0) -- at $EFEE
          ($EFEE-$EFEF free since FAT_DEFER / FAT_WSEC were deleted, disk/equates.inc); zeroed at INIT.
        WRSEQ (kernel bdos_seqwrite_body's `call fat_flush_data_sector`): the same pad + allocation, but at
          ffds_haveclus record DE in DBUF_DIRTY (and `inc FWR_SECIDX`) instead of writing. A record that STARTS a
          new sector (no bsw_mid read) writes the old dirty one first -- the CF-3300's N = 5 call.
        read_sector into FAT_DBUF (the rh_check pattern): the target IS the dirty sector -> serve the buffer (no
          DSKIO); another sector -> write the dirty one first. Covers RDSEQ (srd_load, if it goes through
          read_sector -- check), RDBLK / RDRND (fat_read_file_sector), WRBLK's read (wroe_read), bsw_mid.
        FLUSH at: FCLOSE (close_read's head, before cr_chkdir); DSKRST (bb_dskrst / dskrst_fl); img_flush before its
          read-back into SECTOR_BUF; the drive-B swap prompt (dsl_prompt -- never A's sector onto B's disk).
        wr_sbuf (WRBLK / WRRND write the buffer): writing the dirty sector clears DBUF_DIRTY (the CF-3300: WRSEQ +
          WRBLK on one sector = ONE call, at WRBLK).
        CLEAR without writing: BASENT's trampoline (bb_mark) overwrites the buffer -- the unclosed file's sector is
          lost there, as ruled. BASIC's own writers into FAT_DBUF (dout_write's channel records) -- flush first.
        COST: ~70 B against 16 usable -> a carve of ~55 B first (D-DISKCARVE's tools: dupspan_disk, jp -> jr with
          REAL rebuilds, moves into pads padwatch shows nobody enters). RAM: a new cell in the map -> FULL gate.
        TESTS: BDOSXW's 10 pins must go to 0; wpfile_steps / flushpts / twofiles / wrseqn all as the CF-3300; a
          WRITABLE-disk regression: every bdos-acceptance row, dossession, COPY, BASIC's OPEN / PRINT# / CLOSE.
      💰 **S4 SIZED (2026-12-02, written out, not built): ~100 B.** dbuf_flush ~19; read_sector's same-buffer hook ~30
        (NOT rh_check reused: rh_check writes its held PUT sector before ANY read, but WRSEQ's must survive the
        directory reads into $EB95 -- the CF-3300 writes nothing at FOPEN / SFIRST; widening rh_check would also
        change BASIC PUT / GET, which is measured and relied on); WRSEQ's deferral + the flush before a record that
        starts a new sector ~20; the flush / clear points ~33. Against 16 B usable: a carve of ~85 B. Not from the
        main ROM's pads (the disk ROM runs on C-BIOS without zerobas's main ROM), not the sub ROM (full). Disk-ROM
        candidates ([`AE_wps4_ngram.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_wps4_ngram.out), today's ROM): the largest repeated span saves ~12 B; several are FDC byte
        loops (fwd_byte / fdc_rd_byte, fwd_blk / fdc_rd_blk) -- a shared jump must stay OUTSIDE the timed loop.
        Disk corpus after S1-S3: tally as before but frayeng2 (the known flip) back to BOTH-RUN
        ([`AE_wps123_diskcorpus.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_wps123_diskcorpus.out)).
        🏗️ **RULED (Joost 2026-12-02): "Carve and build S4 now"** -- asked with the ~100 B / ~85 B-carve figure and
        that the same room serves later tier-1 disk-ROM fixes; go ahead: carve, then build the write-back.
      🔨 **S4 piece 1 (2026-12-02): DBUF_DIRTY ($EFEE, word) declared and zeroed at INIT** (rh_init, +3 B in the
        $4EDE region's 9 B pad). Nothing sets it yet. RAM map + docs/ram-map.md regenerated; the RAM atlas re-measured
        (exactly $EFEE-$EFEF newly written, by INIT, in both scenarios).
        📐 ROOM, re-counted: `check_disk_walls.py` reports only 0x00 runs >= 16 B ("16 B usable"), but every pin pad
        is free space (the standing ROM-space ruling) and padwatch showed none entered but $4775: ~260 B in pads of
        1..16 B (the $7F80-$7FBF FDC window excluded). dbuf_chk (~34 B) and dbuf_flush (~25 B) exceed every single
        pad: they need either a contiguous block freed by relocating an existing routine across pads, or chunks
        chained with `jp` (3 B a link). ➡️ NEXT: pick that, then dbuf_flush + the read_sector hook (through
        rh_check's `call` -- the $44F4 region has 9 B), WRSEQ's deferral, the flush / clear points.
      🔨 **S4 CARVE, IN THE WORKING TREE (2026-12-02, not yet tested -- the emulator was busy):** evidence/wps4_mover.py@75c35e018
        (one move at a time, a REAL rebuild after each, undo on failure; refuses any block with a jr / djnz) moved
        fcb_setrec -> $4462, p1_patch -> $77B8, dta_put_cnt -> $43A4, dpb_mnt -> $50D5, bb_term -> $47D1, op_lfiles ->
        $461D, hr_rdmain -> $46E6, verify_body -> $553C: the pad before $75A5 is **88 B contiguous** (was 7)
        ([`AE_wps4_moves.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_wps4_moves.out)). Undone (did not fit): sltwrk_pub, seldsk_set, hk_format_gate, sv_load_error.
        movescout.py@75c35e018 accepts a block ENDING in `jr` (auto_find's `jr hk_srcfind` went out of reach) -- the mover refuses.
        🧮 **S4's code, written out with its byte budget (read from the sites):**
          dbuf_chk (32 B) -- `call` at rh_check's head (+3 in the $44F4 pad's 9 B): HL = FAT_DBUF only; DBUF_DIRTY = DE
            -> a HIT: drop rh_check's and read_sector's returns, A = 0, ret; another -> dbuf_flush, go on.
          dbuf_flush (25 B) -- DE / HL kept: DBUF_DIRTY -> 0 first, then write FAT_DBUF to it (a failure is dropped: the
            read / close goes on, as after Ignore).
          WRSEQ (bdos_seqwrite_body, $7F7C region, 2 B pad): `call dta_rec` -> `call dta_rec_w` (16 B: HL kept; BUFLEN 0
            = a record starting a new sector -> dbuf_flush; dbt_clr; jp dta_rec); `call fat_flush_data_sector` ->
            `call wrseq_flush` (23 B: DBUF_DIRTY := $FFFF "defer", call it, a $FFFF left over (an early failure) -> 0).
          fat_flush_data_sector's write (ffds_haveclus, +18 B): DBUF_DIRTY = $FFFF -> store DE in DBUF_DIRTY AND
            DBUF_TAG (the buffer holds that sector now), skip the write, `inc FWR_SECIDX` as after a write.
          srd_load (RDSEQ): `call read_sector_nh` -> `call read_sector` (0 B) so the hook sees it; its DBUF_TAG stays.
          FCLOSE: close_read's `call cr_chkdir` -> `call cr_chkdir_f` (6 B: dbuf_flush, jp cr_chkdir) -- fits $4558 (6).
          wr_sbuf -> `jp wr_sbuf2` (17 B: DE = DBUF_DIRTY -> clear it -- WRBLK's write covers it; then the write).
          bb_mark (BASENT) `call dbuf_drop` (+3, $5FE5 pad 4; dbuf_drop 9 B, HL kept -- fits $55FF (10)).
          +3 each in the $75A5 region: dsl_prompt (after `push af`), img_flush (after its clean test), bb_dskrst,
            dskrst_fl. RAM: DBUF_DIRTY only (piece 1).
          TOTAL ~158 B: 88 contiguous + the call targets placed in other pads (cr_chkdir_f, dbuf_drop) -- still ~55 B
          short: more moves out of the $75A5 region (movescout's list has 30+ more), or one more large one.
        ⚠️ Known not covered: BASIC's dout_write puts channel records in FAT_DBUF without a read (a BDOS WRSEQ called
          from a BASIC program, then PRINT#) -- note, measure later.
      🔨 **S4 BUILT IN THE WORKING TREE (2026-12-02; unit-test 108 green, emulator suites pending):** the hook sits at
        read_sector_nh, not rh_check -- fat_read_file_sector (RDBLK / RDRND / WRBLK's read) and srd_load (RDSEQ) call
        read_sector_nh directly, past rh_check; so every read passes it and a HIT drops one return. Exact sizes
        (assembled alone): dbuf_chk 25, dbuf_flush 25, the ffds hold 18, wrseq_flush 19 (Cy = 1 only comes from before
        the hold point, so `ret nc`, else clear + `jp dbt_clr`, which keeps the flags), +3 read hook, +3 img_flush:
        in the $75A5 region, 6 B left. dta_rec_w (13) before $55DB, dbuf_drop (9) before $55FF, cr_chkdir_f (6)
        before $4558, wr_sbuf +6 in its own pad ($4FB8), bb_mark +3 ($5FE5). The tag rule: a held sector sets
        DBUF_TAG too (srd_load serves RDSEQ of it from the buffer); a failed hold clears the tag.
        🔮 PREDICTIONS for the emulator runs: wpfile_steps / wrseqn / flushpts / twofiles -- ours' handler calls the
        CF-3300's in every variant; BDOSXW 0 diffs with its 10 pins removed; bdos x3, dossession, dosdate, diskbasic,
        p1*, fat-error green; the disk corpus unchanged.
      ✅ **(a) FIXED 2026-12-02 -- WRSEQ holds its sector, as the CF-3300. D-WPFILE CLOSED.** 🔮 "every handler call
        the CF-3300's": HIT in all 13 variants -- the four step variants, WRSEQ x 2 / 4 / 5, the five flush points,
        two files in turn ([`AE_wps4v_steps.out`](../../evidence/AE_wps4v_steps.out); the N = 5 run reads on ours now: no longer 6 calls). BDOSXW's last
        10 pins REMOVED: 0-byte-diff unexcused on all three hosts. Writable-disk regression green: bdos / bdos-cfhost /
        bdos-nobasic 34/34, dossession, dosdate, diskbasic, p1dta / p1multi / p1vec, fat-error, nobasic, unit-test 108
        (evidence/AE_wps4v_*.out, AE_wps4b_unit-test.out). Docs: docs/bdos/RECORDS.md's summary states the rule; the
        D-WPFILE rows left FILES.md and RECORDS.md. Not covered (noted above): a BDOS WRSEQ from a BASIC program
        followed by PRINT# (dout_write fills FAT_DBUF without a read).
