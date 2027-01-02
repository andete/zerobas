- [x] **D-SHORTCHAIN — A file whose chain is shorter than its size gives bytes past the chain's end**
      🎚️ TIER 6 — a damaged disk (filed 2026-12-26).
      🤖 **AUTONOMOUS** — [`cluster1_probe.py`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/cluster1_probe.py), SHORT.TXT: the directory says 1100 bytes, the chain holds one
      cluster (1024). The CF-3300, the NMS 8250 and the HB-F700P stop at 1024; ours gives 76 more bytes, the last cluster's first ones again.
      A second read past the chain's end finds +28 (the last cluster) with the wanted index (disk/kernel-errtext.asm, k47b2_at).
      ✅ **CLOSED 2026-12-28**: reading ends where the chain does, as on three originals: `LINE INPUT` stops at 1024 bytes, `GET` and `INPUT$` behind it are
      error 55 (evidence/cluster1.out, and probes/disk/disksweep_cases.py, `sectors`, on four generations). Two answers stay different, both kinder to the
      file: a `COPY` of it has the 1024 bytes that exist, where the originals give it the size 1100 too; and `OPEN ... FOR APPEND` writes behind
      the 1024 bytes in a new cluster, where the originals write over the last 256 of them.
