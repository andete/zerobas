- [x] **D-DISKTURN — `DSKF` takes 0.14 seconds, on real machines 0.09**
      🎚️ TIER 6 — speed; the answer is right (filed 2026-12-27).
      🤖 **AUTONOMOUS** — needs about 25 bytes in the piece of `disk.rom` before $77B8, which has none to spare.
      ✅ **Turns of the disk, 2026-12-27.** `SAVE`, a new file and `BLOAD` lost turns on the MSX2, and now and then on the MSX1. The guess filed here
        first (calls between slots) was wrong. An interrupt between two sectors, or one that met a sector's first byte, came too late for the
        sector: 0.2 seconds each time ([`diskwait_probe.out`](../../evidence/diskwait_probe.out)). Interrupts now stay off over the sectors of
        a transfer, and the wait lets one in only after 4.4 ms. Every disk statement but `DSKF` takes as long as on the CF-3300 and the NMS 8250 or less, within
        half a turn, from eight positions of the disk ([`diskstmtspeed_probe.out`](../../evidence/diskstmtspeed_probe.out)).
      Left: `fcf_count` (basic/fat-prim-body.inc) looks up the image and the disk's size again for each of the 713 clusters, about 580 clock ticks
      each. A loop that walks the image by a pointer would need about half.
      ✅ **CLOSED 2026-12-28**: the free clusters are counted by a pointer over the FAT, two entries in three bytes: `DSKF` 0.03 seconds, on the
        CF-3300 and the NMS 8250 0.09. Measuring it again showed that 794bc8821 had made every write lose one to three turns of the disk: the FAT's
        sectors went out one call each, and each call had become a millisecond longer. Each copy now goes out in one call, as on the CF-3300.
        `make diskspeed-acceptance` keeps the times.
