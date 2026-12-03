- [ ] **D-CBIOS033PIN — MOVE THE C-BIOS PIN FROM c0c0b31 (prepare-0.33) TO THE 0.33 RELEASE (980fd2c)**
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
