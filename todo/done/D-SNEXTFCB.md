- [x] **D-SNEXTFCB — Two searches with SFIRST and SNEXT from BASIC mixed up their names**
      🎚️ TIER 5 — a program that runs two searches at once.
      🤖 **AUTONOMOUS** — Through `$F37D`, SNEXT goes on with the FCB of the last SFIRST and does not look at DE. Ours took the FCB at DE.
      ✅ **CLOSED 2026-12-30**: the FCB of the last SFIRST is kept in `$F307`, inside the cells the originals write at an SFIRST; under MSX-DOS the FCB at DE counts, on ours and on the originals ([both](../../evidence/bdosprot_probe.out)).
