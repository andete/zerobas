- [x] **D-RAMDISK — MSX2 BASIC's RAM disk: CALL MEMINI, MFILES, MKILL, MNAME and files on MEM:**
      🎚️ TIER 1 — statements of the MSX2's BASIC that ours does not know (filed 2026-12-26).
      🤖 **AUTONOMOUS** — [`ramdisk_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/ramdisk_probe.py), its answers in
      [`ramdisk_probe.out`](../../evidence/ramdisk_probe.out). Ours says `Syntax error`; a commercial MSX2 cartridge starts with `_MEMINI`, so
      it stops in its line 10.
      Follow the HB-F700P, the FS-A1WSX and the FS-A1GT, which agree. The NMS 8250 has BASIC 2.1 and another RAM disk: up to 96 KB, of which 6400 bytes are its own.
      The size: (n+1) down to a multiple of 256, minus 768, n up to 32767, which is also what no number means (`32000 bytes allocated`).
      900 is `No RAM disk`, 1023 gives 256 bytes, a negative number is `Illegal function call`. Without a RAM disk `MEM:` and the statements
      give `Disk offline`. Space goes in blocks of 256 bytes, a full one is `Disk full`; at most 32 files, then `Too many files` (67).
      `OPEN` takes OUTPUT, INPUT and APPEND, no `LEN=`. `SAVE`, `LOAD`, `RUN` and `MERGE` work, `BSAVE` is `Bad file name`. EOF, LOF, LOC work.
      Two files can be open at once, the same one twice is `File already open`; `MKILL` of an open file is `File still open`, `MNAME` to a
      name in use `File already exists`. No `*` in `MKILL`. A name is 8 + 3 characters, in capitals. `FILES"MEM:"` and `KILL"MEM:A"` are
      `Bad drive name`.
      `LOC` is the position in bytes. `NEW` and `CLEAR` leave the files; a reset gives `Disk offline`.
      Goes in the sub-ROM of the MSX2 and up; the MSX1 build stays as it is. The page for it: docs/keywords.
