- [x] **D-FMAKEFREE — FMAKE over an existing file leaked its clusters; read-only writes measured (no barrier)**
      🎚️ TIER 2 — a happy-path difference: every FMAKE or COMMAND COPY onto an existing name lost the old file's
      clusters, so the disk filled up with allocated clusters no file owned.
      🤖 **AUTONOMOUS** — found while measuring read-only writes for Joost (2026-12-18).
      📏 **MEASURED (2026-12-18, [AE_rowrite.out](../../evidence/AE_rowrite.out), [rowrite_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/rowrite_probe.py),
        [rowrite.asm](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/rowrite.asm)):** on the CF-3300 read-only (01h) stops no write: FOPEN + WRSEQ,
        FOPEN + WRRND, FREN, FMAKE and COMMAND's COPY onto a read-only file all succeed (A 00h). Writes and FREN keep
        the 01h; FMAKE and COPY leave attribute 00h. Ours the same in every row. But after FMAKE over R2.TXT and COPY
        onto R6.TXT ours had 2048 bytes (two clusters) less free than the CF-3300: bdos_create_body went straight to
        fat_dir_create, which re-made the entry in place with first cluster 0 and left the old chain allocated.
      ✅ **FIXED (2026-12-18):** fmk_dir (basic/fat-prim-body.inc, falls into fat_dir_create) frees the old file's
        chain first with ff_free, fat_delete's find-and-free half split out of it (basic/fat-delete-body.inc). Room:
        hk_errp's "Bad " string moved before $5C11. After: every row SAME, free space included; BDOS acceptance,
        Disk BASIC acceptance, dossession, dosbasic, FAT error disposition, Disk BASIC COPY, the hidden-file probe
        and the unit tests all pass.
