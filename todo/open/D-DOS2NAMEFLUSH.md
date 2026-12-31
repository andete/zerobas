- [ ] **D-DOS2NAMEFLUSH — Disk BASIC 2: a NAME that fails does not write out the other files' changes first**
      🎚️ TIER 6 — reason: only which error comes; the write error is reported by the next statement that writes.
      🤖 **AUTONOMOUS** — a file is open for output on a write-protected B:, then `NAME "SMALL.TXT" AS "A:NEW3.TXT"` on one drive as A: and B:. Kernel 2.20 gives
      error 68 (it writes out B:'s change, also when the NAME itself fails), ours error 56. In `h_name` (disk2/basstmt.asm) only a NAME that worked goes to
      `fibflush`. Found by `random_baddisk.py`, pair 220s, seed 101.
