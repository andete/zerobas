- [ ] **D-DOS2FATERR — Disk BASIC 2: with a bad sector in the first FAT, `DSKF` and `SAVE` after a KILL give no error**
      🎚️ TIER 6 — reason: only on a damaged disk, and ours goes on with the right numbers.
      🤖 **AUTONOMOUS** —
      `random_baddisk.py 220`, seed 254 (the FAT's second sector cannot be read): after `KILL "MID.TXT"` and a failed OPEN, `DSKF(0)` and `SAVE` are error 69 on 2.20 and 2.31. Ours gives 701 and saves.
