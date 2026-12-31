<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `COPY` — copy a file on the disk

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`COPY "source" TO "destination"` makes a byte-for-byte copy of a file on the disk, under a new name. 

## Syntax

```
COPY <source file name> TO <destination file name>
```

Both names are string expressions (`COPY A$ TO B$` works) and may carry a
drive (`"A:HI.TXT"`). Blanks around `TO` are allowed. The source may contain
the wildcards `?` and `*`; so may the destination.

## Details

- **The copy is exact.** Every byte of the source ends up in the destination,
  files of several sectors and clusters included.
- **An existing destination is overwritten**, silently. A longer one gets the source's length, and its other clusters are free again
  ([measured](../../probes/basic/answers/copyshorter.bas)); on the originals [not always](#differences-from-the-reference).
- **A drive without a name** keeps the name: `COPY "A.TXT" TO "B:"`. As the source it means every file, so `COPY "A:" TO "B:"` copies the disk. With one
  drive the machine asks for each disk in turn ([drives](../concepts/disk.md)).
- **The copy keeps the source's date and time**; it is not stamped with the
  current date. Only the copy of an empty file gets the date of the moment.
- **A `?` in the destination is filled from the source's name**, even when the
  source has no wildcard: `COPY "HI.TXT" TO "X?.TXT"` makes `XI.TXT`.
- **A wildcard source copies every file it matches**, one after another in
  the order of the disk's directory: `COPY "*.BIN" TO "*.BAK"` makes
  `TEST.BAK` and `PROG.BAK`. Each destination name is built from the source's:
  a fixed character stays, `?` takes the source's character at that place and
  `*` the rest of the name or extension. A `?` in the source also matches a
  blank place, so `PROG?.BAS` finds `PROG.BAS` too.
- **A plain destination is written once per match**, so after
  `COPY "*.BAS" TO "Z.TXT"` it holds the last file copied.
- **The directory is read as it changes.** A copy that the pattern also
  matches is met again later, and copying it onto itself is
  `Illegal function call` (error 5) — after the copies before it are made. So `COPY "*.BAS" TO "Z.BAS"` copies three files into `Z.BAS` and then stops
  with error 5. If the copy lands in an earlier free place in the directory
  (after a `KILL`), it is not met again and there is no error. When `Z.DAT` is itself the first match, `COPY "*.DAT" TO "Z.DAT"` stops before it has copied anything.
- **The rest of the line runs** after `COPY`: `COPY "A" TO "B":PRINT "done"`.
- **On a machine without a disk ROM** `COPY` is
  `Illegal function call` (error 5).

## Example

On a disk holding `HI.TXT`, `TEST.BIN`, `PROG.BIN`, `PROG.BAS`, `PROG2.BAS`
and `PROG3.BAS`:

```
10 ON ERROR GOTO 90
20 COPY "HI.TXT" TO "HI2.TXT"
30 COPY "HI.TXT" TO "X?.TXT"
40 COPY "NONE.TXT" TO "N.TXT"
50 COPY "HI.TXT" TO "HI.TXT"
60 FILES
70 END
90 PRINT "Err";ERR;"in";ERL:RESUME NEXT
RUN
Err 53 in 40
Err 5 in 50
TEST    .BIN HI      .TXT PROG    .BIN
PROG    .BAS PROG2   .BAS PROG3   .BAS
HI2     .TXT XI      .TXT
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_copy.out)).

## Differences from the reference

| difference | rules |
|---|---|
| On an MSX2, in `SCREEN 6`: a picture from an array or a file (`COPY "P.PIC" TO (40,9)`) has its first dot in the colour of the third there. That is a mistake in the MSX2's ROM, which the MSX2+ doesn't have; zerobas draws the dot right | |
| A file over a longer one, when the byte at `&HF5E3` is not 0: on the originals the longer file keeps its length, so the rest of the old text comes behind the new. The byte lies in the buffer for a line, and a line of 134 characters or more, typed or loaded, fills it. After `POKE &HF5E3,1` it goes wrong each time, after `POKE &HF5E3,0` never. zerobas always gives the copy the source's length | |
| A file onto itself, with a small letter in the name behind `TO` (`COPY "BIG.BIN" TO "big.bin"`): zerobas gives error 5 as with capitals. The originals write the file over itself, and one that does not fit in memory is lost: of 60,000 bytes 2,048 were left on all six, without an error | R-COPY-SMALL |

## On MSX2 and up

`COPY` also copies pictures there, in `SCREEN 5` to `8` and [10 to 12](SCREEN.md#on-msx2-and-up), between the screen, an array and a disk file:

```
COPY (x,y)-(x,y)[,page] TO (x,y)[,[page][,operation]]
COPY (x,y)-(x,y)[,page] TO <array or file name>
COPY <array or file name>[,direction] TO (x,y)[,[page][,operation]]
COPY <array> TO <file name>
COPY <file name> TO <array>
COPY SCREEN [<mode>][,<mask>]
```

With a file it is much faster when there is free memory: the picture then goes to or from the disk in large pieces, otherwise in pieces smaller than a sector
([measured](../../evidence/copyfiletime_probe.out)).

- **The rectangle** goes from the first corner to the second, and is drawn in that order: `COPY(9,9)-(0,0) TO (20,20)` puts dot (9,9) at (20,20)
  and works up and to the left. A corner outside the screen becomes the nearest dot on it. `STEP` works in the second corner only.
- **The page** is the active one when left out: 0 to 3, or 0 and 1 in `SCREEN 7` and `8`.
- **The operation** is `PSET` (when left out), `PRESET`, `AND`, `OR` or `XOR`; with a `T` in front (`TPSET`) dots of colour 0 are left out.
- **The direction**, 0 to 3, is for a picture that comes from an array or a file: 1 mirrors it left to right, 2 upside down, 3 both.
- **An array** is named without brackets (`COPY(0,0)-(9,9) TO A%`). It gets the width, the height, and then the dots, two to a byte in `SCREEN 5` and
  `7`, four in `SCREEN 6`, one in `SCREEN 8`. It has to be at least a byte larger than that. A file holds the same bytes, and between an array
  and a file every byte is copied as it is, picture or not.
- **A picture's file can be in a directory** with MSX-DOS 2 on a turbo R: `COPY A% TO "PICS\CAT.PIC"`. With the cartridge on an MSX2 it can't
  ([names](../../probes/basic/answers/picname.msx2.bas), [paths](../../probes/basic/answers/picpath.tr.bas)).
- **`COPY` from screen to screen does not wait** until the VDP is done. A BASIC error in the meantime stops it, also one that `ON ERROR` catches: the rest
  of the picture is then not copied ([measured](../../probes/basic/answers/errorstop.msx2.bas)).
- **`COPY SCREEN` takes a picture from a video digitiser**, on the few machines that have one, in any `SCREEN` mode. Mode 0, also when it is left out,
  takes one frame, mode 1 two frames. The mask, 0 to 255 (255 when left out), is put in VDP register 7 for that time and sets which bits of the picture are kept.
  The statement waits until a frame starts, and `TIME` goes one further for all the frames it takes.
  Without a digitiser nothing changes on the screen ([what it writes to the VDP](../../evidence/copyscreen_probe.py),
  [its errors](../../probes/basic/answers/copyscreen.msx2.bas)).

| situation | error |
|---|---|
| a picture to or from the screen in `SCREEN 0` to `4` | 5 `Illegal function call` |
| a page, direction or operation that is not there | 5, 5 and 2 |
| the array is too small, or not there | 5 `Illegal function call` |
| an array to an array, or a direction without the screen behind `TO` | 2 `Syntax error` |
| what comes from an array or a file is not a picture | 5 `Illegal function call` |
| the file ends before the picture does | 55 `Input past end` |
| the file is not there | 53 `File not found` |
| a device, as `"LPT:"`, or a name with a second dot, as `"A.B.C"` | 56 `Bad file name` |
| a character no name can have, as in `"A+B"` | 67 `Too many files` to write, 53 `File not found` to read; with MSX-DOS 2 56 `Bad file name` |
| a drive without a name, as `"A:"` | 67 to write, 53 to read; with MSX-DOS 2 on a turbo R 56 to write |
| `COPY SCREEN` with a mode above 1 or a mask above 255 | 5 `Illegal function call` |

Measured on the NMS 8250, the FS-A1WSX and the FS-A1GT, 398 lines; zerobas gives the same answers
([results](../../evidence/copystmt2_probe.out),
[`copydisk2_probe.py`](../../evidence/copydisk2_probe.py), [`copydisk2_probe.out`](../../evidence/copydisk2_probe.out);
`make copystmt2-acceptance`). The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)), which hands
a file to a file back to the disk ROM. The rest of this page is about that form, the only one on MSX1.

### Errors

| situation | error |
|---|---|
| the source does not exist | 53 `File not found` |
| a wildcard source matches nothing | 53 `File not found` |
| copying a file onto itself | 5 `Illegal function call` |
| no `TO` part (`COPY "HI.TXT"`) | 5 `Illegal function call` — but 53 if the source does not exist either, because the source is looked up first |
| a wildcard copy meets a file it has just made, whose name the source matches | 5 `Illegal function call`, after the other copies |
| the source is open (`OPEN`), under the same spelling, also with no `TO` part or a bad destination name (`COPY "A" TO ".X"`) | 64 `File still open` |
| the destination is open | 64 `File still open` |
| a number instead of a name (`COPY 5 TO "B"`) | 13 `Type mismatch`; on MSX2 and up 2 `Syntax error` |
| no disk in the drive | 70 `Disk offline` |
| a device name (`CRT:`, `LPT:`, `GRP:`) or a drive that does not exist | 62 `Bad drive name` |

Not measured: a disk that fills up during the copy, a
write-protected disk with no file open, and `CAS:` as source or destination.

## Related concepts

- [How the ROMs fit together](../concepts/rom-layout.md)

## In zerobas

`ex_copy` in [basic/str-engine.asm](../../basic/str-engine.asm) calls the hook H.COPY; without a disk ROM that is `Illegal function call`. In the disk ROM `hk_copy`
([disk/kernel-filecmd.asm](../../disk/kernel-filecmd.asm)) reads the two names, checks behind each that the file is not open, and copies every match. It works under
MS-BASIC too.

The tests are `make copy-acceptance kwsweep nodisk-acceptance statesweep-acceptance`.

## Not measured

- A second drive: [drives](../concepts/disk.md) says what is known.
- A disk that fills up during the copy, and `CAS:` as a name.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the National CF-3300, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/copy_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/copy_rules.py --write` -->

**9 rules; 9 hold on the reference. Of the 1249 recorded outputs (what the screen shows after each command, what the printer got, and the disk's directory in its order: the name of a file that is as it was, `-` for a free place, and with a new or changed file its length, contents, attributes and hour): 1249 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. What it does

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-COPY-ONE** COPY makes a file with the contents and the date of the other one. It goes to the first free place of the directory. A copy of an empty file gets the date of the moment. A read-only file gives a copy that is not. Hidden and system files are not seen. | 15 | ✓ | ✓ |
| **R-COPY-OVER** A file that has the new name gets the contents, the date and no attributes, and keeps its place. The name of a hidden file is free: there are two files of that name then. | 6 | ✓ | ✓ |
| **R-COPY-MANY** A ? stands for any character, or for none behind the end of the name, and * for all that is left of its part of the name, whatever is written behind it. The files that fit are copied one after the other. A ? or * in the new name takes the characters of the old one. A copy that fits the first name itself has its turn too. | 12 | ✓ | ✓ |

#### 2. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-COPY-ITSELF** A file onto itself is error 5 (Illegal function call): the same name behind TO in capitals, a drive alone there, or no TO at all. | 5 | ✓ | ✓ |
| **R-COPY-SMALL** With a small letter in the name behind TO there is no error 5, and the file is written over itself. A small file is as before then. | 4 | ✓ | ✗ 4: KDR COPY 26, KDR COPY 27, KDR COPY 28, KDR COPY 29 |
| **R-COPY-OPEN** A name that fits an open file, on either side, is error 64 (File still open), and nothing changes. The name is compared as it was typed at OPEN, so a.txt is not A.TXT here. | 8 | ✓ | ✓ |
| **R-COPY-NAME** A name is at most eight characters, a dot and three more, in capitals or small letters; what is too long for the first part goes on in the second, and the rest is left out. A dot behind the first or second character of the second part is error 56, as in A.B.C and in ABCDEFGHI.T, where the I stands there already; A..B is A.B. An empty name, one with nothing in front of the dot, with a blank in front of a character of the same part or with one of `" + , / ; = [ ] \` is error 56 (Bad file name). A drive that is not there is error 62 (Bad drive name), and so are CRT:, LPT: and GRP:. A number is error 13 (Type mismatch). This holds for both names. When no file fits the first it is error 53 (File not found). | 25 | ✓ | ✓ |
| **R-COPY-FORM** Nothing where a name must come (behind the word, AS or TO) is error 24 (Missing operand), other wrong forms are error 2 (Syntax error). | 10 | ✓ | ✓ |
| **R-COPY-ORDER** First the names are checked, each with whether it is open, then the rest of the statement, then whether a file fits, and last whether it is the same file. | 8 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kdir.py`](../../probes/basic/spec/kdir.py) types the lines of each case at the first prompt of a National CF-3300 and of zerobas; `⏎` stands for the Return key. Each case has a disk of its own with the same eleven small files, which are listed in `FILES` in the program; one of them is read-only, one hidden and one a system file.
What is kept: what the screen shows after each command up to the next `Ok`, what the printer got, and the directory of the disk afterwards.
[Its results](../../evidence/KDR_run1.out) are compared with what the model in [`kdir_model.py`](../../probes/basic/spec/kdir_model.py) says must come out.
The cases, `[KDR COPY 0]` and on:

- 0: `['COPY"A.TXT"TO"X.TXT"']`, 1: `['COPY"a.txt"TO"x"']`, 2: `['COPY"BIG.BIN"TO"X"']`, 3: `['COPY"E.TXT"TO"X"']`, 4: `['COPY"C.BIN"TO"X"']`, 5: `['COPY"A.TXT"TO"X":PRINT 1']`, 6: `['A$="N":B$="M":COPYA$TOB$']`, 7: `['COPY"A:A.TXT"TO"A:X"']`, 8: `['COPY "N" T O "M"']`, 9: `['COPY("N")TO("M")']`, 10: `['COPY"HID.DAT"TO"X"']`, 11: `['COPY"SYS.DAT"TO"X"']`, 12: `['COPY"RO.DAT"TO"X"']`, 13: `['KILL"B.TXT":COPY"A.TXT"TO"X"']`, 14: `['COPY"A.TXT"TO"X"', 'OPEN"X"FORINPUTAS1:PRINT LOF(1)']`
- 15: `['COPY"A.TXT"TO"B.TXT"']`, 16: `['COPY"A.TXT"TO"BIG.BIN"']`, 17: `['COPY"BIG.BIN"TO"A.TXT"']`, 18: `['COPY"A.TXT"TO"RO.DAT"']`, 19: `['COPY"A.TXT"TO"HID.DAT"']`, 20: `['COPY"E.TXT"TO"B.TXT"']`
- 21: `['COPY"A.TXT"TO"A.TXT"']`, 22: `['COPY"a.txt"TO"A.TXT"']`, 23: `['COPY"A.TXT"TO"A:"']`, 24: `['COPY"*.TXT"TO"*.TXT"']`, 25: `['COPY"A.TXT"']`
- 26: `['COPY"A.TXT"TO"a.txt"']`, 27: `['COPY"a.txt"TO"a.txt"']`, 28: `['COPY"E.TXT"TO"e.txt"']`, 29: `['COPY"*.TXT"TO"a.txt"']`
- 30: `['COPY"*.TXT"TO"*.DOC"']`, 31: `['COPY"*.BIN"TO"Z"']`, 32: `['COPY"?.TXT"TO"C?.TXT"']`, 33: `['COPY"A.TXT"TO"X?.*"']`, 34: `['COPY"A.TXT"TO"?B.C"']`, 35: `['COPY"*.TXT"TO"Z.TXT"']`, 36: `['COPY"N"TO"*.X"']`, 37: `['COPY"*.DAT"TO"*.X"']`, 38: `['COPY"A.TXT"TO"*"']`, 39: `['COPY"LONGNAME.EXT"TO"X???Y*.?"']`, 40: `['KILL"A.TXT":COPY"?.TXT"TO"Z.TXT"']`, 41: `['COPY"*.NO"TO"X"']`
- 42: `['OPEN"A.TXT"FORINPUTAS1', 'COPY"A.TXT"TO"X"', 'LINEINPUT#1,A$:PRINTA$']`, 43: `['OPEN"A.TXT"FORINPUTAS1', 'COPY"a.txt"TO"X"']`, 44: `['OPEN"A.TXT"FORINPUTAS1', 'COPY"B.TXT"TO"X"', 'LINEINPUT#1,A$:PRINTA$']`, 45: `['OPEN"A.TXT"FORINPUTAS1', 'COPY"B.TXT"TO"A.TXT"']`, 46: `['OPEN"A.TXT"FORINPUTAS1', 'COPY"A.TXT"']`, 47: `['OPEN"W"FOROUTPUTAS1:?#1,"x"', 'COPY"W"TO"X"', 'CLOSE']`, 48: `['OPEN"A.TXT"FORINPUTAS1', 'COPY"*.TXT"TO"*.X"']`, 49: `['OPEN"AB.TXT"FORINPUTAS1', 'COPY"*.TXT"TO"*.X"']`
- 50: `['COPY""TO"X"']`, 51: `['COPY"Q:A.TXT"TO"X"']`, 52: `['COPY"XY:A.TXT"TO"X"']`, 53: `['COPY"A.B.C"TO"X"']`, 54: `['COPY".TXT"TO"X"']`, 55: `['COPY"A/B"TO"X"']`, 56: `['COPY5TO"X"']`, 57: `['COPYATO"X"']`, 58: `['COPY1/0TO"X"']`, 59: `['COPY"CRT:"TO"X"']`, 60: `['COPY"LPT:"TO"X"']`, 61: `['COPY"GRP:"TO"X"']`, 62: `['COPY"NO"TO"X"']`, 63: `['COPY"A.TXT"TO""']`, 64: `['COPY"A.TXT"TO"Q:A.TXT"']`, 65: `['COPY"A.TXT"TO"XY:A.TXT"']`, 66: `['COPY"A.TXT"TO"A.B.C"']`, 67: `['COPY"A.TXT"TO".TXT"']`, 68: `['COPY"A.TXT"TO"A/B"']`, 69: `['COPY"A.TXT"TO5']`, 70: `['COPY"A.TXT"TOA']`, 71: `['COPY"A.TXT"TO1/0']`, 72: `['COPY"A.TXT"TO"CRT:"']`, 73: `['COPY"A.TXT"TO"LPT:"']`, 74: `['COPY"A.TXT"TO"GRP:"']`
- 75: `['COPY']`, 76: `['COPY"A.TXT"TO']`, 77: `['COPY"A.TXT","X"']`, 78: `['COPY"A.TXT"AS"X"']`, 79: `['COPY"A.TXT"TO"X"Y']`, 80: `['COPY"A.TXT"TO"X",']`, 81: `['COPY,']`, 82: `['COPY#1TO"X"']`, 83: `['COPY"A.TXT"TO"X"5']`, 84: `['COPY"A.TXT"X']`
- 85: `['COPY"NO"']`, 86: `['COPY"NO"TO5']`, 87: `['COPY"NO"TO""']`, 88: `['COPY"NO"X']`, 89: `['COPY""']`, 90: `['COPY"NO"TO"X"Y']`, 91: `['COPY"A.TXT"TO""Y']`, 92: `['COPY"A.TXT"TO"A.TXT"Y']`
