- [x] **D-CURSORCALLS — C-BIOS's form of the graphics-cursor calls is smaller than ours**
      🎚️ TIER 4 — room in both ROMs, no change in what a program sees.
      🤖 **AUTONOMOUS** — C-BIOS's source is there to take over.
      47 bytes smaller in the main ROM and 104 in the sub-ROM (C-BIOS, 2026-12-23).
      The results are right: `evidence/cursorcalls_probe.py@75c35e018`, 1,134 cases a machine in SCREEN 0-8, both ROMs.
      SCREEN 10's scans take at most twice the FS-A1WX's time: `evidence/sc10scan_probe.py@75c35e018`.
      Left as they are: NSETCX, SCANR and SCANL of the main ROM in SCREEN 2 and 4 with a CMASK of several bits or none (112
      results). MAPXYC and the cursor moves never make such a mask; only a program that calls STOREC with one sees it.
      ✅ **2026-12-23, closed without taking it over**: our main ROM hands every mode but SCREEN 2 and 4 to the sub-ROM and is the smaller
      one now, and the sub-ROMs have about 8,000 bytes free, so 104 fewer there gain nothing.
