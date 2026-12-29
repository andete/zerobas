<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `DSKI$` — read a raw disk sector

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`DSKI$(d,s)` reads sector `s` of drive `d` into the disk system's sector
buffer. Despite the `$`, **its value is the empty string**: the data is not
returned, it is left in the buffer, whose address is the word at `&HF351`.
A program reads the bytes with `PEEK`. Its partner [`DSKO$`](DSKO$.md) writes
that buffer back to a sector. It is a function of Disk BASIC.

## Syntax

```
DSKI$(<drive number>, <sector number>)
```

Two arguments, always. `DSKI$` is a function only: `DSKI$ 0,0` written as a
statement is `Syntax error`.

## Details

- **The value is `""`.** `LEN(DSKI$(0,0))` is 0.
- **The sector lands in the buffer named by `&HF351`.** Read its address
  with `PEEK(&HF351)+256*PEEK(&HF352)`. The address itself differs from machine to machine.
- **Sector 0 is the boot sector; sector 7 is the start of the root
  directory** on the 720 KB test disk, whose first entry is `TEST    BIN`.
- **Drives 0 and 1 both name the one drive.** A higher drive number is `Bad drive name` (error 62).
- **A read that fails is silent**: a sector past the disk's end (`DSKI$(0,1440)` on a 720 KB disk) or a damaged one gives no error. Past the end the buffer keeps what it held.
- **A string argument** (`DSKI$("A",0)`) is `Type mismatch` (error 13);
  **one argument** (`DSKI$(0)`) is `Syntax error` (error 2).
- **No disk in the drive** is `Disk offline` (error 70), trappable.
- **A disk without a format** is `Disk I/O error` (error 69): when the last disk access is a second or more ago, the disk ROM first looks what kind of
  disk is in the drive. So is a disk whose first FAT sector cannot be read. The sector in the buffer stays as it is.
- **On a machine without a disk ROM** `DSKI$` is `Illegal
  function call` (error 5), raised before its arguments are read.

| you write | you get |
|---|---|
| `A$=DSKI$(0,7)` | `A$` is `""`; the root directory's first sector is in the buffer |
| `A$=DSKI$(5,0)` | error 62, `Bad drive name` |
| `A$=DSKI$("A",0)` | error 13, `Type mismatch` |
| `A$=DSKI$(0)` | error 2, `Syntax error` |
| `A$=DSKI$(0,0)` with no disk | error 70, `Disk offline` |

## Example

```
10 A$=DSKI$(0,7)
20 B=PEEK(&HF351)+256*PEEK(&HF352)
30 FOR I=0 TO 10:C=PEEK(B+I)
40 PRINT CHR$(C);:NEXT:PRINT
50 PRINT LEN(A$)
60 ON ERROR GOTO 90
70 A$=DSKI$(5,0)
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
TEST    BIN
 0
Error 62
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_dski_s.out)).

## Differences from the reference

None known.

## Related concepts

- [Disk BASIC](../concepts/disk.md) — files on a 720 KB floppy

## In zerobas

- Main ROM: `str_dski` in [basic/main.asm](../../basic/main.asm) calls
  the `H_DSKI` hook at the `DSKI$` token, as MS-BASIC does (error 5 when no
  disk ROM claims it), and makes the empty-string value.
- The parse, the drive check and the sector read are `hk_dski` ([disk/kernel-console.asm](../../disk/kernel-console.asm)) in the disk
  ROM, [disk/kernel.asm](../../disk/kernel.asm). It reads `(d,s)` through
  MS-BASIC's published `CHRGTR` and `FRMEVL`, so the same code serves a
  foreign BASIC such as the VG-8020's.
- Design and measurements: [spec-basic-dskio.md](../spec-basic-dskio.md).

The tests are `make dskio-acceptance kwsweep nodiskerr-acceptance nodisk-acceptance kwram`.
