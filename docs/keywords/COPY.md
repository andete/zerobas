<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `COPY` — copy a file on the disk

> **Compared with the real machines:** no difference known.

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
- **An existing destination is overwritten**, silently.
- **A drive without a name** keeps the name: `COPY "A.TXT" TO "B:"`. As the source it means every file, so `COPY "A:" TO "B:"` copies the disk. With one
  drive the machine asks for each disk in turn ([drives](../concepts/disk.md)).
- **The copy keeps the source's date and time**; it is not stamped with the
  current date.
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
  `Illegal function call` (error 5) — after every real copy is made:
  `COPY "*.BAS" TO "Z.BAS"` copies three files into `Z.BAS` and then stops
  with error 5. If the copy lands in an earlier free place in the directory
  (after a `KILL`), it is not met again and there is no error.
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

None known.

## On MSX2 and up

`COPY` also copies pictures there, in `SCREEN 5` to `8`, between the screen, an array and a disk file:

```
COPY (x,y)-(x,y)[,page] TO (x,y)[,[page][,operation]]
COPY (x,y)-(x,y)[,page] TO <array or file name>
COPY <array or file name>[,direction] TO (x,y)[,[page][,operation]]
COPY <array> TO <file name>
COPY <file name> TO <array>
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
- **`COPY` from screen to screen does not wait** until the VDP is done.

| situation | error |
|---|---|
| a picture to or from the screen in `SCREEN 0` to `4` | 5 `Illegal function call` |
| a page, direction or operation that is not there | 5, 5 and 2 |
| the array is too small, or not there | 5 `Illegal function call` |
| an array to an array, or a direction without the screen behind `TO` | 2 `Syntax error` |
| what comes from an array or a file is not a picture | 5 `Illegal function call` |
| the file ends before the picture does | 55 `Input past end` |
| the file is not there | 53 `File not found` |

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
| a number instead of a name (`COPY 5 TO "B"`) | 13 `Type mismatch` |
| no disk in the drive | 70 `Disk offline` |

Not measured: a disk that fills up during the copy, a
write-protected disk with no file open, and device names (`CRT:`, `LPT:`,
`CAS:`) as source or destination.

## Related concepts

- [How the ROMs fit together](../concepts/rom-layout.md)

## In zerobas

`ex_copy` in [basic/str-engine.asm](../../basic/str-engine.asm) calls the hook H.COPY; without a disk ROM that is `Illegal function call`. In the disk ROM `hk_copy`
([disk/kernel-filecmd.asm](../../disk/kernel-filecmd.asm)) reads the two names, checks behind each that the file is not open, and copies every match. It works under
MS-BASIC too.

The tests are `make copy-acceptance kwsweep nodisk-acceptance kwram`.
