- [x] **D-BLKSECCACHE — RDBLK / WRBLK keep the last sector, as the CF-3300: GET and PUT at its speed**
      🎚️ TIER 3 — speed (the charter's "incl. speed"); Disk BASIC's GET / PUT and MSX-DOS programs alike.
      🤖 **AUTONOMOUS** — measure first, then the kernel's block I/O.

      📏 **MEASURED (evidence/AE_printspeed.out, after D-BASCHANBDOS slice 2):** 100 GETs of 32 B take 21.7 s
        on ours, 3.3 s on the CF-3300: about one disk revolution (0.22 s) each, so our RDBLK reads its sector
        from the disk on every call, the record in the sector it read last included. 100 PUTs: 5.24 s, the
        CF-3300 4.15 s (3.64 s before slice 2, when the old record engine held the sector between PUTs).
      📏 **FDC COUNT (2026-12-19, evidence/AE_blkseccache_fdc.out):** 16 GETs within one sector: the CF-3300 one
        READ, ours 16; GET 5 four times: CF 0, ours 4. PUT already agreed (16 PUTs into the next sector: one READ on
        both, the held dirty sector). CLOSE differs a little: the CF-3300 reads its data sector back after writing it
        (W1/3 R1/3) and writes the directory before reading it; ours W1/3, then R0/8 W0/8.
      ✅ **GET FIXED (2026-12-19):** the synergy was already there: SEQREAD's DBUF_TAG (every DSKIO clears it).
        fat_read_file_sector goes through srd_load in the disk build, so RDBLK, its byte refill, LOAD's last
        sector and the byte reader read a sector once; bb_mark clears the tag (its trampoline overwrites the
        buffer). FDC: GET now exactly the CF-3300's. Times: 100 GETs 21.7 -> 2.66 s (CF 3.30), INPUT$ of 16 KB
        39.8 -> 32.8 s (CF 24.4). The eject rows still raise 70 (the disk gone: the sector read is a new one).
      ✅ **GROWING PUT (2026-12-19, evidence/AE_blkseccache_grow.out):** put100's FDC count: the CF-3300 6 R + 6 W
        in the PUTs, ours 12 + 6 -- the first PUT re-read the FAT (WRBLK's fit count went through fat_mount, the
        2-second media check, where the CF-3300 reads no FAT sector) and read sector 6 twice. wf_count now counts
        in the FAT image FOPEN / FMAKE left (fcf_count, as the old record engine's frl_fits did); 7 R + 6 W now.
        A disk taken out then fails at the first sector read (A = 2), so the eject rows keep 70. fat_count_upto,
        unused, folded into fat_count_free.
        The time is unchanged (put100 is one line: no 2-second gap, no re-mount): 262 frames at 50 Hz = 5.24 s
        against the CF-3300's 249 at 60 Hz = 4.15 s, with near-equal FDC commands.
      ✅ **CLOSED (2026-12-19):** PUT's gap was a TIME artefact. TIME barely ticks on the CF-3300 during its
        transfers; in wall time (openMSX machine_info time, evidence/AE_printspeed.out) ours is faster: put100 4.43 s
        against 8.01 s, get100 2.69 against 3.93, write16k 27.6 against 35.4. CLOSE's data read-back is VERIFY:
        the CF-3300 boots with it on, the VG-8020 + NMS 1200 with it off (we keep off, the style-split rule), and with
        it off neither reference reads anything back, the FAT included (evidence/AE_verifydefault.out). img_flush now
        writes the FAT copies only, and VERIFY's per-sector read-back (dskio_verify) covers them when it is on.
        Left over, filed: D-WRPASTEOF (a sector past the end is written without a pre-read), D-INPUTSPEED
        (INPUT$ of 16 KB: 33.3 s against 26.8).
