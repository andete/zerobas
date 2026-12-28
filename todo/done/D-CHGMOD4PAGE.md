- [x] **D-CHGMOD4PAGE — CHGMOD 4 leaves DPPAGE as it was; the MSX2 machines set it to 0**
      🎚️ TIER 3 — only seen when a program goes from another page to SCREEN 4.
      🤖 **AUTONOMOUS** — the rule is measured.
      Reported by C-BIOS, 2026-12-23: the NMS 8250, FS-A1, HB-F1XD and FS-A1WX set DPPAGE and ACPAGE to 0 in CHGMOD 4; ours sets only ACPAGE.
      80 calls per machine in openMSX, from SCREEN 0-8, ACPAGE 0-3, DPPAGE 1-3. C-BIOS has it already; this is our copy, `cbios/src/sub.asm`.
      ✅ **2026-12-23**, closed: ours sets DPPAGE to 0 already, since the mode calls take the page. 162 CHGMOD calls from other pages, SCREEN 0-8: 0 differ (`evidence/setpage_probe.py@75c35e018`).
