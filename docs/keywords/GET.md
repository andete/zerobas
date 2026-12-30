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
  record 2 and 32767.9 is record 32767. Above 32767 a fraction goes up instead: 40000.1 is record 40001 ([measured](../../probes/basic/answers/file_fractions.out)).
- **A negative whole number (an integer) counts back from 65536**, as for
  [`PUT`](PUT.md): `GET #1,-2` reads record 65534. Any other number below 0,
  such as `-1.5`, `-1!` or a variable that is not an integer, is `Overflow`.
- **`LOC(1)` is the record number of the last `GET` or `PUT`** on the channel,
  and 0 straight after `OPEN`. It is never negative. A `GET` or `PUT` that
  fails leaves it one below the record it asked for: after `PUT #1,5`,
  `GET #1,9` is `Input past end` and `LOC(1)` is 8. When the number itself is refused (0, a string, too large) `LOC` stays as it was ([measured](../../probes/basic/answers/file_records2.out)).
- **Without a record number** `GET` reads the record after the last one read
  or written on that channel (`LOC` + 1): the first bare `GET` after `OPEN`
  reads record 1. After a `GET` past the end it asks for that same record again.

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
| the record starts at or past the end of the file, however far ([up to 16 MB and more](../../probes/basic/answers/farrecord.out)) | 55 `Input past end` |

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

## Not measured

- Files on a tape, on the RAM disk and through a cartridge's own device.
- What the record holds after a disk error in the middle of a `GET`.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the National CF-3300, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/get_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/get_rules.py --write` -->

**7 rules; 7 hold on the reference. Of the 678 recorded outputs (the errors' numbers one after the other, V, the strings V$, A$ and B$, and the case's own file on the disk): 678 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The record

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-GET-RECORD** GET #n,r reads record r, from 1 on, into the record that FIELD's variables show. Without r it is the one behind the last GET or PUT. | 11 | ✓ | ✓ |
| **R-GET-END** A record that starts inside the file is read, with zeros behind the file's end. One that starts at or past the end is error 55; the record stays as it was, and LOC is r-1. | 9 | ✓ | ✓ |
| **R-GET-LENGTH** Record r starts at byte (r-1) × LEN of the file. LEN is 256 when OPEN gives none. | 9 | ✓ | ✓ |

#### 2. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-GET-MODE** A file that is not open for random access is error 61, the screen and the printer error 58. | 6 | ✓ | ✓ |
| **R-GET-NUMBER** The channel is cut to a whole number. One above MAXFILES is error 52, #0 or one that is not open error 59, below 0 or above 255 error 5, below -32768 or above 32767 error 6, a string error 13. An integer below 0 stands for that number + 65536. Any other number below 0, and 4294967296 and up, is error 6. The rest is split in a multiple of 65536 and what is left, and the latter is rounded to six digits. A fraction that is left then is cut off below 32768 and goes up above: 1.9999999 is 2, 32767.9 is 32767, 32768.1 is 32769, 65535.1 is 0. Record 0 is error 5. A string is error 13.  | 58 | ✓ | ✓ |
| **R-GET-FORM** Nothing behind GET, #, or the comma is error 24, other wrong forms are error 2. What stands behind the end gives its error after a record that was named is read; a bare GET reads nothing then. | 14 | ✓ | ✓ |
| **R-GET-ORDER** The channel and its mode are checked before the record's number is worked out. | 6 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kfil.py`](../../probes/basic/spec/kfil.py) runs every case in one BASIC program with `ON ERROR` on a disk with our own small files, on a National CF-3300 and on zerobas. Each case starts with no file open, both file buffers full of dots, and `A$`, `B$` and `V$` empty. `"W"` is a new file and `"C"` a copy of `"R"`, which has five records of 8 characters and half a sixth.
What is kept: the errors, `V`, the three strings, and the file that the disk then holds.
[Its results](../../evidence/KFI_run1.out) are compared with what the model in [`kfil_model.py`](../../probes/basic/spec/kfil_model.py) says must come out.
The cases, `[KFI GET 0]` and on:

