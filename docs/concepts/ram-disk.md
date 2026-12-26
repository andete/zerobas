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

- Writing 15,000 bytes takes 23 seconds, on the originals 35. Reading them takes 33 seconds on both.
- `CALL MKILL("Z:NAME")` and `CALL MNAME` with a drive letter that does not exist are `Bad file name`; on the originals with a drive they are
  `Bad drive name`.
- The Philips NMS 8250 has a larger memory and uses 96 KB of it for the RAM disk, of which 6400 bytes are for files. We follow the other machines.

## Where this comes from

Measured on the Sony HB-F700P, the Panasonic FS-A1WSX and FS-A1GT, and on the Canon V-25, which has no disk drive: 45 cases
([probe](../../evidence/ramdiskplace_probe.py), [results](../../evidence/ramdiskplace_probe.out)). zerobas gives the same answers
(`make ramdisk-acceptance`).

The statements are not in BASIC itself. The sub-ROM offers them as a cartridge would: the words `STATEMENT` and `DEVICE` of its header point at
[cbios/src/basic_ramdisk.asm](../../cbios/src/basic_ramdisk.asm), and BASIC finds them through the slot table `SLTATR`. The files are in pages 0 and 1
of the slot that has the memory of page 3. That slot is in `$FD09`; 0 there means no RAM disk.
