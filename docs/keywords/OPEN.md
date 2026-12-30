<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `OPEN` — open a file or device on a numbered channel

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`OPEN "file" FOR mode AS #n` connects channel `n` to a disk file or a device, so that `PRINT #n`, `INPUT #n`, `LINE
INPUT #n` and the other channel statements can write or read it; [`CLOSE`](CLOSE.md) ends it. `MAXFILES` sets how many channels exist.

## Syntax

```
OPEN <file name> [FOR INPUT|OUTPUT|APPEND] AS [#]<n> [LEN=<record length>]
MAXFILES=<count>
```

The file name is a string expression; `OPEN A$ AS #1` works. The `#` before
the channel number may be left out.

## Details

### Modes

- **`FOR OUTPUT`** creates the file, or empties an existing one.
- **`FOR INPUT`** reads an existing file from its start.
- **`FOR APPEND`** writes after what is already there; the file must exist. The new text starts at the first end-of-file
  mark (Ctrl-Z) in the file, so a file that Disk BASIC wrote goes on where its text ends. In a file with a Ctrl-Z further
  forward, the new text goes over what stands behind it. In a file without any Ctrl-Z it starts at the end, with one
  exception: when the size is an exact multiple of 256, it goes **over the last 256 bytes, from their start**. The file
  never gets shorter. A 256-byte file of that kind with `"X"` appended starts with `X`, CR, LF and the end-of-file mark. An empty file simply starts.
- **No `FOR` at all is random access** on a disk, for [`FIELD`](FIELD.md), `GET` and
  `PUT`; `LEN=` (1 to 256) is the record length, 256 when it is left out. With a `FOR` it is a `Syntax error`, and so it is for a device that is no drive (`OPEN "CRT:" AS #1 LEN=8`) ([measured](../../probes/basic/answers/filesedges.bas)). A device that is opened without `FOR` is for output: `OPEN "GRP:" AS #1` is enough for `PRINT #1`.

### Channels and `MAXFILES`

- **Channel numbers run from 1 to `MAXFILES`**, which is 1 after start-up. `MAXFILES=n` takes 0 to 15.
- **A disk file can only be `#1` to `#6`.** From `#7` on it is `Bad file number` (52). A device such as `"CRT:"` can have any number.
- **`MAXFILES` reserves the room at once**: each channel costs 267 bytes of `FRE(0)`, whether it is opened or not.
- **Assigning `MAXFILES` closes every file and clears the variables**, even when the value does not change. It does all that `CLEAR` does: open
  `GOSUB`s and `FOR`s are gone, `ON ERROR` and `DEFINT` are off, and `READ` starts at the first `DATA` ([measured](../../probes/basic/answers/thirdreader.bas)). So does an accepted [`CLEAR`](CLEAR.md).
- **A channel already in use** is `File already open` (54); so is the same
  file opened on a second channel, in any mode. BASIC compares the names as they were typed: after `OPEN "T"`,
  `OPEN "t"` on another channel is accepted, although it is the same file. `"A:T"` is `"T"` when `A:` is the drive in use. Blanks make no difference: `"T1 .TXT"` is `"T1.TXT"`.
- **An `OPEN` that fails leaves its channel free**, so a program can try `FOR INPUT` and, after `File not found`, use the same number `FOR OUTPUT`.

### Devices

- **`"CRT:"`** (the screen) and **`"LPT:"`** (the printer) take output.
- **`"CAS:name"`** is the cassette. `FOR INPUT` searches the tape for that
  name, exactly matching upper and lower case, printing `Skip :` and `Found:` rows when it is typed; a bare `"CAS:"` takes the next ASCII file. `FOR OUTPUT` writes the
  name into the tape header. `FOR APPEND` and random access are `Bad file name` (56).
