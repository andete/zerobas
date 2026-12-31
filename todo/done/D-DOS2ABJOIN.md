- [x] **D-DOS2ABJOIN — MSX-DOS 2: after a second Abort files stay "in use"**
      🎚️ TIER 3 — reason: a file can't be copied over, deleted or renamed until the machine is started again.
      🤖 **AUTONOMOUS** —
      `COPY A: B:C` with a write-protected disk in `B:`, answered with Abort, then Abort again: the files of the program that ended are written and closed one after the other,
      and the second Abort left the rest open. 2.20 closes them. Found by `random_baddos.py --dos2 --two`, seed 47.
      ✅ **CLOSED 2026-12-31**: an abort drops the rest of the files, as on 2.20. Checked by the set `abjoin` of [dos2calls.py](../../probes/dos2/dos2calls.py).
