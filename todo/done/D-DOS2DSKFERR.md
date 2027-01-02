- [x] **D-DOS2DSKFERR — Disk BASIC 2: DSKF reports the write error of another drive**
      🎚️ TIER 6 — reason: only when a file open on a write-protected disk has something to write, and DSKF asks about the other drive.
      🤖 **AUTONOMOUS** — a file is open for output on a write-protected B:, then `X=DSKF(1)`. Kernel 2.20 gives no error and the change goes on waiting; ours gives
      error 68. Both write every drive's changes in the kernel's ALLOC (1Bh), so 2.20's ALLOC seems to pass over an error of another drive. Not measured with the
      call itself yet. The turbo R's kernel has no free bytes left.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
