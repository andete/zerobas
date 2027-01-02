- [x] **D-ENASLTSUB — `ENASLT` switched the sub-slots of slot 3 only**
      🎚️ TIER 1 — happy path: a program in a sub-slot of slot 0, 1 or 2 is not found, and slot 3's own sub-slots change instead.
      🤖 **AUTONOMOUS** — To write a slot's secondary register, page 3 goes to that slot for a moment; the routine kept the old slot's bits. C-BIOS 0.38 has the same code.
      ✅ **CLOSED 2026-12-29**: repaired in [slot.asm](../../cbios/src/slot.asm). With a slot expander in slot 1, or slot 0 expanded, ours shows the sub-slot that was named and keeps `SLTTBL` right, as four originals do ([enasltsub_probe.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/enasltsub_probe.out)). MemMan on our turbo R needed this too.
