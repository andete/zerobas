- [x] **D-DOS2FATSECOND — MSX-DOS 2.31 stops using the second copy of the FAT after a change**
      🎚️ TIER 6 — reason: only on a disk with an unreadable FAT sector, and there ours can still read the files.
      🤖 **AUTONOMOUS** — a sector of the FAT's first copy cannot be read. Kernels 2.20 and 2.31 and ours all take the second copy, without a word. On the FS-A1GT
      (2.31) that ends when the FAT has been changed: `DEL C` and then `DIR` gives "Data error reading drive A:" at the free space; after `DIR` first, or a `COPY`
      that has already read the sector, there is no error. Ours goes on with the second copy, as 2.20. When exactly 2.31 refuses is not measured. Found by
      `random_baddos.py --turbor`, seeds 6, 61, 74 and 121.
      ✅ **CLOSED 2027-01-01**: the same cause as D-DOS2FATERR, and the same on 2.20: the second FAT is no copy after a file is deleted on a disk with a volume id. Seeds 6, 61, 74 and 121 agree now. For 61 and 121 the order of writing mattered too: before clusters are allocated the first FAT is read first, and only then a new file's entry is written, so that an abort leaves no empty file (`fatsame` in disk2/fat.asm).
