- [ ] **D-BASDUP — BASIC statements that still run an engine beside the kernel's: FILES, KILL, NAME, SAVE / LOAD, COPY**
      🎚️ TIER 2 — the disk ROM's room and one engine per job (Joost 2026-12-19: "the whole double code for bdos and
        basic in the disk rom was a good find. It makes me wonder if we do that for even more?").
      🤖 **AUTONOMOUS** — measure which kernel entries the CF-3300's Disk BASIC enters per statement, then fold
        only where it does.

      📏 **MEASURED SO FAR (evidence/AE_basbdos.out):** FILES enters SFIRST ($4FB8) once and SNEXT ($5006) per
        entry: the CF-3300's FILES is a client of the directory search. Ours has its own lister (hk_files,
        DISKOP_SEL_FILES).
      📋 **CANDIDATES (ours -> the kernel twin we already have):** KILL fat_delete -> FDEL (fdel_body); NAME
        hk_name / hkn_stamp -> FREN (fren_wild); DSKF fat_count_free -> ALLOC (may already share the count);
        SAVE / LOAD / BSAVE / BLOAD fat_io_* and LOAD's direct reads -> FMAKE / FOPEN / WRBLK / RDBLK / FCLOSE;
        COPY's own loop and fat_dir_create -> the same calls.
      ⚠️ Speed is the bar where it applies: LOAD's direct full-sector reads are fast; an RDBLK LOAD must still
        match the CF-3300's time (D-BLOADSPEED, D-INPUTSPEED).
      ➡️ NEXT: extend evidence/basbdos_probe.py (entry counts at published kernel entries only) to KILL, NAME,
        DSKF, SAVE, LOAD, BSAVE, BLOAD and COPY on the CF-3300; then FILES on SFIRST / SNEXT first (measured,
        and it meets D-DIRSNEXT).
