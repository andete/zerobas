- [x] **D-F37DERR — A disk error in a call through `$F37D` is BASIC's error on the originals, an answer in A on ours**
      🎚️ TIER 3 — common error: a machine code routine that writes on a write-protected disk goes on as if nothing happened
      🤖 **AUTONOMOUS** — 68 and 70 on all six originals, caught by `ON ERROR GOTO`; in a boot sector the call returns: [bdosprot_probe.py](../../probes/disk/bdosprot_probe.py).
      ✅ **CLOSED 2026-12-30**: raised at the end of the call while Disk BASIC runs and no program has its own handler. A held sector that cannot be written is now told at the call that needed its place; before, only the close failed.
