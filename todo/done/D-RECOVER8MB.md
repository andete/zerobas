- [x] **D-RECOVER8MB — A random record number of 8 MB and more read and wrote at the start of the file**
      🎚️ TIER 4 — a wrong number damages the file.
      🤖 **AUTONOMOUS** — RDRND, WRRND and WRZER left out the third byte of the record number (+35): record 65537 was record 1, so a WRRND with it wrote over record 1. The originals answer 1 and write nothing.
      ✅ **CLOSED 2026-12-30**: the third byte counts, in the answer and in the extent left in the FCB; the fourth is not looked at, as on the originals ([the calls on six machines](../../evidence/fcbcall_probe.out)).
