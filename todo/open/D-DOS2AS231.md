- [ ] **D-DOS2AS231 — The turbo R's MSX-DOS 2 answers as 2.20 where the FS-A1GT has 2.31**
      🎚️ TIER 4 — reason: VER, DOSVER, VERIFY and CALL RAMDISK show it, and a program can ask for the version.
      🙋 **NEEDS-JOOST** — a separate MSX-DOS 2 ROM for the turbo R that follows 2.31, with the cartridge staying 2.20? Asked 12-31 with the differences below; no source change before the answer.
      Measured on the FS-A1GT (2.31) and FS-A1ST (2.30) with the recorded sets of [2.20](../../evidence/dos2k_calls_220.out), and 2.20 with four disk drivers, so that a driver's answer is not taken for the kernel's.
      - The kernel's own: DOSVER and the text of `VER`; GETVFY is FFh at the start; 67h with FFh on the RAM disk works, 2.20 gives an error; reading a sector of a drive without a disk hands
        the program's error routine B = 8, sector 1, where 2.20 hands B = 2, sector FFFFh.
      - Disk BASIC 2: `CALL RAMDISK(n)` rounds n up to 16 KB, 2.20 makes it as large as it can when n is no multiple of 16; `COPY` of a picture to a directory that does not exist gives
        `Directory not found`, 2.20 `Too many files`; HIMEM after the start is E5A8h, ours E5E6h.
      - The driver's, not the kernel's: the error code of a sector past the disk's end, and FORMAT's question.
      - Still to compare: DPARM of a disk with media byte 0 or F0h in its boot sector, damaged FATs, the random kind files2.
      - The order of the sectors that 2.31 writes is not measured: that needs a log inside the maker's disk ROM.
