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
- **A truncated tokenised file is not an error.** Its bytes lie over the start of the old program, so what is behind the
  last one is what was in memory before.
- **A text whose first line has no number** leaves no program: the old one is gone when `Direct statement in file` comes.
- **Open files are closed**, once the file is found. With `,R` they stay open, so the next program can go on with
  them.
- **No wildcards**: a `*` or `?` in the name is `Bad file name` (56).
- **A listing from a text editor** loads when each line ends in CR or CR LF. TABs between the words are fine, and
  so are blank lines, lines out of order, small letters and a last line with no end. What does not work: LF alone does not end a line, so a Unix file becomes one long line; a byte order mark in front of
  the first number is `Direct statement in file`.
- **A line in a file has at most 255 characters**, one more than a typed line. The 256th begins the next line, so a
  longer line usually ends in `Direct statement in file`. A line number past 65529 is cut before the digit that
  would pass it: `65530 PRINT` is line 6553 with `0 PRINT` in it. A line with a number in it
  that is too big (`1E99`, `&H10000`) stops the load with `Overflow`; the lines before it stay, and no `ON ERROR` sees it ([measured](../../evidence/typededit_probe.out)).
- **On cassette**, the tape is searched by name; a bare `LOAD "CAS:"` takes the
  next program. Only ASCII programs count: a tokenised program or a binary
  file of the same name is stepped over without a message. A `LOAD` that is typed prints
  `Skip :` for each ASCII program with another name and `Found:` for the one taken.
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
| the file is open on a channel | 54 `File already open` |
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
  A tokenised program must end at least 171 bytes below the string space, on both ([measured](../../probes/basic/answers/loadroom.bas)).
- **`CONT` after a program has loaded a tokenised one** (`10 LOAD"P"`, then `CONT`) is `Can't CONTINUE`. The originals go on in the new
  program at the address where the old one stopped, which gives `Syntax error`.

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

The tests are `make kwsweep loadtail-acceptance loaddi-acceptance unit-test diskascii-acceptance dskmsg-acceptance castail-acceptance cas-ascii-acceptance castype-acceptance casbin-acceptance casbrk-acceptance nodiskverbs-acceptance casrbrk-acceptance casdirect-acceptance statesweep-acceptance`.

## Not measured

- The rules for a file on a tape: [the cassette](../concepts/cassette.md) says what is known.
- A program that does not fit in memory, and a line of more than 255 characters, are not among these cases.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the National CF-3300, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/load_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/load_rules.py --write` -->

**8 rules; 8 hold on the reference. Of the 236 recorded outputs (what the screen shows after each command, what the printer got, and the files on the disk that are new or changed): 236 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. What it does

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-LOAD-PROGRAM** LOAD puts the program of the file in the place of the one in memory, clears the variables and ends. Nothing behind it runs. A program file that was cut off lies over the start of the old program: what is behind its last byte is what was there. | 13 | ✓ | ✓ |
| **R-LOAD-TEXT** A file that does not start with &HFF is read as text, and each line goes in as a typed one does. A CR ends a line, an LF is left out, and an empty line does nothing. The first &H1A ends the file. A line number that would pass 65529 stops before that digit. | 15 | ✓ | ✓ |
| **R-LOAD-DIRECT** A line without a number ends it with error 57 (Direct statement in file). The lines before it stay. ON ERROR does not get this error. | 4 | ✓ | ✓ |
| **R-LOAD-RUN** With ,R the program runs when it is in. | 9 | ✓ | ✓ |
| **R-LOAD-CHANNELS** All open files are closed, but with ,R they stay open. After an error in the statement they stay open too. A file that is open itself is error 54 (File already open). | 8 | ✓ | ✓ |

#### 2. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-LOAD-NAME** The name follows the rules of OPEN. An empty one and one with * or ? are error 56 (Bad file name), a drive that is not there is error 62 (Bad drive name), a number is error 13 (Type mismatch). CRT:, LPT: and GRP: are error 56 too. A file that is not there is error 53 (File not found), and the program and the variables stay. | 13 | ✓ | ✓ |
| **R-LOAD-FORM** Nothing behind the word is error 24 (Missing operand). Other wrong forms are error 2 (Syntax error), also a comma with nothing behind it. The only letter behind the comma is R. | 14 | ✓ | ✓ |
| **R-LOAD-ORDER** First the name is checked, then the rest of the statement, and last whether the file is there. | 5 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kprg.py`](../../probes/basic/spec/kprg.py) types the lines of each case at the first prompt of a National CF-3300 and of zerobas, with a disk that holds our own small files; `⏎` stands for the Return key. The files are listed in `FILES` in the program.
What is kept: what the screen shows after each command up to the next `Ok`, what the printer got, and the files that are new or changed on the disk.
[Its results](../../evidence/KPG_run1.out) are compared with what the model in [`kprg_model.py`](../../probes/basic/spec/kprg_model.py) says must come out.
The cases, `[KPG LOAD 0]` and on:

