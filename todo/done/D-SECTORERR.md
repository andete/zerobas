- [x] **D-SECTORERR — RDABS and WRABS from BASIC gave no error when the disk failed**
      🎚️ TIER 4 — reason: a BASIC program that reads or writes sectors through `$F37D` did not notice a protected, bad or missing disk.
      🤖 **AUTONOMOUS** — On the six originals such a call ends in BASIC's error 68, 69 or 70, which `ON ERROR` catches. Ours came back with DSKIO's code in A.
      ✅ **CLOSED 2026-12-30**: `abs_err` ([disk/fat.asm](../../disk/fat.asm)) raises it as the other calls do; ten cases as on the originals ([diskphys_probe.py](../../probes/disk/diskphys_probe.py)).
