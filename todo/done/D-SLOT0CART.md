- [x] **D-SLOT0CART — With the BIOS in slot 0-0, a disk ROM or cartridge in 0-1, 0-2 or 0-3 is not started**
      🎚️ TIER 2 — a dozen real MSX2 models have their disk ROM there (Sony HB-F500, HB-G900, Victor HC-90, Yamaha YIS-805).
      🤖 **AUTONOMOUS** — the search for cartridges in cbios/src/main.asm.
      WHAT: an MSX1 with the BIOS in 0-0 and the disk ROM in 0-1 or 0-3 comes up without a disk system; a CF-3300 laid out so has it (screens only, 2026-12-30).
      Test: the layouts as machine files, as [sharedslot_probe.py](../../probes/disk/sharedslot_probe.py) makes them.
      ✅ **CLOSED 2026-12-30**: BASIC's search for ROMs starts at slot 0 on every generation. Checked by `make sharedslot-acceptance`.