- **`"NAME:"`** can also be a cartridge's own device
  ([details](../concepts/files-and-devices.md#devices)).
- **Blanks may stand inside `OUTPUT` and `AS`**: `FOR OUT PUT`, `A S #1`; not inside `LEN`.
- **What a disk file name may hold.** At most 8 characters, a dot and 3 more; what does not fit in the name goes
  into the extension (`"TOOLONGNAME.TXT"` is `TOOLONGN.AME`) and the rest is dropped. When that leaves room in the extension, the dot that
  follows is a second one: `"ABCDEFGHI.TXT"` is `Bad file name`. A blank may only end a part:
  `"A .TXT"` is A.TXT, `"A B"` is `Bad file name`. So are control characters, `+ , / : ; = [ ] \`, a quote (`CHR$(34)`), and a second
  dot, except right after the first (`"A..B"` is A.B) and behind three characters, where it is dropped (`"A.TXT.BAK"` is A.TXT) ([measured](../../probes/basic/answers/file_channels.bas)). The same rules hold for `SAVE`, `LOAD`, `KILL`, `NAME`,
  `COPY` and `FILES`.
- **On a machine without a disk ROM** a name with no device is the cassette, and a
  drive name (`"A:X"`) is 56.
- **`"GRP:"`** is the graphics screen, for output.
  `PRINT #` draws each character's font glyph at the graphic cursor -- where
  the last `PSET`, `LINE`, `DRAW` or `PRINT #` left it -- in the foreground
  colour, setting each lit dot exactly as `PSET` would and leaving the
  others alone, then moves the cursor 8 dots right. In `SCREEN 3` each dot
  is a 4x4 block and the cursor moves 32. Reaching x 256 starts a new line
  8 dots down (32 in `SCREEN 3`); reaching y 192 goes back to the top. A
  carriage return starts a new line; every other code below 32, line feed
  included, is ignored; `CHR$(1)` followed by a code from 64 to 95 draws
  graphic character 0 to 31 (`CHR$(1);"A"` is the smiley). A comma in
  `PRINT #` always pads 14 spaces, and `TAB(n)` always pads n, on `CRT:` too: the column
  counts as 0. (The original machines differ here: on some `TAB` pads nothing, [measured](../../evidence/devtab_probe.out).) More than one `GRP:` channel may be open.

### Writing and reading

- **`PRINT #n`** writes the characters [`PRINT`](PRINT.md) would put on the
  screen, each line ended by a carriage return and a line feed; `PRINT #n
  USING` works too. [`CLOSE`](CLOSE.md) adds an end-of-file byte, Ctrl-Z
  (`CHR$(26)`), which `LOF` counts: `PRINT #1,"AB"` makes a 5-byte file.
- **`LINE INPUT #n,A$`** reads a whole line. **`INPUT #n,A,B$`** reads items:
  a number ends at a blank or a comma, and the blanks behind it with one comma or line end belong to it, so what
  `PRINT #1,5;",";6` wrote is two numbers. `12AB` is 12. A number too large for its variable is `Overflow` (6), and the next `INPUT #` goes on behind it.
- **A string item** loses its leading blanks and ends at a comma or the end of the line. Between quotes it keeps everything, commas and line ends
  included; one comma or line end right behind the second quote belongs to it, and anything else there is the next item. An empty line is an empty item: `""` or 0.
- **A line may have 255 characters.** Of a longer one, or of one with exactly 255, the rest is the next item; for 255 characters that is an empty line.
- **Text without a line end** before the Ctrl-Z is read as a line. `INPUT$` for more characters than there are is `Input past end`, and uses up what was there.
- `INPUT #` and `LINE INPUT #` swallow the line feed after the carriage return.
- **Ctrl-Z ends the file** even when more bytes follow it: [`EOF`](EOF.md) is
  true as soon as the Ctrl-Z is next, and the textbook
  `IF EOF(1) ... LINE INPUT #1` loop reads exactly the lines that were
  written. A read at the end is
  `Input past end` (55), and the variable keeps its old value.
- **Wrong direction**: `PRINT #` to a channel open for input, or `INPUT #` from
  one open for output or append, is `Bad file number` (52); either on a
  random channel is `Bad file mode` (61). A channel that is not open is
  `File not OPEN` (59).

- **The form** is `INPUT #n,` or `LINE INPUT #n,` and variables, the comma always. Without it, without a variable, or with something behind the
  last one it is `Syntax error`; in the last case the variables have their new values. A number variable in `LINE INPUT #` is `Type mismatch`, and
  the line is still to be read ([measured](../../probes/basic/answers/filesedges.bas)).
- **A disk that fills up**: the `PRINT #` that needs one more sector is `Disk full` (66), and so is the `CLOSE` after it, which leaves the channel open; a second `CLOSE`
  frees it. The file then has what did fit. `OPEN FOR OUTPUT` itself works on a full disk: the file is empty ([measured](../../probes/basic/answers/fullmerge.bas)).

### The channel header, through `VARPTR(#n)`

[`VARPTR(#n)`](VARPTR.md) gives the address of channel `n`'s file control
block: a 9-byte header, then the 256-byte record buffer. After `OPEN`,
`PEEK` reads the mode at +0 (1 input, 2 output or append, 4 random) and the
device at +4 (0 for a disk file named without a drive, 1 for `A:`, &HFC
`GRP:`, &HFD `CRT:`, &HFE `LPT:`, &HFF `CAS:`); +6 is the position in a disk
file, modulo 256: on output and append the bytes written, on input the byte read last (0 for the first), and one more
after an `EOF` call. It stays 0 for a random file ([measured](../../probes/basic/answers/file_position.out)).

### Errors

| situation | error |
|---|---|
| the file does not exist (`FOR INPUT`, `FOR APPEND`) | 53 `File not found` |
| no `AS` part (`OPEN "A" FOR INPUT`), or `LEN` without `=` | 2 `Syntax error` |
| anything after the statement (`... AS 1,2`) | 2 `Syntax error`, before the disk is touched |
| channel 0, or past `MAXFILES` | 52 `Bad file number` |
| a channel number below 0 or above 255, `LEN=0`, `LEN=257` | 5 `Illegal function call` |
| a channel number or `LEN=` below -32768 or above 32767 | 6 `Overflow` |
| a number as the name, a string as the channel or length | 13 `Type mismatch` |
| the channel is in use, or the file is open on another channel | 54 `File already open` |
| an empty name, a wildcard (`"A*.TXT"`), `CAS:` with APPEND or random | 56 `Bad file name` |
| `CRT:`, `LPT:` or `GRP:` with INPUT or APPEND, found after the whole statement is read | 56 `Bad file name` |
| `PRINT #` to `GRP:` in `SCREEN 0` or `1` (the `OPEN` itself is accepted) | 5 `Illegal function call` |
| a drive that does not exist (`"Q:X.TXT"`) | 62 `Bad drive name` |
| `MAXFILES=16`, `MAXFILES=-1` | 5 `Illegal function call` |
| `MAXFILES=65536` | 6 `Overflow` |
| `MAXFILES=15` with too little memory left | 7 `Out of memory` |

## Example

```
10 ON ERROR GOTO 110
20 OPEN "T.TXT" FOR OUTPUT AS #1
30 PRINT #1,"ONE":PRINT #1,2;3
40 CLOSE #1
50 OPEN "T.TXT" FOR INPUT AS #1
60 LINE INPUT #1,A$:INPUT #1,B,C
70 PRINT A$;B+C;EOF(1);PEEK(VARPTR(#1))
80 OPEN "HI.TXT" FOR INPUT AS #2
90 CLOSE:OPEN "NO.TXT" FOR INPUT AS #1
100 END
110 PRINT "Error";ERR:RESUME NEXT
RUN
ONE 5 -1  1
Error 52
Error 53
```

Line 80 fails because `MAXFILES` is still 1.

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_open.out)).

