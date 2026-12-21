- [x] **D-PHYDIOREGS — PHYDIO / DSKIO return other F, C, DE and HL on zerobas**
      🎚️ TIER 6 — every edge (a machine-code caller reading PHYDIO's registers; filed 2026-11-20).
      🤖 **AUTONOMOUS** — docs/bios/PHYDIO.md (XDSK1_run2.out, XDSK2_run1.out, row D: the VG-8020 + NMS 1200 against
      zerobas's disk build). zerobas's H.PHYD ($FFA7) goes to its own DSKIO ($4010, disk/init.asm installs the hook), so
      the fix is DSKIO's -- the next region of the disk BIOS. ⚠️ ROOM: disk.rom's interior holes read 0 B free on
      2026-11-20 (`make basic-reloc`, tools/check_disk_walls.py): a carve first. Priced when picked up.
      The reference: a good transfer A 0, F $42, B 0, C $32, D / E = the entry A / F, HL as entered; a failure the
      same D / E / HL and C 0 (R-PD-READ, R-PD-WRITE, R-PD-FFFF, R-PD-PAST, R-PD-WPAST). zerobas: F $44, C and DE / HL
      working values (e.g. case D00: C $01, DE $0000, HL $0001; D02: DE $4F00, HL $05A0).
      ✅ **CLOSED 2026-12-21** — measured the CF-3300 on all 73 PHYDIO cases first (the page had only the VG-8020's
      NMS 1200): the two agree but for C after a good transfer ($3C on the CF-3300, $32 on the NMS 1200) and B after a
      write past the disk (the count as entered on the CF-3300). Not a style split, so the disk build follows the
      CF-3300. The $4010 entry is now `dskio_phy` (disk/kernel-errtext.asm): DE = the entry A / F, C $3C / 0, F $42 or
      by the code ($41 / $11 / $89), HL at the last sector attempted, as a direct DSKIO call on both references
      (docs/disk/DSKIO.md R-DI-HL). C-BIOS's PHYDIO keeps HL around H.PHYD (cbios-repack/phydio-keep-hl.patch, a
      C-BIOS inbox item to follow). PHYDIO.md gains row C (the CF-3300, zerobas judged there; D and E reference-only):
      every rule holds; evidence/XDSK1_cf3300.out .. XDSK6_cf3300.out and the XDSKIO*_cf1221.out runs ALL SAME.
