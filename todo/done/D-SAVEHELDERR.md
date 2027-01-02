- [x] **D-SAVEHELDERR — SAVE as text that fails on another file's sector: 0 bytes where the originals leave 1**
      🎚️ TIER 6 — reason: the file is useless either way, and the error is the same.
      🤖 **AUTONOMOUS** — a sector of a file on a write-protected B: waits; `SAVE "A:S.ASC",A` gives error 68 on both. On the NMS 8255 the new file then has 1 byte and
      a cluster, on ours it is empty. Found by `random_baddisk.py`, pair 2b, seed 251.
      ✅ **CLOSED 2027-01-01**: the 1 byte is the end mark, which the originals put behind every such file but a `SAVE` in tokens. Ours does too now. With seed 251
      the original also loses a cluster: it claims one, fails, and claims another. Ours does not. Check:
      [heldsector_probe.py](../../probes/disk/heldsector_probe.py), 4 new rows, and [savefail_probe.py](../../probes/disk/savefail_probe.py).
