- [ ] **D-BLKSECCACHE — RDBLK / WRBLK keep the last sector, as the CF-3300: GET and PUT at its speed**
      🎚️ TIER 3 — speed (the charter's "incl. speed"); Disk BASIC's GET / PUT and MSX-DOS programs alike.
      🤖 **AUTONOMOUS** — measure first, then the kernel's block I/O.

      📏 **MEASURED (evidence/AE_printspeed.out, after D-BASCHANBDOS slice 2):** 100 GETs of 32 B take 21.7 s
        on ours, 3.3 s on the CF-3300: about one disk revolution (0.22 s) each, so our RDBLK reads its sector
        from the disk on every call, the record in the sector it read last included. 100 PUTs: 5.24 s, the
        CF-3300 4.15 s (3.64 s before slice 2, when the old record engine held the sector between PUTs).
      ➡️ NEXT: count the FDC sector commands per GET / PUT on both machines (the CF-3300's are I/O ports: a
        black box), then decide where a clean last-read sector is kept (FAT_DBUF already holds a dirty one:
        dbuf_chk).
