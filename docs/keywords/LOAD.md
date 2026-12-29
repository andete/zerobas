<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes run='LOAD "PROG3.BAS"' answers='LIST|LOAD "PROG3.BAS",R|LOAD "NONE.BAS"' -->

# `LOAD` — replace the program with one from a file

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`LOAD "file"` reads a BASIC program from disk or cassette and makes it the
program in memory; the old one is gone. With `,R` it then runs it. From disk it reads both a tokenised file (written by [`SAVE`](SAVE.md)) and a text (written by `SAVE ...,A`). From cassette, `LOAD "CAS:..."` reads a text; a tokenised tape program is [`CLOAD`](CLOAD.md)'s.
[`RUN "file"`](RUN.md) is the same load followed by a run.

## Syntax

```
LOAD <file name>[,R]
```

The file name is a string expression (`LOAD A$` works) and may carry a device:
`"A:PROG.BAS"` for a drive, `"CAS:name"` for the cassette.

## Details

- **The old program is replaced, not merged.** To add lines to the program in
  memory, use [`MERGE`](MERGE.md).
- **`LOAD` in a running program stops it**: the machine returns to `Ok`
  after the load, and nothing after the `LOAD` runs. With `,R` the newly
  loaded program runs instead.
- **The only option is `,R`.** Anything else after the name is
  `Syntax error` (2), including `,S`, which belongs to [`BLOAD`](BLOAD.md).
- **A truncated tokenised file is not an error.** What is there is loaded.
- **Open files are closed**, once the file is found. With `,R` they stay open, so the next program can go on with
  them.
- **No wildcards**: a `*` or `?` in the name is `Bad file name` (56).
- **A listing from a text editor** loads when each line ends in CR or CR LF. TABs between the words are fine, and
  so are blank lines, lines out of order, small letters and a last line with no end. What does not work: LF alone does not end a line, so a Unix file becomes one long line; a byte order mark in front of
  the first number is `Direct statement in file`.
- **A line in a file has at most 255 characters**, one more than a typed line. The 256th begins the next line, so a
  longer line usually ends in `Direct statement in file`. A line number past 65529 is cut before the digit that
  would pass it: `65530 PRINT` is line 6553 with `0 PRINT` in it. A line with a number in it
  that is too big (`1E99`, `&H10000`) stops the load with `Overflow`.
- **On cassette**, the tape is searched by name; a bare `LOAD "CAS:"` takes the
  next program. Only ASCII programs count: a tokenised program or a binary
  file of the same name is stepped over without a message. The search prints
  `Skip :` for each ASCII program with another name and `Found:` for the one
  taken.
  A program that is not on the tape is not an error — the machine keeps
  searching; Ctrl-STOP during the search is `Device I/O error` (19).
- **On a machine without a disk ROM** a name with no device reads the cassette, and a
  drive name (`"A:X"`) is `Bad file name` (56).

### Errors

| situation | error |
|---|---|
| the file does not exist on the disk | 53 `File not found` |
| a number instead of a name (`LOAD 5`) | 13 `Type mismatch` |
| no name at all (`LOAD`) | 24 `Missing operand` |
| an option other than `,R` (`LOAD "X.BAS",Q`, `,S`) | 2 `Syntax error` |
| a tape search broken with Ctrl-STOP | 19 `Device I/O error` |
| a drive name on a machine without a disk ROM | 56 `Bad file name` |

## Example

On a disk holding `PROG3.BAS`, the one-line program `10 PRINT"[3h]"`. The
program is typed, then `LOAD`, `LIST`, `LOAD ...,R` and a missing file are
typed as commands:

```
10 PRINT "OLD"
20 END
LOAD "PROG3.BAS"
LIST
10 PRINT"[3h]"
LOAD "PROG3.BAS",R
[3h]
LOAD "NONE.BAS"
File not found
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_load.out)).

## Differences from the reference

- **A program too big for memory** is `Out of memory` before it is read: zerobas compares the length of the file with the free memory first. The CF-3300
  reads until the memory is full. Either way there is no program afterwards.

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [Program text](../concepts/program-text.md) — how a typed line becomes a program line

## In zerobas

- `ex_load` in [basic/filestmt.asm](../../basic/filestmt.asm): the name, `,R`, and the open of file 0.
- `file_name` in [basic/filename.asm](../../basic/filename.asm) reads the name, for every file statement and for the disk ROM (`$6A0E`).
- A program saved as text: BASIC goes to its prompt, which takes the lines from file 0 and stores them as if they were typed. At the
  end it closes the file, and runs the program when `,R` asked for it.
- A disk file saved without `,A` is read by the disk ROM (hook H.BINL, `ms_binl` in [disk/kernel-hooks.asm](../../disk/kernel-hooks.asm)).
- The search on the tape: `cas_find` in [basic/tape.asm](../../basic/tape.asm).

The tests are `make kwsweep loadtail-acceptance loaddi-acceptance unit-test diskascii-acceptance dskmsg-acceptance castail-acceptance cas-ascii-acceptance castype-acceptance casbin-acceptance casbrk-acceptance nodiskverbs-acceptance casrbrk-acceptance casdirect-acceptance kwram`.
