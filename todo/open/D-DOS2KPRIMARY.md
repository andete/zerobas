- [ ] **D-DOS2KPRIMARY — the DOS 2 kernel stays with the mapper in page 3; kernel 2.20 moves to the largest one**
      🎚️ TIER 4 — matters for an MSX2 with 64 KB of mapped RAM inside and a larger memory cartridge.
      🤖 **AUTONOMOUS** — evidence/dos2k_map_220_two.out: with 128 KB inside and a 1 MB cartridge 2.20 makes the cartridge
      the primary mapper, and page 3 is in it from then on. Ours keeps the mapper of page 3 and needs 128 KB there; it uses the
      other mappers for programs and the RAM disk (disk2/rom.asm, `others`). So a machine with 64 KB inside starts DOS 2 with
      2.20 and not with ours. To do: at the start pick the largest mapper, copy page 3 to it and go on there. Not measured
      yet: which one 2.20 takes when two are equally large, and what it does with the stack during the move.
