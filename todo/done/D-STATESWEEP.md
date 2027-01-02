- [x] **D-STATESWEEP — BASIC's work area after every statement and function, ours against six originals**
      🎚️ TIER 4 — RAM usage: a program that reads a published cell after a statement can find something else in ours (BSAVE leaves SAVEND and SAVENT alone, all six originals fill them).
      🤖 **AUTONOMOUS** — Joost 2026-12-28: "These sound great all 4. Approved after the ram work" (D-FILECELLS first, then these in order).
      ➡️ TO DO: one statement at a time, each marked with a POKE, with the cells set to a known value before it: which cells of `$F39A`-`$FD98` it writes and what it leaves in them.
        Every keyword of docs/keywords with its usual forms. Sort the differences first (missing, other value, our own use, leftover), then repair.
      Machines: the six of evidence/diskbasic_cells_probe.py@75c35e018 (CF-3300, VG-8020 + HBD-F1, NMS 8250, HB-F700P, FS-A1WSX, FS-A1GT) and ours of the same generation. The originals' answers are
        recorded, so GitHub repeats the check. All originals agree and ours differs: repair it, or list it with the reason. They differ from each other: a list for Joost.
      ✅ **CLOSED 2026-12-28**: 300 statements and functions on six original machines and ours, recorded, `make statesweep-acceptance` on GitHub (3 s). Repaired: `KEY(n) STOP` after
        `KEY(n) ON` keeps the press for the next ON, `FILNAM` after FILES, COPY, NAME and KILL, `LOGOPR` after a graphics COPY, `FRCNEW`'s start value. The cells left out are listed
        with the reason in probes/basic/statesweep_cases.py. After `CLEAR n,address` the MSX1 originals give one byte of string space too many, the MSX2 ones and ours do not: ours stays (Joost 2026-12-28).
