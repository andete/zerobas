- [x] **D-TRDRAM — The turbo R build switches to DRAM mode without copying the BIOS to RAM first**
      🎚️ TIER 2 — before the turbo R build is offered to anyone with a real machine (filed 2026-12-23; Joost: "I guess this is relevant?").
      🤖 **AUTONOMOUS** — it can be built and tested in openMSX; the speed itself needs a real turbo R.
      In R800 DRAM mode the turbo R's hardware shows the last 64 KB of its RAM in the place of the main ROM and sub-ROM. The BIOS has to
      copy itself there first. Ours calls CHGCPU with $82 at the end of the start-up (`cbios/src/main.asm`, and `cpu_h_runc` in
      `cbios/src/turbor.asm`) and copies nothing. EXPECTED on such hardware: the BIOS is gone at that moment and the machine hangs.
      Our staging machine has plain ROMs and plain mapped RAM, so it cannot show this.
      MEASURED ([`xdram.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/xdram.out)): in openMSX the FS-A1GT reads its BIOS equally fast in ROM and DRAM mode, so the emulator does
      not show the gain in speed that the mode is for. RAM reads take 16% less than ROM reads there.
      1. A staging machine with the turbo R's own memory (openMSX: PanasonicRAM, and the DRAM mapper on main and sub-ROM, which needs one
         firmware image). See the hang first.
      2. The copy at start-up, before the first switch; where each ROM goes is a fact of the hardware. The 64 KB refuse writes in this mode.
      3. Which mapper segments that takes from programs, against the FS-A1GT; then msxtr-acceptance and the three games again.
      ✅ DONE 2026-12-23. The staging machine has the turbo R's memory chip and one firmware image (`cbios/Makefile`); on it the
        start-up hung as expected, with $FF in the place of the main ROM. `dram_copy` in `cbios/src/turbor.asm` copies slot 0-0's pages
        0 and 1 and slot 3-1's to the last four 16 KB segments, right after the RAM is found and before a cartridge can pick the mode.
        The machine starts, `make msxtr-acceptance` and `make msx2stage-acceptance` pass on it, and Fray, Illusion City and Seed of
        Dragon come to the FS-A1GT's screens. Without the copy the gate fails, since the machine does not start.
      LEFT to a real turbo R: how much faster the BIOS is in this mode.
