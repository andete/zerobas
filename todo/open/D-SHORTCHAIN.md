- [ ] **D-SHORTCHAIN — A file whose chain is shorter than its size gives bytes past the chain's end**
      🎚️ TIER 6 — a damaged disk (filed 2026-12-26).
      🤖 **AUTONOMOUS** — [`cluster1_probe.py`](../../evidence/cluster1_probe.py), SHORT.TXT: the directory says 1100 bytes, the chain holds one
      cluster (1024). The CF-3300, the NMS 8250 and the HB-F700P stop at 1024; ours gives 76 more bytes, the last cluster's first ones again.
      A second read past the chain's end finds +28 (the last cluster) with the wanted index (disk/kernel-errtext.asm, k47b2_at).
