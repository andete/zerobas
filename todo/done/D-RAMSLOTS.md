- [x] **D-RAMSLOTS — MSX-DOS disk in the drive: the machine hangs with less than 64 KB, or with the RAM in two slots**
      🎚️ TIER 2 — machines of 16, 32 or 48 KB, and 32 KB plus a RAM cartridge, are common MSX1 machines; starting with an MSX-DOS disk hangs there.
      🤖 **AUTONOMOUS** — the cause and the originals' rule are known.
      WHAT: the VG-8020 with the disk ROMs of the HBD-F1 and the NMS 1200, its RAM laid out in other ways: with 32 or 48 KB Disk BASIC starts; with RAM for pages 0-1 in
      another slot or subslot than pages 2-3 MSX-DOS runs. Ours hangs in both cases. Without an MSX-DOS disk all is well.
      Cause: `set_ramad` ([disk/init.asm](../../disk/init.asm)) puts page 3's slot in all four cells RAMAD0-3, and `dos_go` starts MSX-DOS without looking.
      Rule, measured ([evidence/ramslots_ref.out](../../evidence/ramslots_ref.out), and on five originals with extra RAM): pages 0 and 1 each get the lowest slot, then subslot,
      with RAM there; pages 2 and 3 stay where the BIOS put them. No RAM in page 0 or 1: the boot sector is called once, with Cy = 0 only, and BASIC starts.
      Test: [probes/disk/sharedslot_probe.py](../../probes/disk/sharedslot_probe.py) (16 layouts, 9 machines with a session).
      ✅ **CLOSED 2026-12-30**: `set_ramad` looks for the RAM of pages 0 and 1 as the originals do (`ram_low_tmpl`, disk/runtime.asm, run in the bridges' RAM block), and `dos_go` starts no
      MSX-DOS without RAM in both. 16 layouts and 9 machines: 0 differ. Room (76 bytes): ten repeats became calls, and `tools/placer.py --need` moved 53 routines.
