- [x] **D-DOS2SUBSLOT — in MSX-DOS 2 mode a disk statement takes page 1's subslot from a program that set it**
      🎚️ TIER 2 — reason: a game copies itself into the ROM's bank switch and hangs on the turbo R.
      🤖 **AUTONOMOUS** — found by the menu disks ([D-MENUDISKS](../open/D-MENUDISKS.md)).
      ✅ **CLOSED 2026-12-30**: the statements of dos2.rom return through the inter-slot call, as those of the disk ROM do, and page 0's subslot stays the RAM's after a start, as on the FS-A1GT and an MSX-DOS 2.20 cartridge. Check: `make subslot-acceptance`.
