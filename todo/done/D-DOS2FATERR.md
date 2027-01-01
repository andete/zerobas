- [x] **D-DOS2FATERR — Disk BASIC 2: with a bad sector in the first FAT, `DSKF` and `SAVE` after a KILL give no error**
      🎚️ TIER 6 — reason: only on a damaged disk, and ours goes on with the right numbers.
      🤖 **AUTONOMOUS** —
      `random_baddisk.py 220`, seed 254 (the FAT's second sector cannot be read): after `KILL "MID.TXT"` and a failed OPEN, `DSKF(0)` and `SAVE` are error 69 on 2.20 and 2.31. Ours gives 701 and saves.
      ✅ **CLOSED 2027-01-01**: on a disk with a volume id the second FAT keeps the deleted files, so after a KILL it is not read in place of the first any more. What is left is deliberate: ours keeps the FAT's sectors in memory where the originals read them again (disk2/docs/files.md).
