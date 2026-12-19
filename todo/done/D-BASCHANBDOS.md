- [x] **D-BASCHANBDOS — Disk BASIC's file channels as FCB clients of the kernel, as the CF-3300's**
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
      ✅ **SLICE 2 (2026-12-19): GET / PUT are RDBLK / WRBLK.** mdg_xfer sets the record size to LEN (RR is
        already n - 1, mdg_have), the DTA to the record, and calls k47b2_body / wrblk_body for one record; a
        refusal raises the pending disk error, else 55 (GET) / 66 (PUT). The private random-record engine is gone
        (fat_rand_get / put, frnd_calc / off / locate / update_size / pass_len, frl_*, rnd_rd / step, fill_*,
        mul_reclen: ~470 B). tests/test_rand_straddle / rand_extend / open_len tested that engine's internals;
        tests/test_blk_records.py carries their guards onto the kernel functions (each LEN's offset on the disk,
        straddling records, past 128 KB, GET at the end of a file over 64 KB). Suites: Disk BASIC acceptance
        35/35, unit 110, recbig 25/25, lof, append, asavechan, seqmix, seqwmode, copy, dosbasic,
        fat_error_disposition, boot5e10 pass.
        Times (AE_printspeed.out): PUT x100 3.64 -> 5.24 s (CF-3300 4.15 s), GET x100 21.7 s (3.3 s): the held
        sector went with the old engine; RDBLK / WRBLK read a sector per call -- filed as D-BLKSECCACHE.
      🐛 **Found on the way:** boot5e10-acceptance was red since D-WPDEL (97eaf3dc7): moving disk_crlf took
        disk_banner's terminator (the banner ran on into whatever followed). disk_crlf is back after the banner.
        And asm-warn-check was red in CI on seven unused names; fixed (fall-through names kept with allow entries).
      ✅ **RND_HSEC retired (2026-12-19):** with PUT on WRBLK nothing held a sector in FAT_MBUF any more;
        rh_check (every read_sector's first call), rh_flush and its three callers went (padend_7FC0 155 -> 158 B,
        plus a call per sector read). WRSEQ's held sector (DBUF_DIRTY, as the CF-3300's) is the only one left.
      🐛 **Slice 1a regression, fixed (2026-12-19):** geteject's printc row (PRINT# + CLOSE with the disk gone)
        raised 66 Disk full, not 70: WRBLK's fit check counted free clusters through a mount that failed, read
        "0 free" and answered A = 1. fat_count_upto's CF now means the failed mount only (fcf_count ends CF = 0),
        and WRBLK answers it A = 2, as a read failure while positioning now is too. (Open question, not
        measured: DSKF with the disk gone answers 0 here, from the same count.)
      ✅ **SLICE 3 (2026-12-19): OPEN / CLOSE are FMAKE / FOPEN / FCLOSE.** msn_open makes the file with
        bdos_create_body (output, SAVE, a new random file: an old file's chain is freed first, as FMAKE frees it)
        or opens it with fopen_fill_body (input, append, an existing random file), then RS := 1 (FOPEN clears +14
        and puts its record count in +15); CLOSE and SAVE ,A's disk-full stamp end with bdos_close. Gone:
        hcc_entry, close_size_upd, msn_made, ix_fwr_first, din_open's own copy, fs_copy.
        🐛 Fixed by it: OPEN of a device name made a disk FILE (CON, NUL, CON.TXT) where both references open the
        device: PRINT # to CON prints, NUL input is at EOF at once, nothing on the disk (evidence/AE_opendev.out,
        CF-3300 and VG-8020 + NMS 1200; dev_open answers it now).
        FCLOSE's name check (cr_chkdir) now ignores case: Disk BASIC's FCB keeps the typed name (`out.txt`; the
        open check stays case-sensitive, as measured), and the CF-3300's CLOSE of it writes the entry.
        Behaviour change, the CF-3300's: a random file only read writes no entry at CLOSE (FCLOSE's "written" bit).
        Suites: tests 111, Disk BASIC acceptance 35/35, BDOS acceptance, the disk and console probes, FORMAT,
        spec-live green.
        🐛 Regression caught by CI (namecase-acceptance, 2026-12-19): CLOSE of a file killed or renamed while open
        raised "Unprintable error" -- FCLOSE's name-check $FF with no disk code. msc_ent now clears DISKOP_ERR first
        and raises only a code the disk left; the CF-3300 closes silently there. namecase is in the local suite
        list now (it was CI-only).
      ➡️ NEXT: the other BASIC statements with an engine of their own -- see D-BASDUP.
      ✅ **DONE (2026-12-19):** D-BASDUP closed with COPY (1708e5151): the channels and every Disk BASIC file
        statement run on the kernel's FCB functions, as the CF-3300's. Times since (evidence/AE_printspeed.out,
        wall): write16k 27.23 s (CF-3300 35.41), read16k 26.64 s (26.83, D-INPUTSPEED), put100 3.63 s (8.01),
        get100 2.07 s (3.93). Room at the close 553 B.