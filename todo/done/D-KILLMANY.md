- [x] **D-KILLMANY — deleting many files writes the same directory sector once per file**
      🎚️ TIER 4 — reason: `KILL "*.BAS"` of ten files takes 140 ticks on our MSX1 and 62 on the CF-3300, and `DEL` on a write-protected disk asks Abort, Retry, Ignore for every file
      🤖 **AUTONOMOUS** —
      The CF-3300, the HBD-F1, the NMS 8250 and the HB-F700P take the same time for one file as for ten in one directory sector: they write a sector once, when the walk leaves it
      (the question comes once for each directory sector and once for each copy of the FAT). Ours (`fdx_del`, disk/kernel-basent.asm) writes at once after every file, and only then
      frees its clusters, so that a refused write leaves the FAT alone. To keep that order the first clusters of a sector's files have to wait on the stack: about 40 bytes more.
      ✅ **CLOSED 2027-01-01**: one write for each directory sector, as on the four originals ([twelve rows](../../evidence/killmany_probe.out)). Ten files take 1.0 s instead of 3.0 (the originals 1.0 to 2.6).
      The chains are freed in memory first, and the FAT in memory counts as clean while the sector is written: a refused write or an Abort reads it again. The room came from
      SFIRST and SNEXT using the walk of fat_find.
