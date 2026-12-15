- [x] **D-CALLFORMAT — CALL FORMAT writes nothing: diskbasic's CALL FORMAT row is red**
      (Found 2026-12-13 by the batch-6 recording run; this row ran only in the FULL battery, last run 12-07.)
      🎚️ TIER 1 — happy path: formatting a blank disk from BASIC writes a usable disk.
      🐞 DEFECT — `make diskbasic-acceptance ONLY="CALL FORMAT"` on the disk repack machine: after the dialogue
      (menu choice 4 = 720K, 2 = 360K) the image is still all $E5: BPB[11:28] and the FAT head read e5..., T.DAT=None.
      FORMAT from MSX-DOS (`make dskfmt-acceptance CHOICES=4`) passes on the same tree, and the same red shows on
      openMSX 21.0-533, so neither the formatter's core nor the emulator upgrade is the cause by that reading.
      🤖 **AUTONOMOUS** — bisect with the probe (probes/disk/disk_probe_format.py via the ONLY row) from the
      2026-11-10 commit that added it (9cbf8a0b4) to HEAD; then fix forward, or say why the probe is wrong.
      ✅ FIXED (2026-12-15): bisected to 45313e9d3 (D-COPYMOTOR). br_pnin called br_x55 at its RAM address
      (INT_H_HIRAM + n), but bios_in and dos_clear_screen run br_mainin_tmpl from the ROM under BASIC, where
      that RAM is BASIC's: the drive key's CHGET went into BASIC's RAM. br_pnin now broadcasts S and P in a
      two-pass loop of its own (+1 B). CALL FORMAT row PASS; all 30 local disk / MSX-DOS suites green.
      Fix forward of 848261844's red recorded-a run (clearclose's himem row): the shorter br_pnin moved WA_SEG
      from $DEC8 to $DEC7; one spare byte puts it back. The underlying overlap is D-WASEGHIMEM.
      The spare byte is gone again: the real defect was CLEAR leaving the relocated blocks' mode bytes (D-WASEGHIMEM).
