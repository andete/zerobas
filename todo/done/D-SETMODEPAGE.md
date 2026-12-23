- [x] **D-SETMODEPAGE — SETTXT, SETT32, SETGRP and SETMLT use page 0; the MSX2 machines use DPPAGE**
      🎚️ TIER 4 — only seen with another page on display.
      🤖 **AUTONOMOUS** — the rule is measured.
      Reported by C-BIOS, 2026-12-23: NMS 8250, FS-A1, HB-F1XD and FS-A1WX, 342 cases each. With DPPAGE = 1, SETT32 adds $4000 to every table
      address; in 80 columns SETTXT adds $2000. Ours: `setmode_page0` in `cbios/src/sub.asm`.
      Also: with interrupts off, CHGMOD 0-8 on the machines still counts JIFFY during the call (5 to 43). Ours masks the VDP's interrupts
      (`initmode`); C-BIOS left that out. No program is known that needs it. To take out here: it is code the machines do without.
