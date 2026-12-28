- [x] **D-SETPAGNAMBAS — SETPAG in SCREEN 5-8 leaves bit 15 of NAMBAS out of VDP register 2**
      🎚️ TIER 3 — only seen when a program changes NAMBAS itself.
      🤖 **AUTONOMOUS** — the rule is measured.
      Reported by C-BIOS, 2026-12-23: R#2 = (((DPPAGE + bit 15 of NAMBAS) AND 3) * 32) OR $1F. 160 cases with random NAMBAS and DPPAGE 0-3 on
      the NMS 8250, FS-A1, HB-F1XD and FS-A1WX, all in openMSX. C-BIOS has it already; this is our copy, `cbios/src/sub.asm`.
      ✅ **2026-12-23**, built. The first 160 calls: 75 differed; now 0 of 280. The rule above is right for the chip, but the copy at $F3E1 isn't cut to
        two bits: (DPPAGE + bit 15) * 32 OR $1F, so page 4 leaves $9F there (`evidence/setpage_probe.py@75c35e018`).
