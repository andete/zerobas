- [x] **D-MERGEROW — The test of `MERGE` from disk needs `SAVE ,A` to work first**
      🎚️ APPARATUS — a fault in `SAVE ,A` shows up as one in `MERGE`.
      🤖 **AUTONOMOUS** — Row `merge-alive` of [disk_probe_fat_error_disposition.py](../../probes/disk/disk_probe_fat_error_disposition.py) saves the file it merges, because the test disk has no program saved as text.
      Left: put a small text program on the script's own copy of the disk, or on [the test disk](../../tools/make_test_dsk.py), and merge that. Changing the test disk itself touches every disk test.
      ✅ **CLOSED 2026-12-30**: the script puts a one-line text program on its own copy of the disk and merges that.
