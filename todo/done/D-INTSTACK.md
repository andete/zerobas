- [x] **D-INTSTACK — An interrupt takes 56 bytes of stack on our machines with a drive, 48 on the originals**
      🎚️ TIER 2 — reason: a program that gives its stack just enough room is overwritten.
      🤖 **AUTONOMOUS** — measured with an own stack during 5 seconds, `BASIC` idle and after a disk access: NMS 8250, NMS 8255, HB-F700P, HB-F900, CF-3300, FS-A1WSX 48, VG-8020 with HBD-F1 38; ours 56 with the drive built in, 48 with the drive cartridge.
      ✅ **CLOSED 2026-12-29**: the disk ROM's timer routine works in the second register set instead of saving four pairs: 48 ([intstack_probe.out](../../evidence/intstack_probe.out)).
