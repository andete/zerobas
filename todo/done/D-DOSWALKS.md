- [x] **D-DOSWALKS — FMAKE and FDEL walk the root directory twice; both references walk it once**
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
      ✅ **FIXED (2026-12-19, Joost: "go ahead with D-DOSWALKS"):** FMAKE -- fat_find notes the first free slot its
        walk passes ($E5 or the end mark: ff_slot, into FWR_DIRSEC / FWR_DIROFF, the cells its found exit already
        fills; no new RAM), and fmk_dir writes the entry there, or in the old file's own slot, with no second walk
        (the old walk stays for a full root). FDEL -- one walk: fat_find, then ff_resume after each match (the walk
        goes on from the entry), each entry's sector written at once and its chain freed after it, the FAT once at
        the end (it was written per match). evidence/AE_doswalks.out: both calls now read and write the VG-8020 +
        HBD-F1's exact sequence (the CF-3300's is the same plus its VERIFY read-backs), also where the free slot
        is in an earlier sector than the last walked (all three read it again, then write it).
        🐛 On the way: fat_find's found exit leaves BC = 0 (copy4), so the resume rebuilds B from the offset.
        🔀 A behaviour change: FMAKE over an existing file now always reuses that file's own slot; before, a
        deleted slot earlier in the root took the new entry and left the old one beside it (read from the old
        code). ✅ Measured by the companion DOS project (2026-12-19, its run fmkslot_20261219.out): the CF-3300,
        the VG-8020 + HBD-F1 and the NMS 8250 all keep the old file's own slot and leave the freed one free; so
        does this build.
        Room 553 -> 470 B (83 B; a first version with its own FDEL walk cost 112).
        🧪 ctlout's ctrlstop row went red on this build: our `^C` fell in the 40th column and wrapped ("OVER^" /
        "C"), which the classifier did not see; still STOPPED, a line off from before (the walk's timing moved).
        The classifier now reads the rows joined without a break too (probes/disk/disk_probe_ctlout.py).
