<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `PUT` — write a record to a random-access file (and `PUT SPRITE`, `PUT KANJI`)

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference). `PUT` starts two
> statements: `PUT #`, described here, and `PUT SPRITE`, described on [`SPRITE`](SPRITE.md).

## Summary

`PUT #1,5` writes the record buffer of channel 1 — filled through the
variables named by [`FIELD`](FIELD.md), using [`LSET`](LSET.md) and
[`RSET`](RSET.md) — to record 5 of the random-access file. It is the writing
half of [`GET`](GET.md). It is a statement of Disk BASIC.

`PUT SPRITE` places a sprite on the screen; it shares only the first word —
see [`SPRITE`](SPRITE.md), section *`PUT SPRITE` — the position*. From MSX2 on
`PUT KANJI` draws a Japanese character, see *On MSX2 and up*.

## Syntax

```
PUT [#]<channel>[,<record number>]
```

The `#` may be left out. The file must have been opened for random access:
`OPEN "N.DAT" AS #1 LEN=16` (see [`OPEN`](OPEN.md)).

## Details

- **Records are numbered from 1.** The record length is the `LEN=` of the
  `OPEN` (1 to 256; 256 when `LEN=` is left out).
- **Writing past the end makes the file longer**: on a new file at `LEN=16`,
  `PUT #1,3` makes `LOF(1)` 48. The skipped records hold whatever the disk had there.
- **`LOF(1)` follows at once**: it is the larger of the old size and record ×
  length. Writing record 1 into a longer file leaves the size alone.
- **The directory entry is written at `CLOSE`**, not at each `PUT` — so
  until `CLOSE` (or `END`, or `RUN`, which close every file) the disk's
  directory still shows the old size. The record itself also stays in memory until another sector is needed. Do not change the disk before `CLOSE`.
- **A record number with a fraction** loses it: 2.7 is record 2, 1.99 is
  record 1. The number is first rounded to six digits, so 1.9999999 is
  record 2 and 32767.9 is record 32767. Above 32767 a fraction goes up instead: 40000.1 is record 40001 ([measured](../../probes/basic/answers/file_fractions.out)).
- **A negative whole number (an integer) counts back from 65536**: `PUT #1,-1`
  means record 65535, `-2` record 65534, `-32767` record 32769. Any other
  number below 0, such as `-1.5`, `-1!` or a variable that is not an integer, is `Overflow`.
- **`LOC(1)` is the record number of the last `GET` or `PUT`**, and 0 straight
  after `OPEN`. It is never negative: after a `PUT #1,-1` that fits (with `LEN=1`) it is 65535.
- **With `LEN=64` or more, record numbers start again from 16777217**: that one
  is record 1, for `GET` too ([measured](../../probes/basic/answers/farrecord.out)).
- **A record that does not fit on the disk** is `Disk full` (error 66). The file keeps its length, and `LOC` is one below the record asked for.
- **Without a record number** `PUT` writes the record after the last one read
  or written on that channel (`LOC` + 1), so `PUT #1` in a loop writes records
  1, 2, 3, …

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
| the record would not fit on the disk | 66 `Disk full` |

After a record that cannot be read or written, `LOC` is one below the number asked for.

## Example

```
10 ON ERROR GOTO 100
20 OPEN "N.DAT" AS #1 LEN=16
30 FIELD #1,10 AS N$,6 AS P$
40 LSET N$="ALICE":RSET P$="12"
50 PUT #1,1
60 LSET N$="BOB":RSET P$="345"
70 PUT #1,3
80 PRINT LOF(1);LOC(1)
90 PUT #1,0
95 CLOSE:END
100 PRINT "Error";ERR:RESUME NEXT
RUN
 48  3
Error 5
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_put.out)).

## On MSX2 and up

`PUT KANJI` draws one character of the kanji ROM in the bitmap screens, `SCREEN 5` to 8 and, from MSX2+ on, 10 to 12:

```
PUT KANJI [[STEP](x,y)],code[,[colour][,[operation][,form]]]
```

- **The code** is the character's JIS code: `&H3021` is the first kanji. A code without a character draws nothing and is no error.
- **Without a place** it goes on where the last one ended: each character moves the place 16 to the right. So does `STEP`.
- **The colour** is that of `COLOR` when left out. **The operation** is one of `PSET`, `PRESET`, `AND`, `OR`, `XOR`, or one of
  these with a `T` in front, which leaves out the dots of colour 0; `PSET` when left out.
- **The form** is 0 for 16 x 16 dots; 1 and 2 draw only the even or the odd rows, as 8 lines, for an interlaced screen.
- In another screen it is error 5, `Illegal function call`, before anything else is looked at. A place, colour or operation read
  before a later mistake stays changed.
- `PUT DATE` and `PUT TIME` are error 5 too, and `GET KANJI` a `Syntax error`.

```basic
10 SCREEN 5
20 PUT KANJI (100,90),&H3021
30 PUT KANJI ,&H3022,8
40 GOTO 40
```

For kanji in strings, and from a string's codes to these, see [Japanese text](../concepts/kanji.md).

A machine without a kanji ROM draws a solid block. The HB-F1XD, NMS 8250, FS-A1WSX and FS-A1GT give the same answers in 85 cases, and so do
zerobas's MSX2, MSX2+ and turbo R ([results](../../evidence/putkanji_probe.out)).
The statement runs in the sub-ROM ([basic_sub.asm](../../cbios/src/basic_sub.asm)).

## Differences from the reference

- **`PUT #1,4294967295#` succeeds on the CF-3300** and reports a file of
  4294967295 bytes, which no disk holds: its check of the free space wraps
  at that one value. zerobas says `Disk full`, as the CF-3300 does for every
  other record past the end of the disk (`PUT #1,1E9`; [measured](../../evidence/recwide_cf2.out),
  [records from 16 MB on](../../probes/basic/answers/farrecord.out)).
