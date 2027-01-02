- [ ] **D-RDSLTTIME — RDSLT takes a third longer than on the originals**
      🎚️ TIER 5 — a program that reads much through `RDSLT` runs slower; nothing is known to break.
      🤖 **AUTONOMOUS** — measured with a cartridge of our own, one call that reads the cartridge in an unexpanded slot: 428 clock cycles on the VG-8020, CF-3300, NMS 8250, HB-F700P and FS-A1WSX,
      570 here on an MSX1 and 626 on an MSX2. To RAM in an expanded slot ours is the faster one on most machines (1229 to 1285 against 1467 to 1539).
      Left: a shorter way for an unexpanded slot in `cbios/src/slot.asm`, with the registers it returns kept as they are (`calsltflags_probe.py`, the spec pages of RDSLT and WRSLT). Room in the MSX1's main ROM is 23 bytes.
