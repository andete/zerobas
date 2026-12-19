- [ ] **D-INPUTSPEED — INPUT$ from a disk file at the CF-3300's speed**
      🎚️ TIER 3 — speed (the charter's "incl. speed").
      🤖 **AUTONOMOUS** — measure first (FDC commands with machine_info time, both machines), then the byte path.

      📏 **MEASURED (2026-12-19, evidence/AE_printspeed.out, wall time):** read16k (INPUT$ of a 16 KB file) ours
        33.3 s, the CF-3300 26.8 s. The only row of the four where ours is slower (write16k 27.6 / 35.4, put100
        4.4 / 8.0, get100 2.7 / 3.9). FDC reads are one per sector on both since D-BLKSECCACHE's GET fix, so the
        gap is per byte (BASIC's INPUT$ loop through the channel's byte reader) or revolutions lost between reads.
      ➡️ NEXT: time the FDC reads on both (evidence/blkseccache_fdc_probe.py's machine_info time log): equal gaps
        between reads -> per-byte CPU; longer gaps on ours -> missed revolutions.