- 0: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1`, 1: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1:GET#1`, 2: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,3`, 3: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,3:GET#1`, 4: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,5:GET#1,2`, 5: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,2:GET#1,2`, 6: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,1.9`, 7: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,2.7`, 8: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:N=4:GET#1,N`, 9: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET1,3`, 10: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,2:B$=A$:GET#1`
- 11: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,6`, 12: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,7`, 13: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,5:GET#1,7`, 14: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,7:V=LOC(1)`, 15: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,7:GET#1:V=LOC(1)`, 16: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,9:GET#1,2:V=LOC(1)`, 17: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,6:GET#1:V=LOC(1)`, 18: `OPEN"Z"AS#1LEN=8:FIELD#1,8ASA$:GET#1:V=LOC(1)`, 19: `OPEN"W"AS#1LEN=8:FIELD#1,8ASA$:GET#1`
- 20: `OPEN"R"AS#1LEN=1:FIELD#1,1ASA$:GET#1,16`, 21: `OPEN"R"AS#1LEN=3:FIELD#1,3ASA$:GET#1,3`, 22: `OPEN"R"AS#1LEN=40:FIELD#1,40ASA$:GET#1`, 23: `OPEN"R"AS#1LEN=40:FIELD#1,4ASA$:GET#1,2`, 24: `OPEN"B"AS#1:FIELD#1,9ASA$:GET#1,2`, 25: `OPEN"B"AS#1LEN=256:FIELD#1,9ASA$:GET#1,3`, 26: `OPEN"B"AS#1LEN=200:FIELD#1,9ASX$,9ASA$:GET#1,3`, 27: `OPEN"B"AS#1LEN=100:FIELD#1,99ASA$:GET#1,6`, 28: `OPEN"B"AS#1LEN=171:FIELD#1,171ASA$:GET#1,3`
- 29: `OPEN"T"FORINPUTAS#1:GET#1`, 30: `OPEN"W"FOROUTPUTAS#1:GET#1`, 31: `OPEN"C"FORAPPENDAS#1:GET#1`, 32: `OPEN"CRT:"FOROUTPUTAS#1:GET#1`, 33: `OPEN"LPT:"FOROUTPUTAS#1:GET#1`, 34: `OPEN"LPT:"AS#1:GET#1`
- 35: `GET#0`, 36: `GET#2`, 37: `GET#3`, 38: `GET#15`, 39: `GET#16`, 40: `GET#255`, 41: `GET#32767`, 42: `GET#32768`, 43: `GET#-32768`, 44: `GET#-32769`, 45: `GET#-1`, 46: `GET#-.9`, 47: `GET#255`, 48: `GET#256`, 49: `GET#"A"`, 50: `GET#A$`, 51: `GET#1/0`, 52: `GET#A%`, 53: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,0:V=LOC(1)`, 54: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,.9:V=LOC(1)`, 55: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-2:V=LOC(1)`, 56: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-1.9:V=LOC(1)`, 57: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-32767:V=LOC(1)`, 58: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-32767.9:V=LOC(1)`, 59: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,65535:V=LOC(1)`, 60: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,65536:V=LOC(1)`, 61: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,65537:V=LOC(1)`, 62: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,1E9:V=LOC(1)`, 63: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,4294967294#:V=LOC(1)`, 64: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,4294967295#:V=LOC(1)`, 65: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,4294967296#:V=LOC(1)`, 66: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,1E20:V=LOC(1)`, 67: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-65536:V=LOC(1)`, 68: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,1.9999999:V=LOC(1)`, 69: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,1.999999:V=LOC(1)`, 70: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,.9999999:V=LOC(1)`, 71: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,32767.9:V=LOC(1)`, 72: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,32768.5:V=LOC(1)`, 73: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,65534.5:V=LOC(1)`, 74: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,65535.1:V=LOC(1)`, 75: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,65536.5:V=LOC(1)`, 76: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,4E9:V=LOC(1)`, 77: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-1!:V=LOC(1)`, 78: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,1-2:V=LOC(1)`, 79: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-.1:V=LOC(1)`, 80: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,N:V=LOC(1)`, 81: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,32767:V=LOC(1)`, 82: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,32768:V=LOC(1)`, 83: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-32768:V=LOC(1)`, 84: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-32769:V=LOC(1)`, 85: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-1:V=LOC(1)`, 86: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,-.9:V=LOC(1)`, 87: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,255:V=LOC(1)`, 88: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,256:V=LOC(1)`, 89: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,"A":V=LOC(1)`, 90: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,A$:V=LOC(1)`, 91: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,1/0:V=LOC(1)`, 92: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,A%:V=LOC(1)`
- 93: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET`, 94: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#`, 95: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,`, 96: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,2,3`, 97: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1;2`, 98: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1 2`, 99: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1X`, 100: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,2X`, 101: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET #1 , 2`, 102: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET(1),2`, 103: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,(2)`, 104: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET##1`, 105: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET,2`, 106: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1:GET#1`
- 107: `GET#3,1/0`, 108: `GET#1,1/0`, 109: `GET#1,0`, 110: `OPEN"T"FORINPUTAS#1:GET#1,1/0`, 111: `OPEN"T"FORINPUTAS#1:GET#1,0`, 112: `OPEN"R"AS#1LEN=8:FIELD#1,8ASA$:GET#1,0:GET#1:V=LOC(1)`
