<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `LOC` — where a file channel is

> **Compared with the real machines:** no difference known.

## Summary

`LOC(n)` reports the position of open file channel `n`. On a random-access
file it is the number of the record last read with `GET` or written with
`PUT`; on a file being read sequentially it is simply the file's size, and does
not move as the file is read. It is a function of Disk BASIC. Its companion is [`LOF`](LOF.md), the file's length.

## Syntax

```
LOC(<channel number>)
```

One argument: the channel number.

## Details

- **Random-access file** (`OPEN ... AS #n LEN=r`): 0 right after the `OPEN`,
  then the record number of the last `GET` or `PUT` — `GET #1,3` makes it 3,
  `GET #1,7` makes it 7, `PUT #1,4` makes it 4. A `GET` or `PUT` that fails
  leaves it one below the record asked for (`GET #1,9` past the end of a
  5-record file: 8), and it runs to 4294967295.
- **Each channel has its own**: with two random files open, each `LOC`
  follows its own channel's `GET`s and `PUT`s.
- **File open for input**: the file's size, the same before any read and
  after 5 or 10 bytes. On the 26-byte `HI.TXT` it is 26 throughout.
- **File open for output or append**: it moves in whole 256-byte records as
  data is written, and on an append channel it can differ from `LOF`: a 6-byte
  file opened for `APPEND` reads `LOF` 6 and `LOC` 0, and both read 256 after
  300 more bytes.

### Errors

| situation | error |
|---|---|
| the channel is not open (`LOC(1)` with nothing open) | 59 `File not OPEN` |
| a channel above `MAXFILES` (`LOC(16)`) | 52 `Bad file number` |
| a string (`LOC("A")`) | 13 `Type mismatch` |
| no disk ROM, channel not open | 59 `File not OPEN` |

## Example

On the test disk, where `TEST.BIN` is 2048 bytes and `HI.TXT` 26:

```
10 OPEN "TEST.BIN" AS #1 LEN=128
20 PRINT LOC(1);
30 GET #1,3:PRINT LOC(1);
40 GET #1,7:PRINT LOC(1)
50 CLOSE
60 OPEN "HI.TXT" FOR INPUT AS #1
70 A$=INPUT$(5,#1):PRINT LOC(1)
80 CLOSE
90 ON ERROR GOTO 120
100 PRINT LOC(1)
110 END
120 PRINT "Error";ERR:RESUME NEXT
RUN
 0  3  7
 26
Error 59
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_loc.out)).

## Differences from the reference

None known.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer

## In zerobas

`fn_loc` in [basic/expr.asm](../../basic/expr.asm). For a disk file the disk ROM gives the number (hook H.LOC, `ms_loc` in [disk/kernel-append.asm](../../disk/kernel-append.asm)).

The tests are `make loc-acceptance kwsweep dout-acceptance recbig-acceptance nodisk-acceptance kwram`.
