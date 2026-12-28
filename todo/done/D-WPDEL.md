- [x] **D-WPDEL — DEL on a write-protected disk asked a second time after Abort (a D-WPABORT2 regression)**
      (Reported 2026-12-18 by the companion DOS project, cmd_open_wp steps 13-16, on 2803f6fb2.)
      🎚️ TIER 4 — an error path, and a latent FAT corruption.
      🤖 **AUTONOMOUS** — measure on the CF-3300, fix the order.
      📏 **MEASURED (2026-12-18, [AE_wpdel.out](../../evidence/AE_wpdel.out), `wpabort_probe.py@75c35e018 --del`):** after the
        aborted COPY, `DEL SRC.TXT` on the write-protected disk: the CF-3300 reads the FAT and directory sectors 7-9,
        the write of sector 9 is refused, A, and its $50A9 at the warm start writes nothing: one question. Ours freed
        the chain in the RAM FAT image before the directory write, so $50A9 (since D-WPABORT2) wrote it: a second
        question. Before D-WPABORT2 the freed chain stayed pending and went out with the next good FAT write: a
        file still listed with its clusters free (corruption). BASIC's KILL had the same order.
      ✅ **DONE (2026-12-18):** fdel_one and fat_delete write the directory entry first and free the chain only after
        it succeeded (ffr_first, the chain fat_find found), then write the FAT. fdel_one no longer re-finds the entry
        (the walk came first only because it shares the sector buffer): -12 B there; fat_delete +3 B, paid by moving
        disk_crlf (3 B of data) below the FDC window. After: every row SAME, DEL asks once on both.
