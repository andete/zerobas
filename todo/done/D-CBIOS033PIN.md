- [x] **D-CBIOS033PIN — Move the C-BIOS pin from c0c0b31 (prepare-0.33) to the 0.33 release (980fd2c)**
      🎚️ TIER 4 — RAM usage (filed 2026-12-03): the boot changes move the memory layout.
      🤖 **AUTONOMOUS** — C-BIOS 0.33 is released (2026-12-03, tag v0.33 = 980fd2c), with zerobas's disk ROM at tag
      cbios-disk-rom-2 (its src/disk/ = our 19 files, SHA-1 af3be9bf...). tools/build_repacked_cbios.py's PINNED_TAG is
      still c0c0b31; c0c0b31 is an ancestor of 980fd2c.
      The C-BIOS commits in between that are not the disk ROM (`git log c0c0b31..980fd2c` in ~/projects/cbios):
        8136910 the stack starts at STKTOP · 6ba9dc0 MSX1: the start-up-screen word at $7D2F · 5e02bb2 MS-BASIC's
        memory layout under HIMEM · fac3f41 MAXFIL 1 and closed file blocks · 7f55f04 openMSX disk-drive variants ·
        980fd2c the version string "C-BIOS 0.33". src/main.asm: 40 lines.
      ➡️ Move the pin, rebuild the repacks, and measure what the boot changes do to zerobas's targets (the RAM map, FRE,
        the nodisk row) BEFORE committing: a RAM-map change means a FULL gate. The tape corpus and the C-BIOS 0.32 batch
        re-run on the new pin. D-TAPOUTEI's fix is NOT in 0.33 (it is in the C-BIOS inbox), so it stays open after.
      ✅ **SUPERSEDED 2026-12-21 by D-CBIOSVENDOR:** zerobas's C-BIOS copy starts from 0.35 (fde59b7), which
        contains every 0.33 change listed above. Measured on it: the disk/DOS gates (BDOSX, Disk BASIC, zerobas-dos,
        DOS sessions), the static battery, and CI's 227 recorded suites. Two rows changed, both interrupt-phase races
        in the probes, not BIOS behaviour (strtms now starts its stub right after an interrupt; kwsweep's playkw_x is
        WEAK like playkw). D-TAPOUTEI's fix is in 0.35 (fce9d53).
