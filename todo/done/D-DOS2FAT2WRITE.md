- [x] **D-DOS2FAT2WRITE — MSX-DOS 2: a file is lost when only the FAT's second copy cannot be written**
      🎚️ TIER 5 — reason: a file that the originals save is lost, but only on a disk with a damaged sector in the second FAT.
      🤖 **AUTONOMOUS** — kernels 2.20 and 2.31 say nothing when a sector of the FAT's second copy cannot be written: `SAVE`, `COPY` and `CLOSE` give no error and
      the file is there. Ours gives error 69, and the file has no entry. Found by `random_baddisk.py 220`, seeds 10004 and 10039 (sector 4 of the disk). With sector 1, the
      first copy, all three give an error. The turbo R's kernel has no byte left.
      ✅ **CLOSED 2027-01-01**: a write that fails in the second FAT is passed over, as on 2.20 and 2.31 (`bufio`, `fat2nd` in disk2/disk.asm). `random_baddisk.py 220`, seed 10039, is recorded.
