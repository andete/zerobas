- [ ] **D-COPYMOTOR — A 32 KB COPY under MSX-DOS takes 4x longer since the motor stays on between DSKIOs**
      🎚️ TIER 2 — reasonable time: a regression in the cbios-disk-rom-3 release, the plainest thing MSX-DOS does.
      🤖 **AUTONOMOUS** — black box: emulated seconds from the typed COPY to "1 file copied", the CF-3300 the reference.
      📏 REPORTED (C-BIOS, 2026-12-11, same C-BIOS ROMs, only the disk ROM swapped; openMSX, throttle off):
        `COPY BIG.BIN B2.BIN`, 32768 bytes: MSX1_EU_DISK 7.60 s with cbios-disk-rom-2, 31.00 s with -3; MSX2+_EU_DISK
        9.30 / 31.60; MSX2_JP_DISK 8.10 / 31.00. The copy is byte-identical, and the 2 s idle motor-off works.
        MOTOR_CNT ($F1BF) reads 0 nearly throughout the COPY, a 100 now and then.
      🔍 THE ONE DSKIO CHANGE between the tags (git diff cbios-disk-rom-2 cbios-disk-rom-3 -- disk/driver.asm): DSKIO's
        end loads MOTOR_CNT where it called mtoff. MOTOR_CNT reading 0 fits fdc_prep clearing it at each next
        DSKIO: the motor is NOT going off mid-COPY; it now keeps spinning between sector calls.
      💭 HYPOTHESIS (unmeasured): the COPY issues one DSKIO per sector (D-COPYSLOW: 241 reads / 139 writes for 32 KB).
        With the motor dropped between calls, openMSX may restart the disk's rotation at the next motor-on, so the
        wanted sector comes up quickly; kept spinning, each call waits for the sector to come round (about 0.2 s a
        revolution: ~130 calls x ~0.18 s fits the 23 s). Then rom-2's speed was an emulator effect (a real drive
        would spin up each call), and the cost is the per-sector calls, which is what D-COPYSLOW's step 2 is about.
      ➡️ Measure first: (1) the same COPY on the CF-3300 and on both tags (scratchpad/copytime_probe.py); (2) the FDC
        command times against the index pulse on rom-3, which would show the rotational wait per sector.
      📏 **MEASURED (2026-12-11)** ([`AE_copymotor.out`](../../scratchpad/AE_copymotor.out); copytime_probe.py on the C-BIOS
        host with only the disk ROM swapped; the FDC commands and the drive latch, with machine time): COPY of 32 KB
        CF-3300 21.8 s, cbios-disk-rom-2 10.0 s, cbios-disk-rom-3 33.5 s. Both tags issue the SAME commands
        (83 reads, 72 writes, 11 seeks); only the time between them differs:
        - rom-3: consecutive data-sector reads are 221 ms apart -- one full revolution each. The FAT engine asks
          DSKIO for ONE sector a call (read_sector: B = 1), and the work between two calls takes longer than the
          gap before the next sector, so every sector waits for the disk to come round.
        - rom-2: the same reads 25-30 ms apart, with the latch dropping the motor ($00) and raising it ($0D) between
          every two. openMSX stops the disk turning while the motor is off, so the next sector is still under the
          head when it comes back on. On a real drive the disk keeps turning (and spins up again each call), so
          rom-2's 10 s was an emulator effect; it is not the target.
        - CF-3300: data reads 19-21 ms apart (each next sector as it passes; ~32 ms at a track step); data writes
          alternate ~21 / ~220 ms (it catches every other). Its motor latch ($49) stays on.
        🔮 The hypothesis above: HIT (one revolution per single-sector call; motor-off froze the emulated disk).
      ➡️ THE FIX is the per-sector calls, not the motor: read / write a run of consecutive sectors of a cluster in ONE
        DSKIO (straight into / out of the DTA when the transfer covers whole sectors), so the driver's own loop takes
        each next sector as it passes. Estimate: the 64 + 64 data sectors at ~22 ms instead of ~221 ms, the COPY
        about 7-9 s -- below the CF-3300's 21.8 s and near rom-2's. The FAT engine is shared with zerobas BASIC.
        Not the fix: dropping the motor at each DSKIO's end again (fast only in openMSX; the spin-up D-MOTORTIMI removed).
      ACCEPTANCE (C-BIOS's ask): the COPY back near the rom-2 times on those three configs, the 2 s idle motor-off
        kept; on a new tag if Joost wants one.
