- [ ] **D-KWPROVEN — Which words change the same RAM cells as the original: measure again**
      🎚️ TIER 4 — RAM usage.
      🙋 **NEEDS-JOOST** — (the question is at the end) `make kwram` runs each word's test program here and on the VG-8020 and compares free memory and the documented work-area cells. No word passes both yet (0 of 160 on [tier-status.md](../../docs/tier-status.md)), but that is from 2026-12-15, before BASIC's cells went to the originals' places.
      Left: run it, refresh the page, and make one small item for each cause that still fails a group of words.
      Seen 2026-12-30: `make kwram` no longer runs. Since 2026-12-29 [statesweep.py](../../evidence/statesweep.py) compares the whole documented work area, the free-memory pointers included, after 2,079 statements with six originals on every push, and finds no difference. Question: may the page's RAM column come from that comparison instead of `kwram` (whose row type Joost set on 2026-09-30), and may `kwram` go?
