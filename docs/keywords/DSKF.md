<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `DSKF` — free space on the disk

> **Compared with the real machines:** no difference known.

## Summary

`DSKF(d)` returns the number of free clusters on drive `d`. On the 720 KB test
disk a cluster is one kilobyte, so the answer reads as free kilobytes: 706 on
the fresh test disk (this page's example), one more after a small file is deleted. It is a function of Disk BASIC.

## Syntax

```
DSKF(<drive number>)
```

One argument, always.

## Details

- **Drives 0 and 1 both name the one drive** of a single-drive machine, and
  both answer the same count.
- **Drive 2 is the logical drive B:** on the same mechanism. The first time
  it is named after `A:` (and the first time `A:` is named after it) BASIC
  prints *Insert diskette for drive B:* / *and strike a key when ready* and
  waits for one key; then it counts the disk that is in the drive.
- **Two checks, in this order:**
  1. the argument is not a byte (below 0 or above 255) → `Illegal function
     call` (error 5);
    2. a byte above 2 → `Bad drive name` (error 62).
- **No disk in the drive** is `Disk offline` (error 70).
- **A string argument** (`DSKF("A")`) is `Type mismatch` (error 13).
- **No argument, or two** (`DSKF()`, `DSKF(0,0)`) is `Syntax error` (error 2).
- **An argument error is raised before any counting.**
- **On a machine without a disk ROM** `DSKF` is `Illegal function
  call` (error 5).

| you write | you get |
|---|---|
| `DSKF(0)`, `DSKF(1)` on the fresh test disk | `706` |
| `DSKF(2)` | asks for a disk in drive B: and waits |
| `DSKF(3)`, `DSKF(9)` | error 62, `Bad drive name` |
| `DSKF(-1)`, `DSKF(256)` | error 5, `Illegal function call` |
| `DSKF("A")` | error 13, `Type mismatch` |
| `DSKF()`, `DSKF(0,0)` | error 2, `Syntax error` |

## Example

On the test disk, which holds `TEST.BIN`, `HI.TXT`, `PROG.BIN`, `PROG.BAS`,
`PROG2.BAS` and `PROG3.BAS`:

```
10 ON ERROR GOTO 80
20 A=DSKF(0)
30 KILL "PROG2.BAS"
40 PRINT A;DSKF(0)
50 PRINT DSKF(9)
60 PRINT DSKF(-1)
70 END
80 PRINT "Error";ERR:RESUME NEXT
RUN
 706  707
Error 62
Error 5
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_dskf.out)).

## Differences from the reference

None known. 

## Related concepts

- [MSX-DOS](../concepts/msx-dos.md) — booting DOS, the BDOS, and the way back to BASIC

## In zerobas

`fn_dskf` in [basic/files.asm](../../basic/files.asm) hands the argument to the disk ROM through the hook H.DSKF; `hk_dskf` in [disk/kernel.asm](../../disk/kernel.asm) checks the drive
and counts.

The tests are `make kwsweep diskbasic-acceptance nodisk-acceptance kwram`.
