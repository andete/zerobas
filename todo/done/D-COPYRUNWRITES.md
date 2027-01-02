- [x] **D-COPYRUNWRITES — WRBLK run writes (one DSKIO per run), parked until the disk ROM has the bytes**
      🎚️ TIER 5 — on-par speed (filed 2026-12-12). Low priority: COPY of 32 KB is 23.5 s against the CF-3300's 21.8 s,
      🤖 **AUTONOMOUS** — the room was found (carve pass 6).
      close enough (Joost 2026-12-12).
      [`wrrun_parked.patch`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/wrrun_parked.patch) (on b9ca94a39): wr_run writes whole sectors
      straight from the DTA with one DSKIO per run, extending the chain as it goes. Measured on a scratch build with
      FORMAT stubbed for room: COPY 17.0 s, the copy byte-identical, data writes 6.4 s (13 s per-sector). Needs ~79 B
      in the $75A5 region. Pick up when bytes turn up. D-STAGEERAFNK freed 33 B, but in the $5FE5 pad, outside the $75A5 region:
      usable only by moving routines there (still ~46 B short); HOKVLD stays (the disk ROM's job).
      Before committing: re-run the unit tests and the acceptances wrblkalt, copy, catcopy, p1dta, fdcdi, dskio; check
      the data-write count is 64 (one per sector) in the FDC trace. Context: D-COPYMOTOR's parked section.
      ⚖️ Joost (2026-12-12, after C-BIOS asked whether rom-4 can get back toward rom-2's openMSX-only 7.6 s): keep it low
        priority.
      ✅ **DONE 2026-12-18:** applied by hand on the current code once carve pass 6 freed the room (81 B; the $75A5
        pad 114 -> 33 B). COPY of 32 KB: 17.5 s on the CF-3300 with our disk ROM, 15.5 s on C-BIOS, the CF-3300's own
        21.8 s; byte-identical ([AE_copy_runwrites.out](../../evidence/copyruns/AE_copy_runwrites.out)). The unit
        tests (the harness now plays a multi-sector write as one write a sector) and wrblkalt, copy, catcopy, p1dta,
        fdcdi, dskio, bdos, seqmix, dout, asavechan, dossession, diskbasic, eofcas pass.

