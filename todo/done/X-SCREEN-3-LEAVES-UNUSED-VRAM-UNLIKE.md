- [x] **SCREEN 3 leaves unused VRAM unlike the VG-8020**
      🎚️ TIER 6 — SCREEN 3's
      🤖 **AUTONOMOUS** — lifted from D-ENTRYTIERS; picked up by tier.
      $2000.. reads $00 on the VG-8020, $F1 on zerobas; the pattern area past
      $0600 differs too (paintbios_run11.out's off-grid s3_* rows found a border
      there on the VG-8020 only). Only a VPEEK of VRAM the mode does not use sees it.
      (Lifted out of D-ENTRYTIERS on 2026-11-23 when that umbrella closed.)
      ✅ **CLOSED 2026-12-27**: what stood at $2000 was the colour table of our start-up logo; it is wiped now
      ([`bootvram_probe.out`](../../evidence/bootvram_probe.out)). After sixteen mode changes all 16 KB are the same as the VG-8020's but for
      the letter shapes, which are C-BIOS's own.
