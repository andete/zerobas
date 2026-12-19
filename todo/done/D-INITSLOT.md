- [x] **D-INITSLOT — As a cartridge on an MSX2 with Microsoft's BIOS the disk ROM took slot $3F: nothing installed**
      🎚️ TIER 1 — the disk ROM did not start at all on those machines (no Disk BASIC, no MSX-DOS).
      (Filed and fixed 2026-12-19, from C-BIOS's report while writing its 0.35 release note.)

      📍 **REPORTED:** the disk ROM as an openMSX extension (zerobas-disk / C-BIOS_Disk, slot 1, not expanded) on
        the Canon V-25 and the Panasonic FS-A1: DRVTBL 02 3F, HIMEM not lowered, FILES an Illegal function call,
        no A> from an MSX-DOS disk. The VG-8020 (MSX1) and C-BIOS's own MSX2 machines were fine. Same on
        cbios-disk-rom-4 and -5.
      📏 **MEASURED (registers at our own INIT entry, evidence/AE_initslot.out):** A = $3F on the V-25, FS-A1 and
        NMS 8220, where C = IYH = $01; the CF-3300's scan leaves A = C = $87 but IYH = $03; C-BIOS's scans
        A = C = IYH; zerobas BASIC's own scan A = IYH = $87 but C = $C0. Our INIT took its slot from A.
        C is the slot on every BIOS scan measured; neither A nor IYH is.
      ✅ **FIXED:** init_gate takes the slot from C, and zerobas BASIC's scan (basic/islands.asm) now leaves the
        slot in C as the BIOSes do. A first try with IYH fixed the MSX2 machines and broke the CF-3300 with our
        disk ROM (fmtdos / dskfmt: no MSX-DOS boot), which is how C was found. evidence/AE_initslot.out: the
        slot right in DRVTBL and HIMEM $DF93 on all eight hosts; MSX-DOS boots to A> on the V-25, FS-A1 and
        NMS 8220. disk/PROVENANCE.md §INIT rewritten.
