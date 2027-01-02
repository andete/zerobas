- [x] **D-DOSSTANDIN — A `MSXDOS.SYS` that is not Microsoft's is started again and again**
      🎚️ TIER 6 — every edge; no real program is known to do this.
      🤖 **AUTONOMOUS** — Our own test program in place of `MSXDOS.SYS` calls `$F37D` and then `$0005`, where nothing has been put yet. Ours started it again every 3.6 seconds, the CF-3300 once. With the same disk ROM and C-BIOS 0.34 it was started once, so the cause was in the main ROM.
      At the start `DE` was 1 on ours and 0 on the CF-3300.
      Measured until 2026-12-13; the main ROM is another one since. First run [dosstandin_probe.py](../../probes/disk/dosstandin_probe.py) again, with a row for the two calls in this order, and close this when it starts once.
      ✅ **CLOSED 2026-12-30**: started once now, as on five originals ([the recording](../../evidence/dosstandin_probe.out)); `make dosstandin-acceptance` keeps it so. `DE` at the start is still 1 on ours and 0 there: what a block read leaves in a working register, which stays as it is ([D-F37DREGS](../open/D-F37DREGS.md)).