- **A disk changed between a `PUT` and its `CLOSE`.** The CF-3300 writes the record, the directory and the FAT to the new disk, which then lists the file.
  zerobas writes the record there, but not the directory entry ([measured](../../evidence/diskswap_zb_cache.out)). Either way the new disk is damaged.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer

## In zerobas

`ex_put` in [basic/field.asm](../../basic/field.asm) parses `#n` and checks
the channel; the record number is the disk ROM's (`ms_dget` in [disk/fat.asm](../../disk/fat.asm),
its range `rnd_parse`), and the record goes out through the MSX-DOS kernel's random block write, as
the CF-3300's Disk BASIC does it: `mdg_xfer` ([disk/kernel-chanrand.asm](../../disk/kernel-chanrand.asm))
sets the record size to the file's `LEN`, the random record to the record number - 1, the DTA to the
record, and calls WRBLK for one record ([evidence/AE_basbdos_regs.out](../../evidence/AE_basbdos_regs.out)).
The directory entry is written by `CLOSE`.

The tests are `make kwsweep diskbasic-acceptance putdir-acceptance unit-test recbig-acceptance`.

## Not measured

- Files on a tape, on the RAM disk and through a cartridge's own device.
- `PUT KANJI` without a place, at the right edge of the screen.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the National CF-3300, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/put_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/put_rules.py --write` -->

**7 rules; 7 hold on the reference. Of the 540 recorded outputs (the errors' numbers one after the other, V, the strings V$, A$ and B$, and the case's own file on the disk): 540 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The record

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PUT-RECORD** PUT #n,r writes the whole record to the file as record r. Without r it is the one behind the last GET or PUT. The record itself stays as it is. | 14 | ✓ | ✓ |
| **R-PUT-LONGER** A record past the end makes the file longer, up to that record's own end. One inside it leaves the length. | 8 | ✓ | ✓ |
| **R-PUT-LENGTH** Record r starts at byte (r-1) × LEN of the file, and LEN characters are written, FIELDed or not. LEN is 256 when OPEN gives none. | 5 | ✓ | ✓ |

#### 2. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PUT-MODE** A file that is not open for random access is error 61, the screen and the printer error 58. | 6 | ✓ | ✓ |
| **R-PUT-NUMBER** The channel is cut to a whole number. One above MAXFILES is error 52, #0 or one that is not open error 59, below 0 or above 255 error 5, below -32768 or above 32767 error 6, a string error 13. An integer below 0 stands for that number + 65536. Any other number below 0, and 4294967296 and up, is error 6. The rest is split in a multiple of 65536 and what is left, and the latter is rounded to six digits. A fraction that is left then is cut off below 32768 and goes up above: 1.9999999 is 2, 32767.9 is 32767, 32768.1 is 32769, 65535.1 is 0. Record 0 is error 5. A string is error 13. One that does not fit on the disk is error 66, and LOC is r-1. | 38 | ✓ | ✓ |
| **R-PUT-FORM** Nothing behind PUT, #, or the comma is error 24, other wrong forms are error 2. What stands behind the end gives its error after a record that was named is written; a bare PUT writes nothing then. | 13 | ✓ | ✓ |
| **R-PUT-ORDER** The channel and its mode are checked before the record's number is worked out. An error leaves the next PUT as good as ever. | 6 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kfil.py`](../../probes/basic/spec/kfil.py) runs every case in one BASIC program with `ON ERROR` on a disk with our own small files, on a National CF-3300 and on zerobas. Each case starts with no file open, both file buffers full of dots, and `A$`, `B$` and `V$` empty. `"W"` is a new file and `"C"` a copy of `"R"`, which has five records of 8 characters and half a sixth.
What is kept: the errors, `V`, the three strings, and the file that the disk then holds.
[Its results](../../evidence/KFI_run1.out) are compared with what the model in [`kfil_model.py`](../../probes/basic/spec/kfil_model.py) says must come out.
The cases, `[KFI PUT 0]` and on:

