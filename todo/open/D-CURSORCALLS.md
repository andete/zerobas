- [ ] **D-CURSORCALLS — SCANR in SCREEN 10 is three times slower than the FS-A1WX's**
      🎚️ TIER 4 — PAINT through the sub-ROM in one MSX2+ mode.
      🤖 **AUTONOMOUS** — measurable on the FS-A1WX.
      123,000 cycles in our copy for a run the FS-A1WX does in 43,000: it reads pixel by pixel. SCANL is faster than C-BIOS's.
      The results are right since 2026-12-23: `evidence/cursorcalls_probe.py`, 1,134 cases a machine in SCREEN 0-8, both ROMs.
      Left as they are: NSETCX, SCANR and SCANL of the main ROM in SCREEN 2 and 4 with a CMASK of several bits or none (112
      results). MAPXYC and the cursor moves never make such a mask; only a program that calls STOREC with one sees it.
      C-BIOS's form of the graphics-cursor patch is 47 bytes smaller in the main ROM and 104 in the sub-ROM. To take over here.
