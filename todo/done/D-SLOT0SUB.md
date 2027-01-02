- [x] **D-SLOT0SUB — An MSX2 with its sub-ROM in slot 0-1, 0-2 or 0-3 does not start**
      🎚️ TIER 2 — about twenty real MSX2 models are laid out so (Sony HB-F500, HB-G900, National FS-4600F, Victor HC-90, Yamaha YIS-805), several with the RAM in 0-2 too.
      🤖 **AUTONOMOUS** — in cbios/src/slot.asm.
      WHAT: a call into page 0 of another subslot of the BIOS's own slot switches the caller away; `calslt`'s note says it fails. An NMS 8250 with its ROMs, RAM and drive moved to the same nine
      layouts starts in all of them (screens only). Ours, 2026-12-30: black screen with the sub-ROM in 0-1, `MEMORY NOT FOUND` with the RAM in 0-1 and the sub-ROM in 0-3.
      TO DO: how the originals' calls behave there for a program (RDSLT, WRSLT, CALSLT, EXTROM to page 0 of 0-1: results, interrupts), then ours. The turbo R's main ROM has one way already (`slot0_access`).
      Test: the layouts as machine files, as [sharedslot_probe.py](../../probes/disk/sharedslot_probe.py) makes them.
      ✅ **CLOSED 2026-12-30**: slot.asm stands at the same address in the main ROM and the sub-ROM, so a call between them goes on in the other copy; RDSLT and WRSLT to page 0 of slot 0's
      other subslots run from page 1 (cbios/src/slot0.asm); the sub-ROM's calls to BASIC have a way of their own there; a file on a device in slot 0-x is no longer taken for a disk's.
      Checked by `make sharedslot-acceptance` (five built-in layouts, and [slot0calls_probe.py](../../probes/disk/slot0calls_probe.py)). The MSX1's RDSLT and WRSLT: [D-SLOT0MSX1](../open/D-SLOT0MSX1.md).
