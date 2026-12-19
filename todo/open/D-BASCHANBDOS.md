- [ ] **D-BASCHANBDOS — Disk BASIC's file channels as FCB clients of the kernel, as the CF-3300's**
      🎚️ TIER 2 — the disk ROM's room (D-BUFINTEMPLATE needs ~190 B) and one file engine instead of two.
      🤖 **AUTONOMOUS** — slice by slice, each checked against the Disk BASIC suites and the CF-3300.
      🧭 **JOOST 2026-12-19:** "yes" to moving BASIC's channels onto the kernel's FCB functions, PRINT# / INPUT#
        through WRBLK / RDBLK first.

      **MEASURED (evidence/AE_basbdos.out, AE_basbdos_regs.out; entry counts and registers at the kernel's
      entries, the FCB and DTA in RAM):** the CF-3300's Disk BASIC keeps an FCB in each file block and the 256 B
      buffer as the DTA, record size 1 (the random record is a byte offset).
        - OPEN: SFIRST on a scratch FCB, then FMAKE (OUTPUT, random) or FOPEN (INPUT, APPEND).
        - PRINT#: WRBLK HL = 256 per full buffer; CLOSE writes the rest (WRBLK HL = the fill), then FCLOSE.
        - INPUT#: RDBLK HL = 256 per buffer.
        - APPEND: RDBLK of the last block (A = 1, HL = what was there), the block rewritten by WRBLK from there.
        - PUT / GET: record size := LEN, RR := the record number - 1, WRBLK / RDBLK HL = 1.
      Ours: the channels already hold FCB rows, but write / read / GET / PUT / OPEN / CLOSE go to the FAT layer
      by a path of their own (dout_write, dwr_copy, fat_rand_get / put, frnd_*, frl_*, fat_dir_create / update).

      ➡️ NEXT: slice 1, PRINT# / CLOSE through wrblk_body and FCLOSE; INPUT# through RDBLK.