## Differences from the reference

- **`GRP:` draws the letters of zerobas's own BIOS font**, as the text screen does.
- **A `,` or `TAB` in `PRINT #`** to a file on disk, `CRT:` or `GRP:`: on the original machines the column to count from is what the file's block in memory happened to hold; in zerobas it is always 0.

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer
- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM

## In zerobas

- `ex_open` in [basic/filestmt.asm](../../basic/filestmt.asm) reads the whole statement: the name, the mode, `AS`; a disk ROM reads `LEN=` (H.NOFO).
- The name: `file_name` in [basic/filename.asm](../../basic/filename.asm), one routine for every file statement and for the disk ROM (`$6A0E`).
- The open: `file_open` in [basic/fileopen.inc](../../basic/fileopen.inc), for a file of any kind, `SAVE`'s and `LOAD`'s file 0 too. Every device's open goes past
  H.NULO; the disk ROM takes its own there.
- `MAXFILES` is `ex_maxfiles` in [basic/filestmt.asm](../../basic/filestmt.asm); the checks of a file's number (`fch_check`, `fch_check_nz`) and `INPUT #`
  are in [basic/files.asm](../../basic/files.asm).
- `PRINT #` is `ex_print` in [basic/print.asm](../../basic/print.asm).
- `GRP:`: a character goes through `pch_grp` in [basic/interp.asm](../../basic/interp.asm) to the BIOS's [`GRPPRT`](../bios/GRPPRT.md).
- A disk file is the disk ROM's: the open, the "is this file already open" check (`hkk_open_check` ([disk/kernel-chanout.asm](../../disk/kernel-chanout.asm))), reading and writing ([disk/kernel.asm](../../disk/kernel.asm),
  [disk/fat.asm](../../disk/fat.asm)).

The tests are `make nodev-acceptance kwsweep opengrp-acceptance closefail-acceptance dout-acceptance badfnum-acceptance nohash-acceptance fcbhdr-acceptance clearclose-acceptance castail-acceptance casprdir-acceptance nodiskopen-acceptance caswbrk-acceptance statesweep-acceptance`.

## Not measured

- The rules for files on a tape and for a cartridge's own device: [the cassette](../concepts/cassette.md) and [files and devices](../concepts/files-and-devices.md) say what is known.
- What happens when the disk is taken out while a file is open for output, and an `OPEN` when the directory is full.
- The column that `,` and `TAB` count from in `PRINT #`: the originals differ ([the known differences](../known-differences.md)).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the National CF-3300, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/open_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/open_rules.py --write` -->

**12 rules; 12 hold on the reference. Of the 1707 recorded outputs (the errors' numbers one after the other, V, the strings V$, A$ and B$, and the case's own files on the disk): 1707 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The file

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-OPEN-MODE** FOR OUTPUT makes a new file or empties the one that is there. FOR INPUT and FOR APPEND need one that is there, else error 53. Without FOR a file is for random access, and is made when it isn't there. PEEK(VARPTR(#n)) is 1 for INPUT, 2 for OUTPUT and APPEND, 4 for random access; at +4 stands 0, or 1 when the name begins with A:. | 17 | ✓ | ✓ |
| **R-OPEN-APPEND** FOR APPEND goes on at the first ^Z in the file, wherever that is, or at the end when there is none. When there is none and the length is a multiple of 256, it goes on 256 before the end. What stood behind that place stays where the new text and its ^Z do not reach. | 16 | ✓ | ✓ |
| **R-OPEN-NAME** Of the name, up to eight characters come before the dot and up to three behind it. The ninth and later ones go behind the dot, and what does not fit there is dropped. Small letters become capitals. A blank may only end a part; + , / : ; = [ ] \ * ? " and codes below 32 are error 56, and so are an empty name, one that begins with a dot, and a second dot behind the extension's first character. A drive that is not there is error 62, a longer word before the colon that is no device error 56. | 55 | ✓ | ✓ |
| **R-OPEN-DEVICE** CRT:, LPT: and GRP: can be opened FOR OUTPUT or without FOR; with INPUT or APPEND they are error 56, and so is CAS: with APPEND or without FOR. What stands behind the colon doesn't matter. At PEEK(VARPTR(#n)+4) they are 253, 254 and 252. PRINT # to GRP: on a text screen is error 5. | 24 | ✓ | ✓ |

#### 2. The channel

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-OPEN-CHANNEL** A channel that is in use is error 54, whatever the second OPEN asks for. So is a file that is open on another channel. That looks at the name as it was typed: "T" and "t" can be open together. A device may be open more than once. | 15 | ✓ | ✓ |
| **R-OPEN-NUMBER** 0 and a number above MAXFILES are error 52, and for a disk file 7 and up are too. The number is cut to a whole number. Below 0 or above 255 is error 5, below -32768 or above 32767 error 6, a string error 13. | 22 | ✓ | ✓ |
| **R-OPEN-LENGTH** LEN= is 1 to 256, cut to a whole number. Others are error 5, below -32768 or above 32767 error 6, a string error 13. With FOR it is error 2. | 28 | ✓ | ✓ |

#### 3. Text

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-OPEN-WRITE** PRINT # writes what PRINT shows, with a carriage return and a line feed at the end, or without them behind a ;. The disk gets it 256 characters at a time. A ^Z closes the file. An error in an item leaves out that item and the line's end. | 17 | ✓ | ✓ |
| **R-OPEN-READ** INPUT # skips blanks. A number ends at a blank, a comma or the line's end; words are 0. A text ends at a comma or the line's end and keeps its last blanks; one that begins with a quote ends at the next quote. LINE INPUT # takes the whole line. Both stop after 255 characters and take the line feed with the carriage return. INPUT$ takes every character as it is. Nothing left, or a ^Z, is error 55. | 31 | ✓ | ✓ |
| **R-OPEN-DIRECTION** PRINT # to a file open FOR INPUT, and INPUT # or LINE INPUT # from one FOR OUTPUT or APPEND, are error 52; INPUT$ from those is error 55. All of them are error 61 for random access and 59 for a channel that is not open. | 23 | ✓ | ✓ |

#### 4. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-OPEN-FORM** Nothing behind OPEN, AS, # or LEN= is error 24, other wrong forms are error 2. The # may be left out, and blanks may stand in OUTPUT and AS, but not in LEN. A number for the name is error 13. | 45 | ✓ | ✓ |
| **R-OPEN-ORDER** First the name is checked, then the rest of the statement up to its end, then the channel's number, then whether it is free, then the device's mode, and last the disk. So a file that is there keeps its text when the statement has an error. | 22 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kopn.py`](../../probes/basic/spec/kopn.py) runs the cases in BASIC programs with `ON ERROR` on a disk with our own small files, on a National CF-3300 and on zerobas, with `MAXFILES=8`. Each case starts with no file open, and `A$`, `B$` and `V$` empty. An `@` in a name stands for two letters of the case's own. `@W` and `@V` are new files; the others are there already, with the contents that `COPIES` in the program lists.
What is kept: the errors, `V`, the three strings, and the case's own files as the disk then holds them.
[Its results](../../evidence/KON_run1.out) are compared with what the model in [`kopn_model.py`](../../probes/basic/spec/kopn_model.py) says must come out.
The cases, `[KON OPEN 0]` and on:

