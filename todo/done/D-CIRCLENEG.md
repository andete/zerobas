- [x] **D-CIRCLENEG — `CIRCLE` with a negative radius and angle, or far off the screen**
      🎚️ TIER 3 — edge case.
      🤖 **AUTONOMOUS** — It draws other lines than the originals.
      ✅ **CLOSED 2026-12-29**: a radius of -5 is 32763 to `CIRCLE`. The originals keep the error sum in half dots, four times ours, in 16 bits, so it
      runs over from a radius of 8192 up; and they count the arc's dots from the radius with its sign. Both are ours now:
      [circsum_probe.out](../../evidence/circsum_probe.out) (17 radii), and seven pictures, `circle_far*.bas` in `probes/basic/answers`.
