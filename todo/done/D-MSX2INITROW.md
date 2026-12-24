- [x] **D-MSX2INITROW — a cartridge's INIT finds the cursor on row 2 on our MSX2 and MSX2+, row 1 on the real ones**
      🎚️ TIER 6 — text printed by a cartridge without its own CLS starts a line lower.
      🤖 **AUTONOMOUS** — measured on the NMS 8250, FS-A1, FS-A1WX and FS-A1GT: CSRY 1, CSRX 1, SCREEN 1.
      The MSX1 row (15 on the VG-8020 and the CF-3300) is right.
      ✅ DECIDED 2026-12-24 (Joost): the cause is C-BIOS's line "Init ROM in slot: n" in front of each INIT. A machine with a BASIC
      does not print it; C-BIOS without one keeps it, so the MSX2 and MSX2+ staging machines, which have no BASIC, stay as they are.
      Built: `WITH_BASIC` in cbios/src/main.asm, set for the images of the small BASIC (tools/loader_rom.py; the full BASIC never
      had the line). There a cartridge's INIT finds row 15, as on the VG-8020. The images without a BASIC are unchanged, byte for byte.
      C-BIOS hears of it with the first release after 0.36 that brings a BASIC, not before.
