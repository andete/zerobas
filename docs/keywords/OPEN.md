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
- **`FOR APPEND`** writes after what is already there; the file must exist. One exception: when the file does **not** end
  in an end-of-file mark (Ctrl-Z) and its size is an exact multiple of 256,
  the new text goes **over the last 256 bytes, from their start**, instead
  of after them, and the file keeps its size. A 256-byte file of that kind
  with `"X"` appended starts with `X`, CR, LF and the end-of-file mark. Files
  that Disk BASIC wrote always end in Ctrl-Z, so they append correctly;
  the loss only reaches files written by other programs.
- **No `FOR` at all is random access**, for [`FIELD`](FIELD.md), `GET` and
  `PUT`; `LEN=` (1 to 256) is the record length. With a `FOR` it is a
  `Syntax error`.

### Channels and `MAXFILES`

- **Channel numbers run from 1 to `MAXFILES`**, which is 1 after start-up. `MAXFILES=n` takes 0 to 15.
- **A disk file can only be `#1` to `#6`.** From `#7` on it is `Bad file number` (52). A device such as `"CRT:"` can have any number.
- **`MAXFILES` reserves the room at once**: each channel costs 267 bytes of `FRE(0)`, whether it is opened or not.
- **Assigning `MAXFILES` closes every file and clears the variables**, even
  when the value does not change. So does an accepted [`CLEAR`](CLEAR.md).
- **A channel already in use** is `File already open` (54); so is the same
  file opened on a second channel, in any mode.

### Devices

- **`"CRT:"`** (the screen) and **`"LPT:"`** (the printer) take output.
- **`"CAS:name"`** is the cassette. `FOR INPUT` searches the tape for that
  name, exactly matching upper and lower case, printing `Skip :` and `Found:`
  rows; a bare `"CAS:"` takes the next ASCII file. `FOR OUTPUT` writes the
  name into the tape header. `FOR APPEND` and random access are `Bad file name` (56).
- **`"NAME:"`** can also be a cartridge's own device
  ([details](../concepts/files-and-devices.md#devices)).
- **Blanks may stand inside the words** behind the name: `FOR OUT PUT`, `A S #1`.
- **What a disk file name may hold.** At most 8 characters, a dot and 3 more; what does not fit in the name goes
  into the extension (`"TOOLONGNAME.TXT"` is `TOOLONGN.AME`) and the rest is dropped. A blank may only end a part:
  `"A .TXT"` is A.TXT, `"A B"` is `Bad file name`. So are control characters, `+ , / : ; = [ ] \`, and a second
  dot, except right after the first (`"A..B"` is A.B). The same rules hold for `SAVE`, `LOAD`, `KILL`, `NAME`,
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
  a number ends at a blank or a comma; a string item loses its leading
  blanks and ends at a comma or the end of the line; a quoted string keeps
  everything between the quotes, commas included. Both statements swallow
  the line feed after the carriage return.
- **Ctrl-Z ends the file** even when more bytes follow it: [`EOF`](EOF.md) is
  true as soon as the Ctrl-Z is next, and the textbook
  `IF EOF(1) ... LINE INPUT #1` loop reads exactly the lines that were
  written. A read at the end is
  `Input past end` (55), and the variable keeps its old value.
- **Wrong direction**: `PRINT #` to a channel open for input, or `INPUT #` from
  one open for output or append, is `Bad file number` (52); either on a
  random channel is `Bad file mode` (61). A channel that is not open is
  `File not OPEN` (59).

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

The tests are `make nodev-acceptance kwsweep opengrp-acceptance closefail-acceptance dout-acceptance badfnum-acceptance nohash-acceptance fcbhdr-acceptance clearclose-acceptance castail-acceptance casprdir-acceptance nodiskopen-acceptance caswbrk-acceptance kwram`.
