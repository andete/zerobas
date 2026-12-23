- [ ] **D-CURSORCALLS — C-BIOS's form of the graphics-cursor calls is smaller than ours**
      🎚️ TIER 4 — room in both ROMs, no change in what a program sees.
      🤖 **AUTONOMOUS** — C-BIOS's source is there to take over.
      47 bytes smaller in the main ROM and 104 in the sub-ROM (C-BIOS, 2026-12-23).
      The results are right: `evidence/cursorcalls_probe.py`, 1,134 cases a machine in SCREEN 0-8, both ROMs.
      SCREEN 10's scans take at most twice the FS-A1WX's time: `evidence/sc10scan_probe.py`.
      Left as they are: NSETCX, SCANR and SCANL of the main ROM in SCREEN 2 and 4 with a CMASK of several bits or none (112
      results). MAPXYC and the cursor moves never make such a mask; only a program that calls STOREC with one sees it.
