- [x] **D-DOS2LOFERR — MSX-DOS 2: LOF after a failed write does not count the bytes that were not written**
      🎚️ TIER 6 — reason: a number after an error, on a disk that takes no writes.
      🤖 **AUTONOMOUS** — a write-protected disk, a file open for APPEND or OUTPUT, `PRINT #1` until a sector has to go out (error 68). Kernel 2.20 and 2.31 then
      have a `LOF` 256 higher than ours; `LOC` is the same. So the original raises the length before it writes, ours after. Found by `random_baddisk.py`,
      pairs 220 and 231, seed 324. The turbo R's kernel has no free bytes left.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
