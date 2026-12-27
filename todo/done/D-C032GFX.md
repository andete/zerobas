- [x] **D-C032GFX — Graphics facts to check: SETC in SCREEN 3, CLRSPR in SCREEN 0, INIT32's order**
      🎚️ TIER 6 — every edge (filed 2026-11-21).
      🤖 **AUTONOMOUS** — From the C-BIOS 0.32 port's measurements (Joost, 2026-11-21; headless openMSX, BIOS calls made directly, VG-8020 = NMS 8250 unless noted). Check zerobas against them first.
      (1) SETC in SCREEN 3 with any CMASK: (byte AND NOT CMASK) OR ATRBYT, shifted to the upper nibble when CMASK bit 7 is
      set (96 cases; docs/bios/SETC.md covers only $F0 / $0F). (2) CLRSPR also clears the sprites in SCREEN 0, writes
      RG1SAV to VDP R1, and clears the patterns before the attributes. (3) INIT32: the VG-8020 clears the name table, then
      sets up the sprites (the NMS 8250 the other way round).
      ✅ **CLOSED 2026-12-27**: SETC in 96 cases as the references ([`oldfacts_probe.out`](../../evidence/oldfacts_probe.out)); CLRSPR is on [its page](../../docs/bios/CLRSPR.md); INIT32's order is in [`modeorder_probe.out`](../../evidence/modeorder_probe.out).
