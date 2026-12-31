- [x] **D-VERIFYSPEED — With VERIFY on, the disk ROM reads back sector by sector: a turn of the disk for each**
      🎚️ TIER 4 — reason: speed only; VERIFY is on when a machine with our disk ROM starts.
      🤖 **AUTONOMOUS** — Joost 12-31: "this needs proper investigation and implementation".
      Measured: 16 KB takes 7.3 s with the read-back and 0.9 s without. Panasonic's driver (TC8566AF chip) always reads back, whatever VERIFY says, and takes 2.5 s.
      The CF-3300 has a chip of our type and reads everything back too, but the whole stretch at once: `W2 … W5` (31 sectors), then `r2 … r5` in 1.1 s. So the order is what costs, not the chip.
      - Do it as the CF-3300: DSKIO writes all the sectors of the call, then reads them all back. The disk ROM is full, so the room has to be found.
      ✅ **CLOSED 2026-12-31**: DSKIO writes all the sectors of the call and then reads them all back, in the CF-3300's order. 16 KB with VERIFY on: 7.3 s became 1.7 s.
