- [ ] **D-CARTSCAN — A cartridge that starts at $8000 never starts, and SLTATR stays empty**
      🎚️ TIER 1 — a program that does not start.
      🤖 **AUTONOMOUS** — measured on both references with our own test cartridges; the code is in C-BIOS.
      Measured 2026-12-23, VG-8020 and CF-3300 alike, a header `AB` at $4000 or $8000:
        - INIT at either address is called. Ours only calls the one at $4000.
        - SLTATR ($FCC9, 64 bytes: slot, subslot, page) gets $20 for a STATEMENT word, $40 for DEVICE, $80 for TEXT. Ours leaves it 0.
        - TEXT at $4000: the CF-3300 marks it and boots to its prompt; the VG-8020 marks nothing and has TXTTAB 0. Not a case to copy.
      What follows from the empty table:
        - `CALL name` asks only the disk ROM. MS-BASIC asks each slot with a STATEMENT word, so an extension's `CALL` works there.
        - `OPEN "name:"` never asks a DEVICE cartridge.
        - The place of a BASIC-program cartridge is kept in the crunch buffer (BROM_TEXT). $7D31 runs a second time when a program
          restarts Disk BASIC (MemMan's installer does), and the buffer then holds a program line: `Syntax error in 32896`.
      ➡️ PLAN: C-BIOS's `search_roms` (cbios/src/main.asm) does all of this and is in the same ROM. BASIC calls it for the slots after its
        own, without its messages, and basic/island-font.asm's own scan goes. brom_run and CALL then read SLTATR. The small BASIC the same.
