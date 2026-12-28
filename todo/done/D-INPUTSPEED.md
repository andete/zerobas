- [x] **D-INPUTSPEED — INPUT$ from a disk file at the CF-3300's speed**
      🎚️ TIER 3 — speed (the charter's "incl. speed").
      🤖 **AUTONOMOUS** — measure first (FDC commands with machine_info time, both machines), then the byte path.

      📏 **MEASURED (2026-12-19, evidence/AE_printspeed.out, wall time):** read16k (INPUT$ of a 16 KB file) ours
        33.3 s, the CF-3300 26.8 s. The only row of the four where ours is slower (write16k 27.6 / 35.4, put100
        4.4 / 8.0, get100 2.7 / 3.9). FDC reads are one per sector on both since D-BLKSECCACHE's GET fix, so the
        gap is per byte (BASIC's INPUT$ loop through the channel's byte reader) or revolutions lost between reads.
      ➡️ NEXT: time the FDC reads on both (evidence/blkseccache_fdc_probe.py@75c35e018's machine_info time log): equal gaps
        between reads -> per-byte CPU; longer gaps on ours -> missed revolutions.
      📏 **PLACED (2026-12-19):** not the disk. Ours was faster than the CF-3300 one byte per call (2000 x
        INPUT$(1): 13.3-14.4 s against 17.9 s) and slower inside INPUT$(100): about 2.0 ms a byte against 1.7.
        A PC sample of our own ROMs over the read put about 30% in dout_blk and its helpers: each byte looked the
        channel's block up four times (din_peek's din_held, din_fetch's dout_pos and rnd_rec, din_take's
        din_held), each a divide of IX's offset by 37.
      ✅ **FIXED (2026-12-19):** din_peek looks the block up once and hands +3 to din_fetch, which steps to +6 and
        +9 from it; H.INDS consumes the byte through the cell din_peek returns. evidence/AE_printspeed.out:
        read16k 33.11 -> 26.64 s (CF-3300 26.83); get100 2.07 s (3.93). The largest share left is the wait for
        each sector to come under the head (xb_go's poll, about 18%), not CPU work. Room 596 -> 585 B
        (din_fetch moved to the $5C11 region).
