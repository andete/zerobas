- [x] **D-ALLOCTAIL — a growing file does not take the free cluster just below its last one, as the CF-3300 does**

  🎚️ TIER 5 — the file's contents and size are the same; only where it lies on the disk differs.

  🤖 **AUTONOMOUS** — the rule is measured; it costs bytes in the disk ROM, which has almost none free.

  A program deletes an eight-cluster file and then makes the file behind it one cluster longer. The CF-3300 takes the free cluster just
  below the file's last one (`14, 13`), ours the first free one above it (`14, 19`). Without a hole below, both take the same
  (`make allocorder-acceptance`). Row `del_realloc` of [`disk_probe_wrblk_roundtrip.py`](../../probes/disk/disk_probe_wrblk_roundtrip.py)
  prints both chains and does not fail on it.

      ✅ **CLOSED 2026-12-28**: the rule is the free cluster nearest to the file's last one, the higher of two as near; seven originals agree. In the disk
        ROM now, 35 bytes; the disk `near` in [disksweep](../../evidence/disksweep_ref.out) keeps it. The turbo R's MSX-DOS 2 kernel takes the lowest
        free one, and so does ours.
