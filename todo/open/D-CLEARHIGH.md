- [ ] **D-CLEARHIGH — `CLEAR` above the disk ROM's memory gives a program less than on the originals**
      🎚️ TIER 1 — happy path: a finished game with a disk does not start.
      🙋 **NEEDS-JOOST** — `CLEAR 200,&HF37F` on a machine with a drive: `FRE(0)` is 28737 on the CF-3300 and the NMS 8250, 25175 on ours. We stop at `$E595`, where our disk ROM keeps the FAT, on purpose (docs/known-differences.md): on the originals the next `SAVE` hangs or damages the disk.
      A game that compiles itself with BASIC-kun needs the memory and stops with "Out of memory"; it never touches the disk again.
      A second game, seen as a cartridge with a disk ROM in it, does the same `CLEAR` and copies code to `$E290`-`$E77D`; our stack is there, so our machine starts again, on every generation.
      Proposal: give the memory as the originals do, and let our disk ROM refuse every disk statement with an error while `HIMEM` is above `$E595`. Then the game runs and the disk stays safe. Costs a few bytes in the disk ROM, saves some in BASIC.
      Our limit works for every disk ROM that is there, also for a homemade one in a cartridge that keeps no FAT at that place: `CLEAR 200,&HEF40` gives such a program 2.4 KB less than on the NMS 8250.
