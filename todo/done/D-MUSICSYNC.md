- [x] **D-MUSICSYNC — Take over C-BIOS's shorter FM BIOS and its single ROM for the cartridge**
      🎚️ TIER 6 — the same music either way; it makes the two copies one text again.
      ⛔ **BLOCKED** — until C-BIOS has the turbo R's waits (our patch 52) in its music.asm.
      C-BIOS's src/music.asm is 956 bytes without the voices where ours is 1,074, with the same chip writes in the same order. Its FM
      cartridge uses cbios_music.rom itself, so music_cart.asm can go. Test: the xfm pieces on the MSX2+, turbo R and cartridge machines.
      ✅ DONE 2026-12-24. fmbios.asm, music.asm and music_msxtr.asm are C-BIOS's, both ROMs are the same bytes, and the cartridge
      uses cbios_music.rom. The 33 pieces give the FS-A1GT's 401 lines on all four machines.
