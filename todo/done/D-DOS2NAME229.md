- [x] **D-DOS2NAME229 — MSX-DOS 2: a file whose name begins with character 229 is lost as soon as it is made**
      🎚️ TIER 2 — reason: the text is gone; on a Japanese machine 229 is な, so an ordinary name
      🤖 **AUTONOMOUS** — measured on kernels 2.20 (NMS 8250), 2.30 (FS-A1ST) and 2.31 (FS-A1GT): the directory entry has 5 in its place, and every call shows and finds it as 229.
      - Ours writes 229 itself into the entry, the mark of a deleted file: `OPEN` for output works, and then the file is not there. `NAME` to such a name loses the file too.
      - The MSX-DOS 1 disk ROM does it right (`name_e5`).
      ✅ **CLOSED 2026-12-31**: `findfirst` looks for 5 and new entries get it; `entname` and `samename` in [dir.asm](../../disk2/dir.asm) give 229 back. 15 statements on a 2.20 and a 2.31 machine ([dos2names](../../evidence/dos2names_probe.out)), and commands and FCB calls on 2.20.
