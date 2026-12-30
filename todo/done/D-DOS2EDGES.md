- [x] **D-DOS2EDGES — MSX-DOS 2 ROM: twelve places in the code that look wrong and are not measured yet**
      🎚️ TIER 2 — reason: the first five can damage a disk or the kernel's memory.
      🤖 **AUTONOMOUS** — each is measured on kernel 2.20 first, then repaired or struck out.
      Found by reading `disk2/`. Most likely first:
      1. `zeroclus` (dir.asm): a clean buffer with an old sector of a deleted file is not dropped when a directory grows, so old data shows up as entries.
      2. `mkpath` (dir.asm), `f_chdir` (names.asm): a current directory of more than 63 characters is accepted and runs over the next drive's.
      3. `opendev` (handles.asm): the search for a free record has no end; after FORK more than 63 are possible.
      4. `dirnext` (dir.asm): find next after the end starts again in a subdirectory that is exactly full.
      5. `cluat`, `grow` (files.asm): after an aborted first write to an empty file the handle keeps a cluster that is free again.
      6. `move` (dir.asm): a MOVE that fails still sets the current directory to the root.
      7. `walk`, `getstr` (path.asm): a path of more than 63 characters in all is accepted.
      8. `cr_dir` (dir.asm): a failed "make directory" on a full disk uses up the last cluster.
      9. `f_senv` (process.asm): a refused "set environment item" loses the old value.
      10. `dirget` (dir.asm): the mark of a system sector stays after an aborted error.
      11. `closeall` (process.asm): a disk error during JOIN leaves handles counted.
      12. `bload` (basbin.asm): a file shorter than its header.
      ✅ **CLOSED 2026-12-30**: each was measured on kernel 2.20. Repaired: 1 (old data showed up as directory entries), 2 and 7 (a path is at most 63 characters, D8h), 3, 4 (find next after the end of an exactly full directory began again), 6, 9, 12
      (`BLOAD"X",R` of a one-byte file jumped to a random address), and 10 as a precaution: the original shows no difference there. Struck: 8 and 11 show no difference, and in 5 it is
      2.20 that loses data while ours keeps the disk right. The whole path string is now kept as text, as 2.20 does. Ten sets of calls in
      [dos2k_files_220.out](../../evidence/dos2k_files_220.out) and the session `shortbin` in [dos2k_basic_220.out](../../evidence/dos2k_basic_220.out).
      Kept differences: `CHDIR` to 63 characters and a `\`, and no free file place for a child when the waiting processes hold all 63 (disk2/docs/files.md, console.md).
