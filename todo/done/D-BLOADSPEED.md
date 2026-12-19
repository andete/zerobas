- [x] **D-BLOADSPEED — BLOAD about 2.4x and BSAVE about 1.3x slower than the CF-3300: one revolution per sector**
      (Found 2026-12-11 by D-FULLRED.)
      🎚️ TIER 3 — speed; the bytes are right.
      🤖 **AUTONOMOUS** — but the room is the disk ROM's: about 50 B, none free today.
      📏 **MEASURED** ([AE_chanspeed.out](../../evidence/AE_chanspeed.out)), 4 KB: BLOAD 2.54 s / CF-3300 1.08 s,
        BSAVE 4.78 s / 3.59 s. Ours reads or writes one data sector per revolution (0.22 s apart); the CF-3300 takes
        the next sector as it passes (0.02 s). Our per-byte path (BLOAD: fat_io_getbyte; BSAVE: dout_put) takes
        longer than a sector's gap.
      🧭 JOOST 2026-12-11: "bsave seems fast enough"; BLOAD left as a known difference for the disk ROM release.
      ➡️ When picked up: a block copy per sector (ldir from FAT_DBUF, or LOAD's in-place reads, hdl_direct) for a RAM
        destination. The acceptance is loaddi's bload row near the CF-3300's 59 jiffies (146 today).
      ✅ **DONE for BLOAD (2026-12-19, D-BASDUP slice 5a).** BLOAD reads its body with ONE RDBLK straight to the
        start address, as the CF-3300 (evidence/AE_loadregs.out); RDBLK takes the whole sectors in place. 4 KB: 0.94 s,
        the CF-3300's 0.94 s (evidence/AE_loadspeed.out; was 2.54 s). BSAVE's 1.3x (Joost: fast enough) goes with
        D-BASDUP slice 5b, SAVE / BSAVE on WRBLK.
