<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `LOF` — the length of an open file

> **Compared with the real machines:** no difference known.

## Summary

`LOF(n)` returns the length in bytes of the file open on channel `n`. It is a function of Disk BASIC. Its companion is
[`LOC`](LOC.md), the channel's position.

## Syntax

```
LOF(<channel number>)
```

One argument: the channel number.

## Details

- **A file open for input**: its size. The 26-byte `HI.TXT` reads 26.
- **A file just created for output**: 0.
- **A file written and closed**: everything that went into it. `PRINT #1,"AB"`
  then `CLOSE` gives a 5-byte file: `AB`, carriage return, line feed and one
  more byte, consistent with the end-of-file mark that closing a written file
  adds.
- **While a file is being written** (for output or append) the length moves
  in whole 256-byte records as data reaches the disk; on an append channel it
  can differ from `LOC` (see [`LOC`](LOC.md)).
- **A random-access file**: the size including records just written. After
  `PUT #1,1` on a file opened with `LEN=128`, `LOF(1)` reads 128 at once, even
  though the directory on the disk is only updated at `CLOSE`.
- **Large files are exact.** The result is a full-precision number, not a
  16-bit integer: after `PUT #1,300` with `LEN=256` it reads 76800, and
  `LOF(1)/7` prints `10971.428571429`.

### Errors

| situation | error |
|---|---|
| the channel is not open (`LOF(1)` with nothing open, `LOF(0)`) | 59 `File not OPEN` |
| a channel above `MAXFILES` (`LOF(16)`) | 52 `Bad file number` |
| a string (`LOF("A")`) | 13 `Type mismatch` |
| a device channel (`OPEN "CRT:" FOR OUTPUT AS #1`, then `LOF(1)`) | 5 `Illegal function call` |
| no disk ROM, channel not open | 59 `File not OPEN` |

## Example

```
10 OPEN "HI.TXT" FOR INPUT AS #1
20 PRINT LOF(1):CLOSE
30 OPEN "N.TXT" FOR OUTPUT AS #1
40 PRINT LOF(1):PRINT #1,"AB":CLOSE
50 OPEN "N.TXT" FOR INPUT AS #1
60 PRINT LOF(1):CLOSE
70 ON ERROR GOTO 100
80 PRINT LOF(1)
90 END
100 PRINT "Error";ERR:RESUME NEXT
RUN
 26
 0
 5
Error 59
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_lof.out)).

## Differences from the reference

None known.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer

## In zerobas

- `fn_lof` in [basic/expr.asm](../../basic/expr.asm): the channel checks
  (`fch_check` ([basic/files.asm](../../basic/files.asm))), then the channel's size as a double. `LOC` on a sequential
  channel joins it at `ev_ff_field`.

The tests are `make lof-acceptance diskbasic-acceptance dout-acceptance putdir-acceptance badfnum-acceptance kwsweep kwram`.
