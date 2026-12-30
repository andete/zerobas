- [ ] **D-DOS2EDGES — MSX-DOS 2 ROM: twelve places in the code that look wrong and are not measured yet**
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
