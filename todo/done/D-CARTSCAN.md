- [x] **D-CARTSCAN — A cartridge that starts at $8000 never starts, and SLTATR stays empty**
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
      ✅ **2026-12-23, built, both BASICs**: `init` calls `search_roms_lp` from slot 1; the old scan and its copy of the cartridge's place are
        gone. SLTATR is as on both references in 9 of 10 cartridges; the tenth is TEXT at $4000, where ours does as the CF-3300. `CALL` asks each
        ROM with a STATEMENT word. Gate: `init` and `call` in `make basicrom-acceptance`. The small BASIC won 152 bytes (189 free).
        On the collection 6 of the 18 disks that ended differently now do as MS-BASIC, both MemMan disks among them.
      ✅ **2026-12-24, built: `OPEN "name:"`** (basic/extdev.asm). A cartridge with a DEVICE word is asked for the name and then called for every
        statement on the file as on both references: 68 statements, `evidence/devcart_probe.py`, gate `make devcart-acceptance`. Known
        differences: `FPOS` (D-FPOS), and `KILL` / `FILES` on such a name say Bad file name where the CF-3300 says Bad drive name.
