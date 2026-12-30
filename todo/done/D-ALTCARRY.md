- [x] **D-ALTCARRY — the carry of AF' is set after a CALSLT into page 1 to 3; the originals leave it clear**
      🎚️ TIER 2 — reason: a game's loader subtracts with that carry and moves itself one byte too far.
      🤖 **AUTONOMOUS** — found by the menu disks ([D-MENUDISKS](../open/D-MENUDISKS.md)).
      ✅ **CLOSED 2026-12-30**: the carry came out of the loop that shifts the slot mask; the slot number is shifted last now, no byte more. Six originals: always clear, whatever the target. Check: `probes/basic/answers/altcarry.bas`.