- 0: `['10 PRINT "A"', '20 END', 'LOAD"P"', 'LIST']`, 1: `['10 PRINT "A"', '20 END', 'LOAD"A:P"', 'LIST']`, 2: `['10 PRINT "A"', '20 END', 'LOAD"p"', 'LIST']`, 3: `['10 PRINT "A"', '20 END', 'LOAD"P":PRINT 1', 'LIST']`, 4: `['10 PRINT "A"', '20 END', 'A=5:LOAD"P"', 'PRINT A']`, 5: `['10 PRINT "A"', '20 END', 'A$="P":LOADA$', 'LIST']`, 6: `['10 PRINT "A"', '20 END', 'LOAD"P"', 'RUN']`, 7: `['10 PRINT "A"', '20 END', 'LOAD"S"', 'RUN']`, 8: `['10 PRINT "A"', '20 END', 'LOAD"V"', 'LIST']`, 9: `['10 PRINT "A"', '20 END', 'LOAD"S"', 'LIST']`, 10: `['10 PRINT "A"', '20 END', 'NEW', 'LOAD"S"', 'LIST']`, 11: `['10 PRINT 1:LOAD"P":PRINT 2', 'RUN', 'LIST']`, 12: `['10 LOAD"L"', '20 PRINT 2', 'RUN', 'CONT']`
- 13: `['10 PRINT "A"', '20 END', 'LOAD"L"', 'LIST']`, 14: `['10 PRINT "A"', '20 END', 'LOAD"N"', 'LIST']`, 15: `['10 PRINT "A"', '20 END', 'LOAD"C"', 'LIST']`, 16: `['10 PRINT "A"', '20 END', 'LOAD"U"', 'LIST']`, 17: `['10 PRINT "A"', '20 END', 'LOAD"O"', 'LIST']`, 18: `['10 PRINT "A"', '20 END', 'LOAD"D"', 'LIST']`, 19: `['10 PRINT "A"', '20 END', 'LOAD"T"', 'LIST']`, 20: `['10 PRINT "A"', '20 END', 'LOAD"E"', 'LIST']`, 21: `['10 PRINT "A"', '20 END', 'LOAD"Z"', 'LIST']`, 22: `['10 PRINT "A"', '20 END', 'LOAD"Y"', 'LIST']`, 23: `['10 PRINT "A"', '20 END', 'LOAD"B"', 'LIST']`, 24: `['10 PRINT "A"', '20 END', 'LOAD"K"', 'LIST']`, 25: `['10 PRINT "A"', '20 END', 'LOAD"J"', 'LIST']`, 26: `['10 PRINT "A"', '20 END', 'LOAD"G"', 'LIST']`, 27: `['10 PRINT "A"', '20 END', 'LOAD"M"', 'LIST']`
- 28: `['10 PRINT "A"', '20 END', 'LOAD"X"', 'LIST']`, 29: `['10 PRINT "A"', '20 END', 'LOAD"H"', 'LIST']`, 30: `['10 PRINT "A"', '20 END', 'LOAD"F"', 'LIST']`, 31: `['10 ONERRORGOTO20', '20 LOAD"X"', 'RUN', 'LIST']`
- 32: `['10 PRINT "A"', '20 END', 'LOAD"P",R']`, 33: `['10 PRINT "A"', '20 END', 'LOAD"P",r', 'LIST']`, 34: `['10 PRINT "A"', '20 END', 'LOAD"L",R']`, 35: `['10 PRINT "A"', '20 END', 'A=5:LOAD"P",R', 'PRINT A']`, 36: `['10 PRINT "A"', '20 END', 'LOAD"P" , R ']`, 37: `['10 PRINT "A"', '20 END', 'LOAD"P",R:PRINT 1']`, 38: `['10 PRINT "A"', '20 END', 'LOAD"Z",R']`, 39: `['10 PRINT "A"', '20 END', 'LOAD"X",R']`, 40: `['10 PRINT 1:LOAD"P",R', '20 PRINT 2', 'RUN']`
- 41: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one":LOAD"P"', 'PRINT#1,"two":CLOSE']`, 42: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one":LOAD"P",R', 'PRINT#1,"two":CLOSE']`, 43: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one":LOAD"R",R', 'PRINT#1,"two":CLOSE']`, 44: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one":LOAD"L",R', 'PRINT#1,"two":CLOSE']`, 45: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one":LOAD"NO"', 'PRINT#1,"two":CLOSE']`, 46: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one":LOAD"P",B', 'PRINT#1,"two":CLOSE']`, 47: `['10 PRINT "A"', '20 END', 'OPEN"P"FORINPUTAS#1:LOAD"P"', 'LIST']`, 48: `['10 PRINT "A"', '20 END', 'OPEN"P"FORINPUTAS#1:LOAD"P",R']`
- 49: `['10 PRINT "A"', '20 END', 'LOAD""', 'LIST']`, 50: `['10 PRINT "A"', '20 END', 'LOAD"P*"', 'LIST']`, 51: `['10 PRINT "A"', '20 END', 'LOAD"Q:P"', 'LIST']`, 52: `['10 PRINT "A"', '20 END', 'LOAD"XY:P"', 'LIST']`, 53: `['10 PRINT "A"', '20 END', 'LOAD5', 'LIST']`, 54: `['10 PRINT "A"', '20 END', 'LOADA', 'LIST']`, 55: `['10 PRINT "A"', '20 END', 'LOAD1/0', 'LIST']`, 56: `['10 PRINT "A"', '20 END', 'LOAD"GRP:"', 'LIST']`, 57: `['10 PRINT "A"', '20 END', 'LOAD"NO"', 'LIST']`, 58: `['10 PRINT "A"', '20 END', 'A=5:LOAD"NO"', 'PRINT A']`, 59: `['10 PRINT "A"', '20 END', 'LOAD"CRT:"', 'LIST']`, 60: `['10 PRINT "A"', '20 END', 'LOAD"LPT:"', 'LIST']`, 61: `['10 PRINT "A"', '20 END', 'LOAD("P")', 'LIST']`
- 62: `['10 PRINT "A"', '20 END', 'LOAD', 'LIST']`, 63: `['10 PRINT "A"', '20 END', 'LOAD"P",', 'LIST']`, 64: `['10 PRINT "A"', '20 END', 'LOAD"P",S', 'LIST']`, 65: `['10 PRINT "A"', '20 END', 'LOAD"P",A', 'LIST']`, 66: `['10 PRINT "A"', '20 END', 'LOAD"P",R,1', 'LIST']`, 67: `['10 PRINT "A"', '20 END', 'LOAD"P",R+1', 'LIST']`, 68: `['10 PRINT "A"', '20 END', 'LOAD"P"R', 'LIST']`, 69: `['10 PRINT "A"', '20 END', 'LOAD"P";R', 'LIST']`, 70: `['10 PRINT "A"', '20 END', 'LOAD"P" 5', 'LIST']`, 71: `['10 PRINT "A"', '20 END', 'LOAD"P"X', 'LIST']`, 72: `['10 PRINT "A"', '20 END', 'LOAD"P",RX', 'LIST']`, 73: `['10 PRINT "A"', '20 END', 'LOAD"P",(R)', 'LIST']`, 74: `['10 PRINT "A"', '20 END', 'LOAD#1,"P"', 'LIST']`, 75: `['10 PRINT "A"', '20 END', 'LOADP', 'LIST']`
- 76: `['10 PRINT "A"', '20 END', 'LOAD"",B', 'LIST']`, 77: `['10 PRINT "A"', '20 END', 'LOAD"Q:P",B', 'LIST']`, 78: `['10 PRINT "A"', '20 END', 'LOAD"NO",B', 'LIST']`, 79: `['10 PRINT "A"', '20 END', 'LOAD"NO"X', 'LIST']`, 80: `['10 PRINT "A"', '20 END', 'LOAD"NO",R,1', 'LIST']`
