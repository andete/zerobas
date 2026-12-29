- [ ] **D-LONGLOAD — `LOAD` of a long program from disk: is it as fast as on the CF-3300**
      🎚️ TIER 5 — speed.
      🤖 **AUTONOMOUS** — Short programs load faster than on the CF-3300: 1.2 seconds against 1.6 ([diskstmtspeed_probe.out](../../evidence/diskstmtspeed_probe.out)). In November a program of 14 KB took as long as there, but each byte beyond that 1.6 times as long. Since then `LOAD` reads the whole file in one call and misses fewer turns of the disk, and long programs were not measured again.
      Left: add a program of 14 KB and one of 20 KB to [diskstmtspeed_probe.py](../../evidence/diskstmtspeed_probe.py). Close this when they are not slower.
