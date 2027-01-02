- [x] **D-SAVEFULLBAD — SAVE as text on a full, damaged disk: error 66 where the original gives 69**
      🎚️ TIER 6 — reason: both errors are true, and the file is not saved either way.
      🤖 **AUTONOMOUS** — one or a few clusters free, and one of their sectors takes no writes; `SAVE "B:S.ASC",A` gives Disk I/O error on the NMS 8255 and Disk full
      on ours. Found by `random_baddisk.py`, pair 2b, seed 10113, program line 220.
      ✅ **CLOSED 2027-01-01**: the last error counts. The file is closed after the first one, and when its waiting sector cannot be written that is the error. Also
      for `SAVE` and `BSAVE`. Check: [savefail_probe.py](../../probes/disk/savefail_probe.py), 16 new rows, the same on four originals and on ours.
