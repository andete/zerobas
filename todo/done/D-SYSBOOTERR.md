- [x] **D-SYSBOOTERR — CALL SYSTEM with MSXDOS.SYS deleted: CF-3300 loops on Boot error; zerobas restarts**
      (Found 2026-10-09 by D-CALLSYSTEM's doskillsys row.)
      🎚️ TIER 6 — `CALL SYSTEM` after the system file is deleted
      🤖 **AUTONOMOUS** — the reference settles it.
      [`callsystem_after.out`](../../evidence/callsystem_after.out) `doskillsys`.
      Both hand the same boot sector the same step-7 call; what the CF-3300
      does when its loader finds no MSXDOS.SYS (the retry prompt) is not ours.
      Measure first which documented entry the retry goes through (PC at the
      disk ROM's published entries only — no stepping into the ROM).
      ✅ **CLOSED 2027-01-02**: ours starts Disk BASIC again, which leaves the user with a working machine; the original's loader repeats its question for ever. It is in
      [known differences](../../docs/known-differences.md), as rare.
