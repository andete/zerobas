- [x] **D-DOS2FLUSHDRV — MSX-DOS 2: a call about `B:` also writes what waits for `A:`**
      🎚️ TIER 5 — reason: with a write-protected disk in the other drive the error comes at the wrong statement.
      🤖 **AUTONOMOUS** —
      `OPEN "A:N.TXT" FOR OUTPUT AS #1:FILES "B:*.*"` with a write-protected `A:`: 2.20 gives no error at FILES, ours does. Measured with two drives: a call that names a drive writes only that drive's
      changes, FLUSH with a drive too; ALLOC (1Bh) and the disk reset write all; Disk BASIC's KILL and NAME give the error of the other drive. Found by `random_baddisk.py 220b`, seed 204.
      The turbo R's kernel has 1 byte left, so it needs room.
      ✅ **CLOSED 2026-12-31**: only the named drive's changes are written, as on 2.20 (`twodrives` in [dos2order.py](../../probes/dos2/dos2order.py), and random_baddisk.py's pairs 220b and 220s).
