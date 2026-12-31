- [x] **D-DOS2PROTREAD — MSX-DOS 2, write-protected disk: the error comes at another statement**
      🎚️ TIER 6 — reason: the same error comes in both cases, one statement earlier or later.
      🤖 **AUTONOMOUS** —
      A file made on a protected disk is only written later. On 2.20 and 2.31 opening a second file for input already gives `Disk write protected`, as the kernel then needs the buffer; ours gives it
      at the next write. Seed 45 of `probes/programs/random_baddisk.py`, pairs 220 and 231.
      ✅ **CLOSED 2026-12-31**: it was no matter of buffers. OPEN first searches for the name, to see whether the file is open already; that search writes what still waits, and Disk BASIC 2 passed over
      its error. A disk error there is OPEN's now, as on 2.20 and 2.31.
