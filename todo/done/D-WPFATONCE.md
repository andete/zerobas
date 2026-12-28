- [x] **D-WPFATONCE — a refused FAT write stayed pending: COPY over a file on a write-protected disk asked twice**
      (Found 2026-12-18 while checking D-WPDEL's class: which operations leave the FAT changed after a refused write.)
      🎚️ TIER 4 — an error path.
      🤖 **AUTONOMOUS** — measure on the CF-3300.
      📏 **MEASURED (2026-12-18, [AE_wpover.out](../../evidence/AE_wpover.out), `wpabort_probe.py@75c35e018 --over`):** COPY SRC.TXT
        OLD.TXT over an existing 3000-byte OLD.TXT on a write-protected disk, each question A. The CF-3300's first write
        is the FAT (3 sectors from sector 1, the old chain freed), refused, A; its $50A9 at the warm start writes
        nothing: one question. Ours freed the chain in RAM, wrote the directory first (refused, A), then $50A9 wrote the
        changed FAT: a second question. With AE_wpabort_after.out (the aborted $50A9 write is not tried again) that is
        the CF-3300's rule twice: once a FAT write has been tried, whatever the answer, nothing is pending.
      ✅ **DONE (2026-12-18):** img_flush clears IMG_ST bit 7 BEFORE its write (it kept it on a failure, our choice in
        c25c9cb97, never measured); the failed transfer clears bit 0, so the next mount reads the disk's FAT, as the
        CF-3300 re-reads it at each command. A failed data or directory write still leaves FAT changes pending (the
        measured COPY case). imf_clean is now a plain img_flush call (-10 B); FMAKE over a file (fmk_dir) writes the
        freed FAT before the directory (+3 B). tests/test_img_flush.py follows the new rule. After: COPY, DEL and COPY
        over a file on the write-protected disk agree on every row (21).
