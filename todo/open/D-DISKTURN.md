- [ ] **D-DISKTURN — On an MSX2 `SAVE`, a new file and `BLOAD` wait for turns of the disk; `DSKF` is slow everywhere**
      🎚️ TIER 4 — speed; every statement works (filed 2026-12-27).
      ⛔ **BLOCKED** — it is in the disk ROM, whose source stays untouched until the branch `dos2-kernel` is in main.
      Measured from four start moments each ([`diskstmtspeed_probe.out`](../../evidence/diskstmtspeed_probe.out)). NMS 8250 against our MSX2: plain
      `SAVE` 1.8 and 2.5 seconds, six times `OPEN FOR OUTPUT` and `CLOSE` 6.9 and 7.8, `BLOAD` of 4 KB 1.0 and 1.5. The same disk ROM in our MSX1
      takes 1.8, 5.6 and 0.8, less than the CF-3300. So something on the MSX2 is just too late for the next sector and waits a turn (0.2 seconds);
      a guess: calls between slots cost more there, as its RAM is in a sub-slot. Measure next: the turns between the sector commands of one `SAVE`.
      `DSKF(0)` takes 0.14 seconds on both of ours and 0.09 on both real machines. The other statements are as fast or faster.
