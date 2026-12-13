- [ ] **D-CALLFORMAT — CALL FORMAT writes nothing: diskbasic's CALL FORMAT row is red**
      (Found 2026-12-13 by the batch-6 recording run; this row ran only in the FULL battery, last run 12-07.)
      🎚️ TIER 1 — happy path: formatting a blank disk from BASIC writes a usable disk.
      🐞 DEFECT — `make diskbasic-acceptance ONLY="CALL FORMAT"` on the disk repack machine: after the dialogue
      (menu choice 4 = 720K, 2 = 360K) the image is still all $E5: BPB[11:28] and the FAT head read e5..., T.DAT=None.
      FORMAT from MSX-DOS (`make dskfmt-acceptance CHOICES=4`) passes on the same tree, and the same red shows on
      openMSX 21.0-533, so neither the formatter's core nor the emulator upgrade is the cause by that reading.
      🤖 **AUTONOMOUS** — bisect with the probe (probes/disk/disk_probe_format.py via the ONLY row) from the
      2026-11-10 commit that added it (9cbf8a0b4) to HEAD; then fix forward, or say why the probe is wrong.
