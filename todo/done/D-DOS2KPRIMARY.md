- [x] **D-DOS2KPRIMARY — the DOS 2 kernel stays with the mapper in page 3; kernel 2.20 moves to the largest one**
      🎚️ TIER 4 — matters for an MSX2 with 64 KB of mapped RAM inside and a larger memory cartridge.
      🤖 **AUTONOMOUS** — evidence/dos2k_map_220_two.out: with 128 KB inside and a 1 MB cartridge 2.20 makes the cartridge
      the primary mapper, and page 3 is in it from then on. Ours keeps the mapper of page 3 and needs 128 KB there; it uses the
      other mappers for programs and the RAM disk (disk2/rom.asm, `others`). So a machine with 64 KB inside starts DOS 2 with
      2.20 and not with ours. To do: at the start pick the largest mapper, copy page 3 to it and go on there. Not measured
      yet: which one 2.20 takes when two are equally large, and what it does with the stack during the move.
      ✅ **DONE** 2026-12-27: `pickmap` and `tomapper` in [disk2/rom.asm](../../disk2/rom.asm). Measured on 2.20 with 17 combinations of machine and cartridges
      ([dos2k_primary_220.out](../../evidence/dos2k_primary_220.out)): the largest mapper; of two equal ones the one in the lowest slot, also when page 3 is in the other; pages 2 and 3 go
      along, the stack in them. Ours gives the same rows (`make dos2-check-primary`). Found on the way and repaired: every mapper besides the primary one lowers `HIMEM` and the free
      memory by 8 bytes, and `$F34B` is 0 until a disk is started. On a turbo R the machine's own memory stays the primary one. And MSX-DOS did not start at all
      with the primary mapper in a slot without secondary slots, such as a memory cartridge: page 0 stayed the BIOS (`page0` in [disk2/boot.asm](../../disk2/boot.asm)).