- 0: `OPEN"W"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="12345678":PUT#1`, 1: `OPEN"W"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="1":PUT#1:LSETA$="2":PUT#1`, 2: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="new":PUT#1,2`, 3: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="new":PUT#1,2:LSETA$="too":PUT#1`, 4: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="new":PUT#1,5`, 5: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="new":PUT#1,6`, 6: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="new":PUT#1,1.9`, 7: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:GET#1,2:PUT#1`, 8: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:GET#1,2:PUT#1,4`, 9: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:GET#1,2:LSETA$="x"+A$:PUT#1,2:GET#1,1:GET#1,2`, 10: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="x":PUT1,3`, 11: `OPEN"W"AS#1LEN=8:FIELD#1,8ASA$:PUT#1`, 12: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:A$="gone":PUT#1,2`, 13: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="new":PUT#1,2:LSETA$="not"`
- 14: `OPEN"W"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="1":PUT#1,1:V=LOF(1)`, 15: `[gap] OPEN"W"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,3:V=LOF(1)`, 16: `[gap] OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,7:V=LOF(1)`, 17: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,6:V=LOF(1)`, 18: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,1:V=LOF(1)`, 19: `[gap] OPEN"W"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,200:V=LOF(1)`, 20: `OPEN"W"AS#1LEN=8:FIELD#1,8ASA$:LSETA$="1":PUT#1,1:GET#1,1:GET#1,2`, 21: `[gap] OPEN"W"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,3:GET#1,3:V=LOC(1)`
- 22: `OPEN"C"AS#1LEN=3:FIELD#1,3ASA$:LSETA$="xyz":PUT#1,3`, 23: `OPEN"C"AS#1LEN=1:FIELD#1,1ASA$:LSETA$="x":PUT#1,9`, 24: `OPEN"W"AS#1:FIELD#1,9ASA$:LSETA$="x":PUT#1:V=LOF(1)`, 25: `OPEN"W"AS#1LEN=40:FIELD#1,4ASA$:LSETA$="x":PUT#1:PUT#1:V=LOF(1)`, 26: `OPEN"C"AS#1LEN=40:FIELD#1,4ASA$:LSETA$="x":PUT#1,2:V=LOF(1)`
- 27: `OPEN"T"FORINPUTAS#1:PUT#1`, 28: `OPEN"W"FOROUTPUTAS#1:PUT#1`, 29: `OPEN"C"FORAPPENDAS#1:PUT#1`, 30: `OPEN"CRT:"FOROUTPUTAS#1:PUT#1`, 31: `OPEN"LPT:"FOROUTPUTAS#1:PUT#1`, 32: `OPEN"LPT:"AS#1:PUT#1`
- 33: `PUT#0`, 34: `PUT#2`, 35: `PUT#3`, 36: `PUT#15`, 37: `PUT#16`, 38: `PUT#255`, 39: `PUT#32767`, 40: `PUT#32768`, 41: `PUT#-32768`, 42: `PUT#-32769`, 43: `PUT#-1`, 44: `PUT#-.9`, 45: `PUT#255`, 46: `PUT#256`, 47: `PUT#"A"`, 48: `PUT#A$`, 49: `PUT#1/0`, 50: `PUT#A%`, 51: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,0:V=LOC(1)`, 52: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,.9:V=LOC(1)`, 53: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,1.9999999:V=LOC(1)`, 54: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,1E9:V=LOC(1)`, 55: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,4E8:V=LOC(1)`, 56: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,4294967296#:V=LOC(1)`, 57: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,-1.9:V=LOC(1)`, 58: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,-32768:V=LOC(1)`, 59: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,-32769:V=LOC(1)`, 60: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,-.9:V=LOC(1)`, 61: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,"A":V=LOC(1)`, 62: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,A$:V=LOC(1)`, 63: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,1/0:V=LOC(1)`, 64: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,A%:V=LOC(1)`, 65: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,-1:V=LOF(1):CLOSE:KILL"C"`, 66: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,-2:V=LOF(1):CLOSE:KILL"C"`, 67: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,-32767:V=LOF(1):CLOSE:KILL"C"`, 68: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,32767.9:V=LOF(1):CLOSE:KILL"C"`, 69: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,32768.5:V=LOF(1):CLOSE:KILL"C"`, 70: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,65535:V=LOF(1):CLOSE:KILL"C"`
- 71: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT`, 72: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#`, 73: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,`, 74: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,2,3`, 75: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1;2`, 76: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1 2`, 77: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1X`, 78: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,2X`, 79: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT #1 , 2`, 80: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT(1),2`, 81: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,(2)`, 82: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT##1`, 83: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT,2`
- 84: `PUT#3,1/0`, 85: `PUT#1,1/0`, 86: `PUT#1,0`, 87: `OPEN"T"FORINPUTAS#1:PUT#1,1/0`, 88: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,0:PUT#1:V=LOC(1)`, 89: `OPEN"C"AS#1LEN=8:FIELD#1,8ASA$:PUT#1,1E9:V=LOC(1):PUT#1,2:V=LOC(1)`
