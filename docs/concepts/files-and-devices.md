<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# Files and devices — numbered channels to the disk, the tape, the screen and the printer

> **Compared with the real machines:** every everyday use of a channel agrees; two rare differences are listed
> [below](#differences-from-the-reference).

## Summary

MSX BASIC reaches files and devices through **numbered channels**. `OPEN`
connects a number to a disk file, the cassette, the screen or the printer;
`PRINT #`, `INPUT #`, `LINE INPUT #`, `INPUT$`, `GET #` and `PUT #` move data;
`EOF`, `LOC` and `LOF` ask where it stands; `CLOSE` finishes it. Each device
refuses what it cannot do with a specific error.

How many channels exist is set by `MAXFILES`, 1 after start-up; each one
reserves a block of memory at once, which `VARPTR(#n)` finds.

## How it works

### Channels and `MAXFILES`

- **Channel numbers run from 1 to `MAXFILES`**; `MAXFILES=n` takes 0 to 15.
  A disk file can only be `#1` to `#6`; above that it is `Bad file number` (52).
  A fraction is truncated (`MAXFILES=15.9` is 15); 16, a negative number or
  32767 is `Illegal function call` (5); outside −32768..32767 it is
  `Overflow` (6).
- **The room is reserved at once**: each channel costs 267 bytes of `FRE(0)`,
  opened or not, and `OPEN` itself costs nothing more. The string space (`FRE("")`) is not touched.
- **Setting `MAXFILES` closes every file and clears the variables**, even to the same value, with [all that `CLEAR` does](variables.md#what-clears-variables); so does an accepted `CLEAR`.
- **A `MAXFILES` that does not fit in memory** is `Out of memory`: the files are
  closed and the open `GOSUB`s and `FOR`s are gone, the count and the variables
  stay as they were.
- **Channel 0 is not for programs**: `OPEN ... AS #0` is `Bad file number`
  (52), and `CLOSE #0` does nothing. It is the channel
  `LOAD` and `SAVE` use.

### Devices

| name | device | modes |
|---|---|---|
| `"X.DAT"`, `"A:X.DAT"` | a disk file | `INPUT`, `OUTPUT`, `APPEND`, random |
| `"CAS:name"` | the cassette | `INPUT`, `OUTPUT` |
| `"CRT:"` | the screen | output only |
| `"LPT:"` | the printer | output only |
| `"GRP:"` | text on the graphics screen | output only |
| `"MEM:name"` | the [RAM disk](ram-disk.md) of an MSX2 and up | `INPUT`, `OUTPUT`, `APPEND` |
| `"NAME:"` | a cartridge with a `DEVICE` word in its header | the cartridge decides |

- **With no `FOR` clause** a disk file is opened for random access, and a
  `CRT:` or `LPT:` channel for output.
- **On a diskless machine** a name with no device is the cassette, and a
  drive name (`"A:X"`) is `Bad file name` (56).
- **`"B:X"`** on a machine with one drive asks for the other disk first ([disk](disk.md)). A drive that does not exist, such as `"Q:X"`, is
  `Bad drive name` (62), or `Bad file name` (56) without a disk ROM.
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
  `PRINT #` always pads 14 spaces. More than one `GRP:` channel may be open.
  `PRINT #` in `SCREEN 0` or `1` is `Illegal function call` (5); the
  `OPEN` is accepted there. Details: [`OPEN`](../keywords/OPEN.md).
- **Any other name with a `:`** is asked of the cartridges that have a
  `DEVICE` word in their header, in slot order; when none answers it is
  `Bad file name` (56). With a disk ROM a single letter is always a drive.
  [Below](#how-a-cartridges-device-is-called) is how it is called.
- The cassette is [cassette.md](cassette.md).

### Sequential and random access

**Sequential** channels carry text. `PRINT #n` writes what `PRINT` would put
on the screen, each line ended by a carriage return and a line feed; `CLOSE`
adds an end-of-file byte, Ctrl-Z (`CHR$(26)`). `FOR APPEND` looks for the first Ctrl-Z in the
file and writes over it, so text appended to a closed file reads back as one stream. `LINE
INPUT #` reads a line, `INPUT #` reads items as `INPUT` does, `INPUT$(n,#f)`
reads n raw bytes. A read stops at the first Ctrl-Z, even if more bytes
follow it; reading past it is `Input past end` (55). `INPUT #` and `LINE INPUT #` drop zero bytes, but one
in front of the end still counts as an item: an empty string, or 0.

**Random** channels (`OPEN "f" AS #n LEN=r`) hold fixed records of 1 to 256
bytes. `FIELD` names pieces of the channel's record buffer, `LSET` and `RSET`
fill them, `PUT #n,k` writes the buffer to record k, `GET #n,k` reads record k
into it. Records are numbered from 1.

| ask | sequential input | sequential output / append | random |
|---|---|---|---|
| `EOF(n)` | −1 when the next byte is the end or Ctrl-Z | error 61 | error 61 |
| `LOF(n)` | the file's size | moves in whole 256-byte records | the size, including records just `PUT` |
| `LOC(n)` | the bytes taken from the disk so far, 256 at a time | moves in whole 256-byte records | the record of the last `GET` or `PUT` |

`LOF` is the full size (76800 after `PUT #1,300` at `LEN=256`). A random
file's directory entry is written at `CLOSE`, not at each `PUT`.

### How a cartridge's device is called

The word at `$4006` or `$8006` in the ROM's header is the address of its handler. BASIC calls it in the ROM's slot.

- **Is the name yours?** A = `$FF`, and the name stands at `PROCNM` (`$FD89`) in capitals, with a 0 behind it and without the colon. The handler
  answers with the carry flag set for no, or clear for yes, with the number of the device, 0 to 3, in A.
- **Every other call** has the number of the device in `DEVICE` (`$FD99`), HL = the file's block and in A what is asked:

| A | asked | |
|---|---|---|
| 0 | `OPEN` | E = 1 for `INPUT`, 2 `OUTPUT`, 8 `APPEND`, 4 without `FOR`. The handler puts the block's address in `PTRFIL` (`$F864`) and E in the block's first byte |
| 2 | `CLOSE` | |
| 4 | `GET` or `PUT` | B = 0 for `GET`, `$80` for `PUT`; DE = the text behind the file number. HL = the text behind what it has read |
| 6 | write a byte | in C |
| 8 | read a byte | in A; the carry flag means the end |
| 10, 12, 14, 16 | `LOC`, `LOF`, `EOF`, `FPOS` | the value in `DAC` (`$F7F6`), its type in `VALTYP` (`$F663`) |
| 18 | take back a byte | in C: the next read gives it again |

### What each device refuses

| statement | wrong direction or mode | `LPT:` / `CRT:` | `CAS:` |
|---|---|---|---|
| `PRINT #` | to an input channel: 52; to a random one: 61 | works | to an input channel: 52 |
| `INPUT #`, `LINE INPUT #` | from an output channel: 52; random: 61 | — | from an output channel: 52 |
| `GET #`, `PUT #` | a sequential disk file: 61 | `LPT:`: 58 `Sequential I/O only` | 58 |
| `FIELD` | a sequential disk file: 61 | `LPT:`: 5 | 5 |
| `INPUT$(n,#f)` | from an output channel: 55; random: 61 | `LPT:`: 55 | output channel: 55; input channel reads |
| `EOF`, `LOF` | see the table above | `CRT:`: 5 | `EOF` works on an input channel |
| `OPEN` with `APPEND` or random | — | `LEN=` is `Syntax error` (2); `FOR APPEND` is `Bad file name` (56) | 56 `Bad file name` |

A channel not open is 59 for all of these; past `MAXFILES`, 52; below 0 or
above 255, 5. A `GRP:` channel: `INPUT #` and `LINE INPUT #` 52,
`INPUT$` 55, `EOF`, `LOC` and `LOF` 5.

### The channel block, through `VARPTR(#n)`

`VARPTR(#n)` is the address of channel n's file control block: a 9-byte
header, then the 256-byte record buffer, 265 bytes in all.

| offset | holds | values written by `OPEN` |
|---|---|---|
| +0 | the mode | 1 input, 2 output or append, 4 random |
| +4 | the device | 0 a disk file named without a drive, 1 `A:`, &H44 to &HFB a cartridge, &HFC `GRP:`, &HFD `CRT:`, &HFE `LPT:`, &HFF `CAS:` |
| +6 | the position | in a disk file, modulo 256: the bytes written, or the byte read last, one more after an `EOF` call; 0 for a random file ([measured](../../probes/basic/answers/file_position.out)) |
| +9 | the record buffer | 256 bytes |

For a disk file, +1 and +2 hold the address of its file control block in the disk ROM's work area. The 2 bytes of
the 267 outside the block are a table of pointers to the blocks.

## Example

```
10 ON ERROR GOTO 110
20 OPEN "D.TXT" FOR OUTPUT AS #1
30 PRINT #1,"ONE":CLOSE
40 OPEN "D.TXT" FOR APPEND AS #1
50 PRINT #1,"TWO":CLOSE
60 OPEN "D.TXT" FOR INPUT AS #1
70 IF EOF(1) THEN 90
80 LINE INPUT #1,A$:PRINT A$:GOTO 70
90 PRINT LOF(1);PEEK(VARPTR(#1)):CLOSE
100 PRINT #1,"X"
105 OPEN "HI.TXT" FOR INPUT AS #2:END
110 PRINT "Error";ERR:RESUME NEXT
RUN
ONE
TWO
 11  1
Error 59
Error 52
```

`TWO` is appended over the Ctrl-Z that closed `ONE`: 11 bytes, two lines.
The header's mode byte reads 1 (input). Line 100 writes to a closed channel;
line 105 asks for channel 2 while `MAXFILES` is 1.

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_files-and-devices.out)).

## Differences from the reference

- **Record number 4294967295**: `PUT #1,4294967295#` is accepted on the CF-3300; here it is `Disk full`.

## In zerobas

The statements are in [basic/filestmt.asm](../../basic/filestmt.asm). They share one routine for a file's name ([basic/filename.asm](../../basic/filename.asm)) and one that opens a file of any kind
([basic/fileopen.inc](../../basic/fileopen.inc)). For a disk file they call hooks, and the disk ROM does the work ([its pages](../../disk/docs/overview/file-channels.md)).

`LOAD`, `MERGE` and `RUN` of a text file open it as file 0, and the prompt then takes its lines from there as if they were typed. `SAVE ,A` lists into file 0.

The tests are `make badfnum-acceptance fcbhdr-acceptance fcb0-acceptance dout-acceptance lof-acceptance loc-acceptance diskbasic-acceptance opengrp-acceptance devcart-acceptance clearclose-acceptance`.

## Related pages

[`OPEN`](../keywords/OPEN.md) · [`CLOSE`](../keywords/CLOSE.md) · [`GET`](../keywords/GET.md) · [`PUT`](../keywords/PUT.md) · [`FIELD`](../keywords/FIELD.md) · [`LSET`](../keywords/LSET.md) · [`EOF`](../keywords/EOF.md) · [`LOC`](../keywords/LOC.md) · [`LOF`](../keywords/LOF.md) · [`VARPTR`](../keywords/VARPTR.md) · [`INPUT`](../keywords/INPUT.md) · [`PRINT`](../keywords/PRINT.md) · [`CLEAR`](../keywords/CLEAR.md)
— and the concept pages [cassette.md](cassette.md), [disk.md](disk.md),
[memory-map.md](memory-map.md) and [errors.md](errors.md).
- More keywords: [`RSET`](../keywords/RSET.md).
