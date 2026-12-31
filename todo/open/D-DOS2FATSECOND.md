- [ ] **D-DOS2FATSECOND — MSX-DOS 2.31 stops using the second copy of the FAT after a change**
      🎚️ TIER 6 — reason: only on a disk with an unreadable FAT sector, and there ours can still read the files.
      🤖 **AUTONOMOUS** — a sector of the FAT's first copy cannot be read. Kernels 2.20 and 2.31 and ours all take the second copy, without a word. On the FS-A1GT
      (2.31) that ends when the FAT has been changed: `DEL C` and then `DIR` gives "Data error reading drive A:" at the free space; after `DIR` first, or a `COPY`
      that has already read the sector, there is no error. Ours goes on with the second copy, as 2.20. When exactly 2.31 refuses is not measured. Found by
      `random_baddos.py --turbor`, seeds 6, 61, 74 and 121.
