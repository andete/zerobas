- [x] **D-DOS2LOSTENT — MSX-DOS 2: CLOSE writes a directory entry that an abort has undone**
      🎚️ TIER 4 — reason: a second, stronger warning after `A`; a program that goes on can damage another file's entry.
      🤖 **AUTONOMOUS** —
      A new file's directory entry waits in a buffer. When an error is answered with Abort the entry is lost, and 2.20 and 2.31 notice at CLOSE that the entry at the file's place is not that file's:
      nothing is written, no error; renaming or deleting by the handle gives D7h. Ours writes the size and first cluster into whatever stands there now. Seen as `Abort or Retry (A/R)?` in place
      of `Abort, Retry or Ignore (A/R/I)?` after `COPY LONG.DAT Q.DAT` on a write-protected disk (`random_baddos.py --dos2`, seed 5).
      ✅ **CLOSED 2026-12-31**: the record of an open file has 7 bits made of its name, compared with the entry before anything is written there. Calls that change an open file's entry
      no longer write to the disk themselves, as on 2.20. `lost` and `hentry` in `dos2calls.py` and `dos2order.py`; `random_baddos.py --dos2`, 100 sessions, none differ.
