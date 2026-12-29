- [x] **D-CARTOWNDISK — Cartridges that bring a maker's Disk BASIC along**
      🎚️ TIER 1 — happy path: starting a cartridge is the first thing a user does.
      🤖 **AUTONOMOUS** — Disk games turned into a cartridge together with a real disk ROM. Of the seven seen, one is left, which stays empty (MSX1). Another is [D-CLEARHIGH](../open/D-CLEARHIGH.md).
      Its files on a plain disk do not start on the originals either.
      Look at the screen and typed commands only (LIST of the line is fine): no trace into that ROM.
      ✅ **CLOSED 2026-12-29**: the last one does `CLEAR 200,&HF37F` and then writes over the place where our BASIC's stack still is: [D-CLEARHIGH](../open/D-CLEARHIGH.md), which waits for a decision. Its own files show the same from a plain disk with a `CLEAR` in front.
