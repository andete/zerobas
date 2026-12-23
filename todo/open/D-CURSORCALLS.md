- [ ] **D-CURSORCALLS — NSETCX, SETC in SCREEN 3 and SCANR differ from the MSX2 machines in rare cases**
      🎚️ TIER 4 — BIOS calls with arguments a program seldom uses.
      🤖 **AUTONOMOUS** — measurable on the NMS 8250, FS-A1, HB-F1XD and FS-A1WX.
      Reported by C-BIOS, 2026-12-23, from 2,268 cases per machine in SCREEN 0-8, both ROMs. In their copy and ours alike:
        - main ROM NSETCX in SCREEN 0 and 1, and some cases in SCREEN 2 and 4
        - main ROM SETC in SCREEN 3 with CLOC above $3FFF
        - sub-ROM SCANR with a CMASK other than $F0 or $0F
      Also: SETC in SCREEN 5-8 takes 2,300-2,400 cycles, as it goes through the sub-ROM; the machines take about 600.
      Small first: their form of the graphics-cursor patch is 47 bytes smaller in the main ROM and 104 in the sub-ROM. To take over here.
      Theirs has READC in SCREEN 0 and 1 wrong in 22 cases; ours has those right.
