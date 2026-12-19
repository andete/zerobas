- [ ] **D-DOSWALKS — FMAKE and FDEL walk the root directory twice; both references walk it once**
      (Filed 2026-12-19, found by D-DIRKEEPDOS's probe.)
      🎚️ TIER 5 — speed: extra sector reads under MSX-DOS and Disk BASIC (OPEN FOR OUTPUT, SAVE, KILL, COPY's FMAKE).
      🤖 **AUTONOMOUS** — the read sequences are measured; a design from them.
      📏 **MEASURED (2026-12-19, evidence/AE_dirkeepdos.out, DKM / DKD; MSX-DOS, the reference DOS disk, the root's
        first three sectors in use; each call 5 interrupts after a FOPEN of a file in the third):**
        FMAKE NEW1.TXT -- both references: the three root sectors, then the fourth and fifth (the walk goes on to
        the end for a match, keeping the first free slot), the fifth's write (the CF-3300 reads it back: VERIFY is on
        at its boot). Ours: the same five, then all five again, then the write: 5 reads more (by its shape: fat_find's
        walk, then fat_dir_create's own).
        FDEL DEL1.TXT -- both references: the walk to the entry's sector, its write, the walk on to the end (more
        matches), then the FAT's two copies (the CF-3300 reads each back). Ours: the walk, the entry's write, the
        FAT, then the whole walk again from the first sector: 5 reads more.
      ➡️ NEXT: FMAKE -- let fat_find's walk record the first free slot it passes, so fat_dir_create needs no second
        walk (synergy, no RAM: the slot fields fat_dir_create fills). FDEL -- continue the walk from the deleted
        entry instead of restarting it; check the FAT write's place (both references write it after the walk).
