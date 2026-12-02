- [ ] **A DSKIO WRITE PAST THE LAST CYLINDER: THE CF-3300 ANSWERS A = 8 (RECORD NOT FOUND) AFTER A LONG WAIT, ZEROBAS A =
      2 (NOT READY) AT ONCE (D-DSKIOCYLW, found 2026-12-02 by D-DISKCONTRACT gap 3's PHYDIO write rows).**
      🎚️ TIER 6 — every error: a write to a sector the disk does not have.
      🤖 **AUTONOMOUS** — black box against the CF-3300.
      📏 phydioerr-acceptance's new row `write_far` (PHYDIO, a 1-sector WRITE to sector 2000 of the 720 KB test disk):
      the CF-3300 [R F 1 A 8 B 1] -- only with a 60 s window: within the probe's usual 25 s it gave NO reading, so the
      answer takes long (seeks / retries) ([`AE_g3_writefar_cf.out`](../../scratchpad/AE_g3_writefar_cf.out)); zerobas [R F 1 A 2 B 1] at once. D-DSKIOCYL
      (2026-11-26) made dskio_head answer 2 for a track >= 80 -- measured on READS, where the CF-3300 says 2; its WRITE
      there says 8. PINNED in disk_probe_phydioerr.py's KNOWN (both readings), RUN_GAP 60 s for the row.
      ➡️ dskio_head's track >= 80 rule split by direction (a write: 8), measured as a READ / WRITE pair; and whether the
      CF-3300's long wait matters (a program's DISKVE handler sees the same code either way: BDOS-level row to add).
