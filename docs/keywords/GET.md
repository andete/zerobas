<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `GET` — read a record from a random-access file

> **Compared with the real machines:** no difference known. This page describes `GET #`.

## Summary

`GET #1,5` reads record 5 of the random-access file open as channel 1 into
that channel's record buffer, where the variables named by
[`FIELD`](FIELD.md) show it. It is the reading half of
[`PUT`](PUT.md). It is a statement of Disk BASIC.

## Syntax

```
GET [#]<channel>[,<record number>]
```

The `#` may be left out. The file must have been opened for random access:
`OPEN "N.DAT" AS #1 LEN=16` (see [`OPEN`](OPEN.md)).

## Details

- **Records are numbered from 1.** The record length is the `LEN=` of the
  `OPEN` (1 to 256; 256 when `LEN=` is left out).
- **A record that starts inside the file is read**, even when it runs past
  the end. One that starts at or past the end is `Input past end` (error 55).
- **A record number with a fraction** loses it: 2.7 is record 2, 1.99 is
  record 1. The number is first rounded to six digits, so 1.9999999 is
  record 2, 32767.9 is record 32767 and 32768.5 is record 32769.
- **A negative whole number (an integer) counts back from 65536**, as for
  [`PUT`](PUT.md): `GET #1,-2` reads record 65534. Any other number below 0,
  such as `-1.5` or `-1!`, is `Overflow`.
- **`LOC(1)` is the record number of the last `GET` or `PUT`** on the channel,
  and 0 straight after `OPEN`. It is never negative. A `GET` or `PUT` that
  fails leaves it one below the record it asked for: after `PUT #1,5`,
  `GET #1,9` is `Input past end` and `LOC(1)` is 8.
- **Without a record number** `GET` reads the record after the last one read
  or written on that channel (`LOC` + 1): the first bare `GET` after `OPEN`
  reads record 1. After a refused `GET` it asks for that same record again.

### Errors

| situation | error |
|---|---|
| the channel is not open, or `#0` | 59 `File not OPEN` |
| the channel is a disk file not opened for random access | 61 `Bad file mode` |
| the channel is the printer (`LPT:`) | 58 `Sequential I/O only` |
| a channel number above `MAXFILES` | 52 `Bad file number` |
| channel `#256` or `#-1` | 5 `Illegal function call` |
| record number 0 | 5 `Illegal function call` |
| a negative record number that is not an integer, or 4294967296 or above | 6 `Overflow` |
| a string as the record number | 13 `Type mismatch` |
| the record starts at or past the end of the file | 55 `Input past end` |

| the disk is gone | 70 `Disk offline` |

## Example

```
10 ON ERROR GOTO 100
20 OPEN "N.DAT" AS #1 LEN=16
30 FIELD #1,10 AS N$,6 AS P$
40 LSET N$="ALICE":RSET P$="12"
50 PUT #1,1:CLOSE
60 OPEN "N.DAT" AS #1 LEN=16
70 FIELD #1,10 AS N$,6 AS P$
80 GET #1,1:PRINT "[";N$;"][";P$;"]"
90 GET #1,2
95 END
100 PRINT "Error";ERR:RESUME NEXT
RUN
[ALICE     ][    12]
Error 55
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_get.out)).

## On MSX2 and up

`GET` has two more forms, which read the clock chip:

- `GET DATE v$` puts the date in `v$`, 8 characters, and `GET TIME v$` the time, as `12:34:50`.
- With `,A` behind the variable it is the alarm. The alarm has a day, an hour and a minute; the other parts are `00`.
- The order of the date is the machine's: the NMS 8250 measured gives month/day/year and the Japanese machines year/month/day.
  C-BIOS's European build has day/month/year.
- A variable that is not a string is error 13, `Type mismatch`.

[`SET`](SET.md) sets them.

Measured on the NMS 8250, the HB-F900, the FS-A1WSX
and the FS-A1GT; zerobas gives the same answers ([results](../../evidence/setstmt2_probe.out)).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Differences from the reference

None known.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer

## In zerobas

`ex_get` in [basic/field.asm](../../basic/field.asm) reads `#n` and checks the file. The disk ROM reads the record number and the record (hook H.DGET, `ms_dget` in
[disk/fat.asm](../../disk/fat.asm)), into the file's own block at `VARPTR(#n)+9`, where `FIELD`'s variables point. The number goes through BASIC's own division, `INT` and address conversion, as the original disk ROMs do it.

The tests are `make kwsweep diskbasic-acceptance recbig-acceptance`.
