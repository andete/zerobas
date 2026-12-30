- [x] **D-CTRLRESV — after a start with CTRL held, MemMan put itself in BASIC's memory**
      🎚️ TIER 1 — reason: a demo that installs MemMan restarted the machine, or hung the turbo R.
      🤖 **AUTONOMOUS** — found by the menu disks ([D-MENUDISKS](../open/D-MENUDISKS.md)).
      ✅ **CLOSED 2026-12-30**: the reserved top, the word at `$F349`, follows CTRL as HIMEM does. It said `$DF93`, and MemMan takes its memory right below it, so BASIC's stack ran over the code. On the NMS 8250 and the HB-F700P MemMan sits 616 bytes higher after a start with CTRL. MSX-DOS keeps its `$DF93`. Check: `make ctrltop-acceptance`.
