- [x] **D-BASDUP — BASIC statements that still run an engine beside the kernel's: FILES, KILL, NAME, SAVE / LOAD, COPY**
      🎚️ TIER 2 — the disk ROM's room and one engine per job (Joost 2026-12-19: "the whole double code for bdos and
        basic in the disk rom was a good find. It makes me wonder if we do that for even more?").
      🤖 **AUTONOMOUS** — measure which kernel entries the CF-3300's Disk BASIC enters per statement, then fold
        only where it does.

      📏 **MEASURED (2026-12-19, evidence/AE_basdup.out + AE_basbdos.out; entry counts at the kernel's pins, CF-3300):**
        every Disk BASIC file statement is a client of the kernel's FCB functions:
          FILES          SFIRST + SNEXT per entry
          KILL           FDEL (nothing else: FDEL's own search)
          NAME           SFIRST, then FREN
          DSKF           GETALLOC
          SAVE / SAVE ,A / BSAVE   SFIRST, FMAKE, WRBLK (tokenised 2, BSAVE 8 at 256 B and at 4 KB), FCLOSE
          LOAD / ASCII LOAD / BLOAD  SFIRST, FOPEN, RDBLK (tokenised 3 at 10 B and at 2.8 KB), FCLOSE
          COPY           SFIRST, FMAKE, RDBLK, WRBLK, FCLOSE, SNEXT (the wildcard loop)
        Ours: KILL fat_delete, NAME hk_name / hkn_stamp, DSKF fat_count_free, FILES its own lister, SAVE / LOAD
        fat_io_* and direct reads, COPY its own loop -- engines beside the kernel's.
      📋 **SLICES, smallest risk first:** (1) KILL -> FDEL (the open check stays before it); (2) NAME -> FREN;
        (3) DSKF -> GETALLOC; (4) FILES -> SFIRST / SNEXT (meets D-DIRSNEXT); (5) SAVE / LOAD / BSAVE / BLOAD ->
        FMAKE / FOPEN / WRBLK / RDBLK / FCLOSE; (6) COPY. Each: the suites, the room before and after.
      ⚠️ Speed is the bar where it applies: LOAD's direct full-sector reads are fast; an RDBLK LOAD must still
        match the CF-3300's time (D-BLOADSPEED, D-INPUTSPEED). The CF-3300's few RDBLK calls per LOAD say it reads
        in large blocks, not per sector.
      ✅ **SLICE 1 (2026-12-19): KILL and COPY's old-destination removal are FDEL.** fat_delete gone (the chain freer
        stays in basic/fat-delete-body.inc for FDEL and FMAKE). KILL keeps its own mount first: FDEL answers a failed
        mount as no match, and KILL must say Disk offline. Room 510 -> 547 B. Suites green (25), tests 111.
      ✅ **SLICE 2 (2026-12-19): NAME is a lookup, then FREN.** FREN's FCB is built on the stack (no new RAM): +1
        the old name, +17 the new, both upper case. hkn_stamp and new_taken gone. Room 547 -> 548 B only: the
        stack FCB and the answer mapping cost what the private stamp saved; the gain is one rename engine, with
        FREN's wildcard rule. S15_wildnames (NAME with `?` / `*`) SAME as the CF-3300; namewp 68 on all four.
        tests/test_hk_auto_name.py now runs NAME on a BASIC-like stack ($D000): the harness default ($F380) let
        the frames overwrite the mount's cells at $F340-$F355.
      ✅ **SLICE 3 (2026-12-19): DSKF is GETALLOC.** hk_dskf stores getalloc_body's HL; fat_count_free and
        fcf_zero gone (they already shared fcf_count). Room 548 -> 562 B. Suites green (25), tests 111,
        kwt3_dskfchk (drive boundary) and dskib_probe (B: prompt, DSKF on B:) same as the CF-3300.
      ✅ **SLICE 4 (2026-12-19): FILES is SFIRST / SNEXT.** The search FCB is DISK_FCB (all `?` for a bare FILES),
        the DTA 33 B on the stack, DOS_DTAPTR put back. 🐛 Fixed by it: FILES "CON" / "NUL.TXT" / "PRN" said
        File not found; both references list the device (evidence/AE_filesdev.out; measured first). SNEXT now fills
        a non-page-1 DTA in place and keeps the held root sector (D-DIRSNEXT's design): FILES still reads each root
        sector once (dirtag / closedir probes). Room 562 -> 541 B: the frame and the DTA juggling cost 21 B more
        than the old private walk (a first cut cost 42; the parse's name block as the FCB halved it). Moved for
        room: hkk_open_check to kernel-chanout, login_body to driver.asm. Suites green (26), tests 111 (test_attrhid
        now calls attr_hl), the FILES probes and S15 the same.
      ✅ **SLICE 5a (2026-12-19): LOAD and BLOAD read with RDBLK.** 📏 First measured (evidence/AE_loadregs.out,
        the CF-3300's kernel calls with their registers): tokenised LOAD = the channel's 256-byte read-ahead, RDBLK 1
        (the marker), then ONE RDBLK of the rest straight into TXTTAB; BLOAD = seven 1-byte RDBLKs (the header), then
        ONE RDBLK of the length straight to the start address; BLOAD ,S = one RDBLK into the free RAM ($8003 =
        VARTAB there), then to VRAM; ASCII LOAD = 256-byte RDBLKs through the channel (ours already).
        Ours now: ms_binl = rr := 1, one RDBLK of size - 1 into TXTTAB; bld_go = the header from the record the open
        read ahead, rr := 7, one RDBLK to the start; ,S = RDBLKs of ram_room's size (the free RAM above STREND, now
        shared with FORMAT's dialogue) copied by LDIRVM. The per-byte FAT stream (basic/fatio-body.inc:
        fat_io_find / fat_io_getbyte, FREAD_*), hdl_direct and bld_mark are gone. RDBLK's kr_whole reads whole
        sectors in place, several to a DSKIO call. Room 529 -> 580 B.
        ⏱️ evidence/AE_loadspeed.out (first FDC command to last): BLOAD 4 KB 0.94 s = the CF-3300's 0.94 s (was 2.54
        s against 1.08, D-BLOADSPEED); BLOAD ,S 1.00 s (CF 1.21); LOAD 3.5 KB 0.97 s (CF 1.18 - 1.38).
      ✅ **SLICE 5b (2026-12-19): SAVE and BSAVE write with WRBLK.** SAVE: the $FF through the record in one WRBLK
        (wr_head), then ONE WRBLK of the text from TXTTAB (the CF-3300's 2). BSAVE: marker and header in one WRBLK,
        then ONE WRBLK of the RAM from the start (the CF-3300 writes the header a byte at a time: 8); ,S shares
        BLOAD ,S's loop (bld_vram): LDIRMV into ram_room's buffer, then one WRBLK a pass. The per-byte ,S loop is
        gone. Closes D-DISKFULLSTAMP on the way: the full disk's file is now the CF-3300's in all four faces
        (evidence/AE_diskfullstamp.out; BSAVE's $1A waits in the emptied record and dwr_fail writes what it holds).
        Room 580 -> 518 B (mpd_div and the CALL handler moved to regions with room).
        ⏱️ evidence/AE_savespeed.out (VRAM marker; the CF-3300 runs VERIFY on): BSAVE 4 KB 2.26 s (CF 4.23); BSAVE ,S
        1.79 s (CF 4.00; ours per-byte before: 3.19); SAVE 3.5 KB 1.80 s (CF 3.60).
      ✅ **SLICE 6 (2026-12-19): COPY is SFIRST / FOPEN / FMAKE / RDBLK / WRBLK / FCLOSE / SNEXT.** 📏 First measured
        (evidence/AE_copyregs.out, the CF-3300's calls with registers): the SFIRST DTA opened in place as the source's
        FCB, FMAKE of the destination (no FDEL), RDBLK of $597C (STREND to 536 B under STKTOP) and WRBLK of what was
        read per pass until RDBLK gives 0, the source's +20..23 into the destination's FCB, FCLOSE, SNEXT. 30 KB:
        two passes, byte-exact. Ours: hkc_body, one SFIRST / SNEXT walk (the old hkc_resolve's live-walk semantics
        fall out of SNEXT), the FCBs in a 77-byte stack frame; the swap selects where the old engine had them (the
        CF-3300's 4 / 6 prompts). The sector engine (hkc_chunk, the FWR_* stepping, hkc_resolve, wr_reset, frs_to,
        srch_top) is gone. Found on the way: (1) a device name is a device now, as the CF-3300 (COPY to CON prints,
        from NUL makes an empty file; ours made a disk file named CON and said 53 for NUL: evidence/AE_copydev.out);
        (2) a swap wrote $F33F before the held sector and the FAT: cur_set writes first (a two-disk two-pass copy lost
        80 bytes in the probe's model, evidence/AE_copyab2_twodisks.out). Room 518 -> 613 B.
        ⏱️ evidence/AE_copyspeed.out: COPY 4 KB 1.98 s (CF 4.59); 30 KB 6.80 s (CF 14.20).
      ✅ **DONE (2026-12-19):** every Disk BASIC file statement runs on the kernel's FCB functions, as the
        CF-3300's. Room 510 (before slice 1) -> 613 B.
