- [x] **D-LONGLOAD — `LOAD` of a long program from disk: is it as fast as on the CF-3300**
      🎚️ TIER 5 — speed.
      🤖 **AUTONOMOUS** — Short programs load faster than on the CF-3300: 1.2 seconds against 1.6 ([diskstmtspeed_probe.out](../../evidence/diskstmtspeed_probe.out)). In November a program of 14 KB took as long as there, but each byte beyond that 1.6 times as long. Since then `LOAD` reads the whole file in one call and misses fewer turns of the disk, and long programs were not measured again.
      Left: add a program of 14 KB and one of 20 KB to [diskstmtspeed_probe.py](../../probes/disk/diskstmtspeed_probe.py). Close this when they are not slower.
      ✅ **CLOSED 2026-12-30**: 14 KB loads in 1.1 seconds against 1.9 on the CF-3300 and 1.5 on the NMS 8250, 20 KB in 1.1 against 2.0 and 1.6. Both are rows of the probe now.
