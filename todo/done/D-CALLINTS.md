- [x] **D-CALLINTS — a disk call from a program with interrupts off kept them off; the originals turn them on**
      🎚️ TIER 1 — happy path: Disc Station 32 stays at "Loading".
      🤖 **AUTONOMOUS** — The frame that ended during the call stayed waiting and came later, inside the program's sound driver, which then ran twice at once.
      ✅ **CLOSED 2026-12-29**: `$F37D` turns interrupts on, as six originals do ([callints_probe.out](../../evidence/callints_probe.out)). They stay on after the return, as on all but the CF-3300. The disk shows its title on our MSX2 and MSX2+ now, at ten different moments of the start.
