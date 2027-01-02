- [x] **D-FCBDRIVE — A disk call for a drive that does not exist works on drive A, and deletes there**
      🎚️ TIER 2 — data loss: `FDEL` with drive F: in the FCB removes the file on A:, from BASIC and under MSX-DOS
      🤖 **AUTONOMOUS** — all six originals answer `$FF` (a name) or 1 (a record) and do nothing: [bdosprot_probe.py](../../probes/disk/bdosprot_probe.py).
      ✅ **CLOSED 2026-12-30**: the drive is checked before anything is done; the answers are the originals', under MSX-DOS too.