- 0: `OPEN"@W"FORINPUTAS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 1: `OPEN"@W"FOROUTPUTAS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 2: `OPEN"@W"FORAPPENDAS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 3: `OPEN"@W"AS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 4: `OPEN"@C"FORINPUTAS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 5: `OPEN"@C"FOROUTPUTAS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 6: `OPEN"@C"FORAPPENDAS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 7: `OPEN"@C"AS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 8: `OPEN"@Z"FORINPUTAS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 9: `OPEN"@Z"FOROUTPUTAS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 10: `OPEN"@Z"FORAPPENDAS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 11: `OPEN"@Z"AS#1:V=PEEK(VARPTR(#1))*1000+LOF(1)`, 12: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,"AB":CLOSE:OPEN"@W"FOROUTPUTAS#1`, 13: `OPEN"@C"FOROUTPUTAS#1:PRINT#1,"x"`, 14: `OPEN"T"FORINPUTAS#1:LINEINPUT#1,A$:CLOSE:OPEN"T"FORINPUTAS#1:LINEINPUT#1,V$`, 15: `OPEN"T"FORINPUTAS#1:V=PEEK(VARPTR(#1)+4)`, 16: `OPEN"A:T"FORINPUTAS#1:V=PEEK(VARPTR(#1)+4)`
- 17: `OPEN"@C"FORAPPENDAS#1:PRINT#1,"new":V=LOF(1)`, 18: `OPEN"@E"FORAPPENDAS#1:PRINT#1,"new":V=LOF(1)`, 19: `OPEN"@K"FORAPPENDAS#1:PRINT#1,"new":V=LOF(1)`, 20: `OPEN"@L"FORAPPENDAS#1:PRINT#1,"new":V=LOF(1)`, 21: `OPEN"@M"FORAPPENDAS#1:PRINT#1,"new":V=LOF(1)`, 22: `OPEN"@Z"FORAPPENDAS#1:PRINT#1,"new":V=LOF(1)`, 23: `OPEN"@Y"FORAPPENDAS#1:PRINT#1,"new":V=LOF(1)`, 24: `OPEN"@X"FORAPPENDAS#1:PRINT#1,"new":V=LOF(1)`, 25: `OPEN"@E"FORAPPENDAS#1:PRINT#1,"TWO":CLOSE:OPEN"@E"FORAPPENDAS#1:PRINT#1,"THREE"`, 26: `OPEN"@E"FORAPPENDAS#1`, 27: `OPEN"@C"FORAPPENDAS#1:CLOSE:V=1`, 28: `OPEN"@K"FORAPPENDAS#1`, 29: `OPEN"@M"FORAPPENDAS#1`, 30: `OPEN"@N"FORAPPENDAS#1:PRINT#1,"new"`, 31: `OPEN"@U"FORAPPENDAS#1:PRINT#1,"new"`, 32: `OPEN"@E"FORAPPENDAS#1:PRINT#1,STRING$(255,"z")`
- 33: `OPEN"T"FORINPUTAS#1:OPEN"@W"FOROUTPUTAS#1`, 34: `OPEN"T"FORINPUTAS#1:OPEN"NO"FORINPUTAS#1`, 35: `OPEN"T"FORINPUTAS#1:OPEN"CRT:"FOROUTPUTAS#1`, 36: `OPEN"T"FORINPUTAS#1:OPEN"T"FORINPUTAS#2`, 37: `OPEN"T"FORINPUTAS#1:OPEN"A:T"FORINPUTAS#2`, 38: `OPEN"@C"AS#1:OPEN"@C"AS#2`, 39: `OPEN"@W"FOROUTPUTAS#1:OPEN"@W"FORINPUTAS#2`, 40: `OPEN"@W"FOROUTPUTAS#1:OPEN"@V"FOROUTPUTAS#2`, 41: `OPEN"T"FORINPUTAS#1:OPEN"I"FORINPUTAS#6:LINEINPUT#6,V$:LINEINPUT#1,A$`, 42: `OPEN"T"FORINPUTAS#1:CLOSE:OPEN"I"FORINPUTAS#1:INPUT#1,V`, 43: `OPEN"CRT:"FOROUTPUTAS#1:OPEN"CRT:"FOROUTPUTAS#2:V=1`, 44: `OPEN"LPT:"FOROUTPUTAS#8:V=1`, 45: `OPEN"GRP:"FOROUTPUTAS#1:OPEN"GRP:"FOROUTPUTAS#2:V=1`, 46: `OPEN"T"FORINPUTAS#1:CLOSE#2:OPEN"t"FORINPUTAS#3`, 47: `OPEN"@C"FORINPUTAS#1:OPEN"@c"FORINPUTAS#2:LINEINPUT#2,V$`
- 48: `OPEN"T"FORINPUTAS#0:V=1`, 49: `OPEN"T"FORINPUTAS#6:V=1`, 50: `OPEN"T"FORINPUTAS#7:V=1`, 51: `OPEN"T"FORINPUTAS#8:V=1`, 52: `OPEN"T"FORINPUTAS#9:V=1`, 53: `OPEN"T"FORINPUTAS#16:V=1`, 54: `OPEN"T"FORINPUTAS#32767:V=1`, 55: `OPEN"T"FORINPUTAS#32768:V=1`, 56: `OPEN"T"FORINPUTAS#-32768:V=1`, 57: `OPEN"T"FORINPUTAS#-32769:V=1`, 58: `OPEN"T"FORINPUTAS#-1:V=1`, 59: `OPEN"T"FORINPUTAS#-.9:V=1`, 60: `OPEN"T"FORINPUTAS#255:V=1`, 61: `OPEN"T"FORINPUTAS#256:V=1`, 62: `OPEN"T"FORINPUTAS#"A":V=1`, 63: `OPEN"T"FORINPUTAS#A$:V=1`, 64: `OPEN"T"FORINPUTAS#1/0:V=1`, 65: `OPEN"T"FORINPUTAS#A%:V=1`, 66: `OPEN"CRT:"FOROUTPUTAS#0:V=1`, 67: `OPEN"CRT:"FOROUTPUTAS#7:V=1`, 68: `OPEN"CRT:"FOROUTPUTAS#8:V=1`, 69: `OPEN"CRT:"FOROUTPUTAS#9:V=1`
- 70: `OPEN"@C"AS#1LEN=1:GET#1,1:PUT#1,1:V=LOF(1)`, 71: `OPEN"@C"AS#1LEN=2.9:GET#1,1:PUT#1,1:V=LOF(1)`, 72: `OPEN"@C"AS#1LEN=128:GET#1,1:PUT#1,1:V=LOF(1)`, 73: `OPEN"@C"AS#1LEN=256:GET#1,1:PUT#1,1:V=LOF(1)`, 74: `OPEN"@C"AS#1LEN=0:GET#1,1:PUT#1,1:V=LOF(1)`, 75: `OPEN"@C"AS#1LEN=.9:GET#1,1:PUT#1,1:V=LOF(1)`, 76: `OPEN"@C"AS#1LEN=256.9:GET#1,1:PUT#1,1:V=LOF(1)`, 77: `OPEN"@C"AS#1LEN=257:GET#1,1:PUT#1,1:V=LOF(1)`, 78: `OPEN"@C"AS#1LEN=65535:GET#1,1:PUT#1,1:V=LOF(1)`, 79: `OPEN"@C"AS#1LEN=65536:GET#1,1:PUT#1,1:V=LOF(1)`, 80: `OPEN"@C"AS#1LEN=32767:GET#1,1:PUT#1,1:V=LOF(1)`, 81: `OPEN"@C"AS#1LEN=32768:GET#1,1:PUT#1,1:V=LOF(1)`, 82: `OPEN"@C"AS#1LEN=-32768:GET#1,1:PUT#1,1:V=LOF(1)`, 83: `OPEN"@C"AS#1LEN=-32769:GET#1,1:PUT#1,1:V=LOF(1)`, 84: `OPEN"@C"AS#1LEN=-1:GET#1,1:PUT#1,1:V=LOF(1)`, 85: `OPEN"@C"AS#1LEN=-.9:GET#1,1:PUT#1,1:V=LOF(1)`, 86: `OPEN"@C"AS#1LEN=255:GET#1,1:PUT#1,1:V=LOF(1)`, 87: `OPEN"@C"AS#1LEN=256:GET#1,1:PUT#1,1:V=LOF(1)`, 88: `OPEN"@C"AS#1LEN="A":GET#1,1:PUT#1,1:V=LOF(1)`, 89: `OPEN"@C"AS#1LEN=A$:GET#1,1:PUT#1,1:V=LOF(1)`, 90: `OPEN"@C"AS#1LEN=1/0:GET#1,1:PUT#1,1:V=LOF(1)`, 91: `OPEN"@C"AS#1LEN=A%:GET#1,1:PUT#1,1:V=LOF(1)`, 92: `OPEN"T"FORINPUTAS#1LEN=8:LINEINPUT#1,V$`, 93: `OPEN"@W"FOROUTPUTAS#1LEN=8:PRINT#1,"ABCDEFGHIJ"`, 94: `OPEN"T"FORINPUTAS#1LEN=0`, 95: `OPEN"T"FORINPUTAS#1LEN=257`, 96: `OPEN"CRT:"FOROUTPUTAS#1LEN=8:V=1`, 97: `OPEN"CRT:"FOROUTPUTAS#1LEN=0:V=1`
- 98: `OPEN"@b.txt"FOROUTPUTAS#1`, 99: `OPEN"@LONGNAME.TXT"FOROUTPUTAS#1`, 100: `OPEN"@LONGNAMEANDMORE"FOROUTPUTAS#1`, 101: `OPEN"@NAME.TEXT"FOROUTPUTAS#1`, 102: `OPEN"@.T"FOROUTPUTAS#1`, 103: `OPEN"@N."FOROUTPUTAS#1`, 104: `OPEN"@ .TXT"FOROUTPUTAS#1`, 105: `OPEN"@ B"FOROUTPUTAS#1`, 106: `OPEN"@N. T"FOROUTPUTAS#1`, 107: `OPEN"@N.T X"FOROUTPUTAS#1`, 108: `OPEN"@A..B"FOROUTPUTAS#1`, 109: `OPEN"@A.B.C"FOROUTPUTAS#1`, 110: `OPEN"@A...B"FOROUTPUTAS#1`, 111: `OPEN"A:@W"FOROUTPUTAS#1`, 112: `OPEN"a:@W"FOROUTPUTAS#1`, 113: `OPEN"Q:@W"FOROUTPUTAS#1`, 114: `OPEN"I:@W"FOROUTPUTAS#1`, 115: `OPEN"1:@W"FOROUTPUTAS#1`, 116: `OPEN":@W"FOROUTPUTAS#1`, 117: `OPEN"AB:@W"FOROUTPUTAS#1`, 118: `OPEN"A:"FOROUTPUTAS#1`, 119: `OPEN"A::@W"FOROUTPUTAS#1`, 120: `OPEN" @W"FOROUTPUTAS#1`, 121: `OPEN"@W "FOROUTPUTAS#1`, 122: `OPEN""FOROUTPUTAS#1`, 123: `OPEN" "FOROUTPUTAS#1`, 124: `OPEN"."FOROUTPUTAS#1`, 125: `OPEN".@"FOROUTPUTAS#1`, 126: `OPEN".."FOROUTPUTAS#1`, 127: `OPEN"@*"FOROUTPUTAS#1`, 128: `OPEN"@?"FOROUTPUTAS#1`, 129: `OPEN"@.*"FOROUTPUTAS#1`, 130: `OPEN"@+"FOROUTPUTAS#1`, 131: `OPEN"@,"FOROUTPUTAS#1`, 132: `OPEN"@/"FOROUTPUTAS#1`, 133: `OPEN"@;"FOROUTPUTAS#1`, 134: `OPEN"@="FOROUTPUTAS#1`, 135: `OPEN"@["FOROUTPUTAS#1`, 136: `OPEN"@]"FOROUTPUTAS#1`, 137: `OPEN"@\"FOROUTPUTAS#1`, 138: `OPEN"@<"FOROUTPUTAS#1`, 139: `OPEN"@>"FOROUTPUTAS#1`, 140: `OPEN"@|"FOROUTPUTAS#1`, 141: `OPEN"@!#$%&'()-"FOROUTPUTAS#1`, 142: `OPEN"@^_`{}~"FOROUTPUTAS#1`, 143: `OPEN"@1"FOROUTPUTAS#1`, 144: `OPEN"\@W"FOROUTPUTAS#1`, 145: `OPEN"@"+CHR$(0)+"T"FOROUTPUTAS#1`, 146: `OPEN"@"+CHR$(9)+"T"FOROUTPUTAS#1`, 147: `OPEN"@"+CHR$(31)+"T"FOROUTPUTAS#1`, 148: `OPEN"@"+CHR$(34)+"T"FOROUTPUTAS#1`, 149: `OPEN"@"+CHR$(127)+"T"FOROUTPUTAS#1`, 150: `OPEN"@"+CHR$(128)+"T"FOROUTPUTAS#1`, 151: `OPEN"@"+CHR$(229)+"T"FOROUTPUTAS#1`, 152: `OPEN"@"+CHR$(255)+"T"FOROUTPUTAS#1`
- 153: `OPEN"CRT:"FORINPUTAS#1:V=1`, 154: `OPEN"CRT:"FOROUTPUTAS#1:V=1`, 155: `OPEN"CRT:"FORAPPENDAS#1:V=1`, 156: `OPEN"CRT:"AS#1:V=1`, 157: `OPEN"LPT:"FORINPUTAS#1:V=1`, 158: `OPEN"LPT:"FOROUTPUTAS#1:V=1`, 159: `OPEN"LPT:"FORAPPENDAS#1:V=1`, 160: `OPEN"LPT:"AS#1:V=1`, 161: `OPEN"GRP:"FORINPUTAS#1:V=1`, 162: `OPEN"GRP:"FOROUTPUTAS#1:V=1`, 163: `OPEN"GRP:"FORAPPENDAS#1:V=1`, 164: `OPEN"GRP:"AS#1:V=1`, 165: `OPEN"CAS:"AS#1:V=1`, 166: `OPEN"crt:"AS#1:V=1`, 167: `OPEN"CRT:X"AS#1:V=1`, 168: `OPEN"CRT"AS#1:V=1`, 169: `OPEN"CRT:CRT:"AS#1:V=1`, 170: `OPEN"XYZ:"AS#1:V=1`, 171: `OPEN"CRTX:"AS#1:V=1`, 172: `OPEN"CAS:"FORAPPENDAS#1`, 173: `OPEN"CRT:"FOROUTPUTAS#1:V=PEEK(VARPTR(#1)+4)`, 174: `OPEN"LPT:"FOROUTPUTAS#1:V=PEEK(VARPTR(#1)+4)`, 175: `OPEN"GRP:"FOROUTPUTAS#1:V=PEEK(VARPTR(#1)+4)`, 176: `OPEN"GRP:"FOROUTPUTAS#1:PRINT#1,"A"`
- 177: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,"AB"`, 178: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,1;-2;.5`, 179: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,"A";`, 180: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,"A";CHR$(26);"B"`, 181: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,""`, 182: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,USING"##.#";1.25`, 183: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,STRING$(100,"-")`, 184: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,A%`, 185: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,"A":PRINT#1,"B"`, 186: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,1/0`, 187: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,A$;"x"`, 188: `OPEN"@W"FOROUTPUTAS#1:PRINT#1`, 189: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,`, 190: `OPEN"@W"FOROUTPUTAS#1:PRINT#2,"A"`, 191: `OPEN"@W"FOROUTPUTAS#1:PRINT1,"A"`, 192: `OPEN"@W"FOROUTPUTAS#1:FORI=1TO99:PRINT#1,I;:NEXT:V=LOF(1)`, 193: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,STRING$(255,"q");:V=LOF(1):PRINT#1,"r";:V=V*1000+LOF(1)`
- 194: `OPEN"I"FORINPUTAS#1:INPUT#1,V`, 195: `OPEN"I"FORINPUTAS#1:INPUT#1,V$`, 196: `OPEN"I"FORINPUTAS#1:INPUT#1,A$,B$,V$`, 197: `OPEN"I"FORINPUTAS#1:INPUT#1,A,A$,B$,V`, 198: `OPEN"I"FORINPUTAS#1:INPUT#1,A,A$,B$,X,V,Y`, 199: `OPEN"I"FORINPUTAS#1:LINEINPUT#1,V$`, 200: `OPEN"I"FORINPUTAS#1:LINEINPUT#1,A$:LINEINPUT#1,V$`, 201: `OPEN"I"FORINPUTAS#1:LINEINPUT#1,A$:INPUT#1,V,A,B$,V$`, 202: `OPEN"I"FORINPUTAS#1:FORI=1TO4:LINEINPUT#1,A$:NEXT:INPUT#1,V$,B$`, 203: `OPEN"I"FORINPUTAS#1:FORI=1TO5:LINEINPUT#1,A$:NEXT:INPUT#1,A$,B$,V$`, 204: `OPEN"I"FORINPUTAS#1:FORI=1TO6:LINEINPUT#1,A$:NEXT:INPUT#1,V$:INPUT#1,A$`, 205: `OPEN"I"FORINPUTAS#1:V$=INPUT$(5,#1)`, 206: `OPEN"I"FORINPUTAS#1:V$=INPUT$(5,1)`, 207: `OPEN"I"FORINPUTAS#1:V$=INPUT$(18,#1):INPUT#1,V`, 208: `OPEN"I"FORINPUTAS#1:INPUT#1,A%,A$,B$:V=A%`, 209: `OPEN"I"FORINPUTAS#1:INPUT#1,A:INPUT#1,V`, 210: `OPEN"T"FORINPUTAS#1:INPUT#1,V`, 211: `OPEN"T"FORINPUTAS#1:INPUT#1,V$,V`, 212: `OPEN"T"FORINPUTAS#1:LINEINPUT#1,V$:LINEINPUT#1,V$:LINEINPUT#1,V$`, 213: `OPEN"@M"FORINPUTAS#1:LINEINPUT#1,V$:LINEINPUT#1,A$`, 214: `OPEN"@Z"FORINPUTAS#1:INPUT#1,V$`, 215: `OPEN"@C"FORINPUTAS#1:LINEINPUT#1,V$`, 216: `OPEN"@K"FORINPUTAS#1:LINEINPUT#1,V$:LINEINPUT#1,A$`, 217: `OPEN"@K"FORINPUTAS#1:INPUT#1,V$:INPUT#1,A$`, 218: `OPEN"T"FORINPUTAS#1:V$=INPUT$(12,#1)`, 219: `OPEN"T"FORINPUTAS#1:LINEINPUT#1,V`, 220: `OPEN"T"FORINPUTAS#1:INPUT#1`, 221: `OPEN"T"FORINPUTAS#1:INPUT#1,`, 222: `OPEN"T"FORINPUTAS#1:INPUT#1;V$`, 223: `OPEN"T"FORINPUTAS#1:LINEINPUT#1,A$,B$`, 224: `OPEN"T"FORINPUTAS#1:V$=INPUT$(0,#1)`
- 225: `OPEN"T"FORINPUTAS#1:PRINT#1,"A"`, 226: `OPEN"T"FORINPUTAS#1:INPUT#1,V$`, 227: `OPEN"T"FORINPUTAS#1:LINEINPUT#1,V$`, 228: `OPEN"T"FORINPUTAS#1:V$=INPUT$(1,#1)`, 229: `OPEN"@W"FOROUTPUTAS#1:PRINT#1,"A"`, 230: `OPEN"@W"FOROUTPUTAS#1:INPUT#1,V$`, 231: `OPEN"@W"FOROUTPUTAS#1:LINEINPUT#1,V$`, 232: `OPEN"@W"FOROUTPUTAS#1:V$=INPUT$(1,#1)`, 233: `OPEN"@C"FORAPPENDAS#1:PRINT#1,"A"`, 234: `OPEN"@C"FORAPPENDAS#1:INPUT#1,V$`, 235: `OPEN"@C"FORAPPENDAS#1:LINEINPUT#1,V$`, 236: `OPEN"@C"FORAPPENDAS#1:V$=INPUT$(1,#1)`, 237: `OPEN"@C"AS#1:PRINT#1,"A"`, 238: `OPEN"@C"AS#1:INPUT#1,V$`, 239: `OPEN"@C"AS#1:LINEINPUT#1,V$`, 240: `OPEN"@C"AS#1:V$=INPUT$(1,#1)`, 241: `V=1:PRINT#1,"A"`, 242: `V=1:INPUT#1,V$`, 243: `V=1:LINEINPUT#1,V$`, 244: `V=1:V$=INPUT$(1,#1)`, 245: `OPEN"CRT:"FOROUTPUTAS#1:INPUT#1,V$`, 246: `OPEN"CRT:"FOROUTPUTAS#1:LINEINPUT#1,V$`, 247: `OPEN"CRT:"FOROUTPUTAS#1:V$=INPUT$(1,#1)`
- 248: `OPEN`, 249: `OPEN"@W"`, 250: `OPEN"@W"FOR`, 251: `OPEN"@W"FOROUTPUT`, 252: `OPEN"@W"FOROUTPUTAS`, 253: `OPEN"@W"FOROUTPUTAS#`, 254: `OPEN"@W"FOROUTPUTAS#1LEN`, 255: `OPEN"@W"FOROUTPUTAS#1LEN=`, 256: `OPEN"@W"FOROUTPUTAS#1LEN8`, 257: `OPEN"@W"FOROUTPUTAS#1LEN=8X`, 258: `OPEN"@W"FOROUTPUTAS#1,`, 259: `OPEN"@W"FOROUTPUTAS#1,8`, 260: `OPEN"@W"FOROUTPUTAS#1X`, 261: `OPEN"@W"FOR OUT PUT A S #1`, 262: `OPEN"@W"FOROUTPUTAS1`, 263: `OPEN"@W"FOR"OUTPUT"AS#1`, 264: `OPEN"@W"FORRANDOMAS#1`, 265: `OPEN"@W"FORINPUTOUTPUTAS#1`, 266: `OPEN("@W")FOROUTPUTAS#1`, 267: `OPEN"@"+"W"FOROUTPUTAS#1`, 268: `X$="@W":OPENX$FOROUTPUTAS#1`, 269: `OPENAS#1`, 270: `OPEN"O",#1,"@W"`, 271: `OPEN"@W"FOROUTPUTAS#(1)`, 272: `OPEN"@W"FOROUTPUTAS(1)`, 273: `OPEN"@W"FOROUTPUTAS#1.9`, 274: `OPEN"@W"FOROUTPUTAS##1`, 275: `OPEN"@W",FOROUTPUTAS#1`, 276: `OPEN"@W"OUTPUTAS#1`, 277: `OPEN"@W"AS#1FOROUTPUT`, 278: `OPEN"@W"FOROUTPUTAS#1 L E N = 8`, 279: `OPEN"@C"AS#1LEN`, 280: `OPEN"@C"AS#1LEN=`, 281: `OPEN"@C"AS#1LEN8`, 282: `OPEN"@C"AS#1LEN=8X`, 283: `OPEN"@C"AS#1LEN=8,`, 284: `OPEN"@C"AS#1LEN(8)`, 285: `OPEN"@C"AS#1L E N = 8`, 286: `OPEN"@C"AS#1LEN=(8)`, 287: `OPEN"@C"AS#1 LEN = 8 `, 288: `OPEN"@C"AS#1X`, 289: `OPEN5AS#1`, 290: `OPENAAS#1`, 291: `OPEN1/0AS#1`, 292: `OPENA$AS#1`
- 293: `OPEN"NO"FORINPUTAS#9`, 294: `OPEN""FORINPUTAS#9`, 295: `OPEN"Q:X"AS#9`, 296: `OPEN5AS#9`, 297: `OPEN"CRT:"FORINPUTAS#9`, 298: `OPEN"CRT:"FORINPUTAS#1X`, 299: `OPEN"NO"FORINPUTAS#1LEN=0`, 300: `OPEN"NO"FORINPUTAS#9LEN=0`, 301: `OPEN"NO"FORINPUTAS#1X`, 302: `OPEN"T"FORINPUTAS#1:OPEN""AS#1`, 303: `OPEN"T"FORINPUTAS#1:OPEN"NO"FORINPUTAS#1LEN=0`, 304: `OPEN""FORX`, 305: `OPEN"Q:X"FORX`, 306: `OPEN"NO"FORINPUTAS#1/0`, 307: `OPEN"XYZ:"FORINPUTAS#9`, 308: `OPEN"@C"FOROUTPUTAS#9`, 309: `OPEN"@C"FOROUTPUTAS#1LEN=0`, 310: `OPEN"@C"FOROUTPUTAS#1X`, 311: `OPEN"@C"FOROUTPUTAS#7`, 312: `OPEN"NO"FORINPUTAS#7`, 313: `OPEN"@W"FOROUTPUTAS#7LEN=0`, 314: `OPEN"T"FORINPUTAS#1:OPEN"CRT:"FORINPUTAS#1`
