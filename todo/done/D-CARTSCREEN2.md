- [x] **D-CARTSCREEN2 — A cartridge leaves its `SCREEN 2` picture after 18 seconds**
      🎚️ TIER 1 — happy path: starting a disk or a cartridge is the first thing a user does.
      🤖 **AUTONOMOUS** — MSX1; on the original the picture stays.
      ✅ **CLOSED 2026-12-29**: not a fault of ours. The program is made for an Arabic MSX and calls that machine's own ROM (`$4010`, `$4013`, `$4016` in the slot at `$F91F`).
      The VG-8020, CF-3300 and NMS 8250 stop dead at the first call, with the picture still there; ours comes back from it and starts the program again.
