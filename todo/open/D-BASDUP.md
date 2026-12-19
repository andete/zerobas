- [ ] **D-BASDUP — BASIC statements that still run an engine beside the kernel's: FILES, KILL, NAME, SAVE / LOAD, COPY**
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
      ➡️ NEXT: slice 5, SAVE / LOAD / BSAVE / BLOAD on FMAKE / FOPEN / WRBLK / RDBLK / FCLOSE (speed is the bar).
