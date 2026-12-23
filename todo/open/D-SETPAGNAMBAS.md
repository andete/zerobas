- [ ] **D-SETPAGNAMBAS — SETPAG in SCREEN 5-8 leaves bit 15 of NAMBAS out of VDP register 2**
      🎚️ TIER 3 — only seen when a program changes NAMBAS itself.
      🤖 **AUTONOMOUS** — the rule is measured.
      Reported by C-BIOS, 2026-12-23: R#2 = (((DPPAGE + bit 15 of NAMBAS) AND 3) * 32) OR $1F. 160 cases with random NAMBAS and DPPAGE 0-3 on
      the NMS 8250, FS-A1, HB-F1XD and FS-A1WX, all in openMSX. C-BIOS has it already; this is our copy, `cbios/src/sub.asm`.
