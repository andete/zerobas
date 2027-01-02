<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The RAM disk — files in memory on MSX2 and up

An MSX2 has 32 KB of memory that BASIC does not use for programs. `CALL MEMINI` turns it into a small, fast disk named `MEM:`. It needs no
disk drive, and it is empty again after a reset. On an MSX1 these statements are a `Syntax error`.

| Statement | What it does |
|---|---|
| `CALL MEMINI[(n)]` | makes the RAM disk, empty, and prints its size |
| `CALL MFILES` | lists the files and the free space |
| `CALL MKILL("name")` | deletes a file |
| `CALL MNAME("old" AS "new")` | renames a file |

```basic
10 CALL MEMINI
20 OPEN "MEM:SCORES" FOR OUTPUT AS #1
30 PRINT #1,"ANNA": PRINT #1,1200
40 CLOSE #1
50 CALL MFILES
60 OPEN "MEM:SCORES" FOR INPUT AS #1
70 INPUT #1,A$,S: PRINT A$;S
80 CLOSE #1
```

## The size

`n` is the highest byte the RAM disk may use, 32767 when left out. It loses 768 bytes to its own list of files and works in blocks of 256, so
the most is `32000 bytes allocated`. With `n` = 1023 there is one block; below that it is `No RAM disk`. A negative `n` is
`Illegal function call`. `CALL MEMINI` on a RAM disk that has files throws them away.

## Files

- `OPEN` takes `FOR INPUT`, `FOR OUTPUT` and `FOR APPEND`. Random access is not possible: `Sequential I/O only`.
- `SAVE`, `LOAD`, `RUN` and `MERGE` work with `MEM:`. `BSAVE` and `BLOAD` do not: `Bad file name`.
- [`LOC`](../keywords/LOC.md) is the position in bytes, [`LOF`](../keywords/LOF.md) the length, [`FPOS`](../keywords/FPOS.md) the free space.
- To find where an item ends, `INPUT #` and `LINE INPUT #` read one byte further than its comma, blank or line end, and the next item starts with that
  byte. `LOC` counts it. When it is the file's last byte, `EOF` is true and the next `INPUT #` is `Input past end`: that byte is lost. So end
  a file with a whole line, as `PRINT #` does by itself; then this can't happen.
- A name has 8 characters and 3 behind the point, and is kept in capitals. There are no wildcards: `*` and `?` are ordinary characters.
- There is room for 32 files.
- `NEW`, `CLEAR` and the end of a program leave the files alone. A reset does not: `CALL MEMINI` has to come first again.
- [`FILES`](../keywords/FILES.md), [`KILL`](../keywords/KILL.md), [`NAME`](../keywords/NAME.md) and [`COPY`](../keywords/COPY.md) are for real
  disks. With `MEM:` they are `Bad drive name`.

## Errors

| Code | On a machine without a disk drive | With one | When |
|---|---|---|---|
| 61 | `Bad file mode` | the same | `EOF` of a file opened for output |
| 64 | `File still open` | the same | `MEMINI`, `MKILL` or `MNAME` while the file is open |
| 65 | `File already exists` | the same | `MNAME` to a name in use |
| 66 | `RAM disk full` | `Disk full` | no block left |
| 67 | `Too many files` | the same | the 33rd file |
| 70 | `RAM disk offline` | `Disk offline` | no `CALL MEMINI` yet |

The texts for a machine without a drive are in the MSX2's own ROM. A disk ROM has its own for the same codes, and those come first. The MSX1
has none: [Errors](errors.md).

## Differences from the reference

- It is faster. Writing 15,000 bytes takes 14 seconds and reading them 23; on the originals that is 35 and 33. On a turbo R's R800 it is 3 and 5
  seconds, on the FS-A1GT 7 and 6.
- MSX BASIC 2.1 (the Philips NMS 8245, 8250 and 8255) has another RAM disk, in the memory mapper: up to 96 KB, 64 files, and 6400 bytes for its own lists. So `CALL MEMINI`
  gives `91904 bytes allocated` there, and a small one that works elsewhere is `No RAM disk`: `n` has to be 6655 or more, not 1023. BASIC 2.0, 3.0
  and 4.1 have the 32 KB described here, and we follow those ([measured](../../evidence/basicversion_probe.out)). It is the version that decides, not the memory: the Sony HB-F700P has a mapper of 256 KB and BASIC 2.0, and stops at 32 KB. Programs written for 2.0 are said to have broken on 2.1 because of it.
- `CALL RAMDISK` is something else: the drive `H:` of MSX-DOS 2 and its Disk BASIC 2, which the turbo R has built in. A turbo R can have both RAM disks at once.

## Where this comes from

Measured on the Sony HB-F700P, the Panasonic FS-A1WSX and FS-A1GT, and on the Canon V-25, which has no disk drive: 45 cases
([probe](../../probes/disk/ramdiskplace_probe.py), [results](../../evidence/ramdiskplace_probe.out)). zerobas gives the same answers
(`make ramdisk-acceptance`).

The statements are not in BASIC itself. The sub-ROM offers them as a cartridge would: the words `STATEMENT` and `DEVICE` of its header point at
[cbios/src/basic_ramdisk.asm](../../cbios/src/basic_ramdisk.asm), and BASIC finds them through the slot table `SLTATR`. The files are in pages 0 and 1
of the slot that has the memory of page 3. That slot is in `$FD09`; 0 there means no RAM disk.
