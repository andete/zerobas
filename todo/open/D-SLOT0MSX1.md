- [ ] **D-SLOT0MSX1 — MSX1: RDSLT and WRSLT into page 0 of another subslot of slot 0 hang**
      🎚️ TIER 5 — reason: only a machine with the BIOS and RAM in one slot, and a program that reads RAM under the BIOS by a slot call.
      🤖 **AUTONOMOUS** —
      On a CF-3300 whose RAM was moved to slot 0's subslots both calls work
      ([slot0calls_probe.out](../../evidence/slot0calls_probe.out)); the MSX2 and up have it (cbios/src/slot0.asm). The MSX1's main ROM has about
      68 bytes left and that code takes about 85, 24 of them in page 1. `CGPNT` with a font there needs it too (probes/basic/answers/font_ram.bas).
