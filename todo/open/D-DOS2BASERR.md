- [ ] **D-DOS2BASERR — MSX-DOS 2 in BASIC: a program's own disk call comes back from a disk error**
      🎚️ TIER 4 — reason: a program that calls the disk from machine code goes on with wrong data; COPY of a picture says `Disk full` where no disk is in the drive.
      🤖 **AUTONOMOUS** —
      The originals end the program with BASIC's error. `$F37D` with 0Fh, 16h, 43h or 40h and an empty drive, called with USR: 2.20 and 2.31 end the program with `Disk offline`. Ours returns A = 9Dh and B = FCh.
      Without the kernel ours is right. To measure: other disk errors, and a program that has set its own routine at DISKVECT.
