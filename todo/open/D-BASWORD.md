- [ ] **D-BASWORD — From MSX-DOS back to BASIC without our own word at $4002**
      🎚️ TIER 4 — cleaner: it works, but by a link between our two ROMs that the originals don't have.
      🤖 **AUTONOMOUS** — `BASIC` typed in MSX-DOS: our disk ROM starts BASIC again through the word at `$4002` of our main ROM (`bt_boot` in
      [kernel-basent.asm](../../disk/kernel-basent.asm)). The originals have code there, so no other software expects it. Next to another
      maker's BASIC our disk ROM does it with a reset instead.
      📏 The CF-3300 runs no start-up again: it goes back into BASIC and keeps `HIMEM`. First choice: as there. If that doesn't fit in the disk
      ROM: the reset in both cases, when it shows the same screen. Then the word at `$4002` goes.
