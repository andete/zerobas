<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes run='SAVE "MY.BAS"' answers='SAVE "MY.TXT",A|NEW|LOAD "MY.TXT"|LIST|FILES "MY.*"' -->

# `SAVE` — write the program to a file

> **Compared with the real machines:** no difference known.

## Summary

`SAVE "file"` writes the program in memory to a disk file in its tokenised
(compact, internal) form; `SAVE "file",A` writes it as plain text, the same
lines `LIST` shows. [`LOAD`](LOAD.md) reads either back. On cassette (`SAVE "CAS:name"`) it always writes text; the tokenised tape save is [`CSAVE`](CSAVE.md).

## Syntax

```
SAVE <file name>[,A]
```

The file name is a string expression and may carry a device (`"A:X.BAS"`,
`"CAS:X"`).

## Details

- **Tokenised by default, text with `,A`.** The tokenised file starts with the
  byte `&HFF`, then the program as it sits in memory.
- **A text save ends the program.** `SAVE "X",A` inside a program writes the
  file and returns to `Ok`; the next statement never runs. (It drives the same
  walk as `LIST`, which also ends a program.) A tokenised `SAVE` does not:
  the rest of the line, and the program, carry on.
  When a text save fails, as on a full disk, `ON ERROR` gets the error, and `RESUME NEXT` does go on with the next statement. `ERL` is then
  65535, unless the file could not even be opened.
- **On cassette every `SAVE` is a text save**, `,A` or not: the tape file has
  the ASCII type byte `&HEA`. It ends a running
  program, as a disk text save does.
- **Anything after the name except `,A` is `Syntax error`**:
  `SAVE "J.BAS" 5`, `SAVE "X.BAS",B`, `SAVE "X.BAS",A,1`. Nothing is written then. The same errors hold on cassette.
- **The file gets the date and time** of the clock chip, on a machine that has one. Without it the date is 1984-01-01, or what was typed at the start.
- **No wildcards**: a `*` or `?` in the name is `Bad file name` (56).
- **Other devices.** `SAVE "LPT:"` prints the listing on the printer and `SAVE "CRT:"` lists it on the screen. `SAVE "GRP:"` draws it on a drawing screen, and is `Illegal function call` on a text screen.
- **Disk faults are reported**: a full disk is `Disk full` (66), a disk with 112 files `Too many files` (67), a
  write-protected one `Disk write protected` (68).
- **Open files are safe.** A `SAVE` with a data file open saves, and a
  `SAVE ,A` between two `PRINT #1`s leaves channel 1's file whole.
- **On a machine without a disk ROM** a name with no device goes to the cassette, and a
  drive name (`"A:X"`) is `Bad file name` (56).

### Errors

| situation | error |
|---|---|
| no name (`SAVE`) | 24 `Missing operand` |
| a number instead of a name (`SAVE 5`) | 13 `Type mismatch` |
| a drive that does not exist (`SAVE "Q:X.BAS"`) | 62 `Bad drive name` |
| anything after the name but `,A` | 2 `Syntax error` |
| the file is open on a channel | 54 `File already open` |
| the disk is full | 66 `Disk full` |
| the disk holds 112 files already | 67 `Too many files` |
| the disk is write-protected | 68 `Disk write protected` |
| a drive name on a machine without a disk ROM | 56 `Bad file name` |

## Example

The program is typed, then saved both ways, wiped with `NEW`, and the text
copy loaded back:

```
10 PRINT "SAVED"
20 END
SAVE "MY.BAS"
SAVE "MY.TXT",A
NEW
LOAD "MY.TXT"
LIST
10 PRINT "SAVED"
20 END
FILES "MY.*"
MY      .BAS MY      .TXT
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_save.out)).

## Differences from the reference

None known.

While a long disk write runs, the CF-3300 loses some of the keys you type; zerobas nearly none.

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [MSX-DOS](../concepts/msx-dos.md) — booting DOS, the BDOS, and the way back to BASIC
- [Program text](../concepts/program-text.md) — how a typed line becomes a program line

## In zerobas

- `ex_save` in [basic/filestmt.asm](../../basic/filestmt.asm): open file 0, `LIST` into it (`list_all` ([basic/list.asm](../../basic/list.asm))), close it.
- The name: `file_name` in [basic/filename.asm](../../basic/filename.asm), one routine for every file statement and for the disk ROM (`$6A0E`).
- Without `,A` a disk file is saved as it is in memory: `sav_tokens` ([basic/pubent-ptrget.inc](../../basic/pubent-ptrget.inc)), then the disk ROM through H.BINS (`ms_bins` in [disk/kernel-dirsearch.asm](../../disk/kernel-dirsearch.asm)).
- The tape's header, its blocks and its end: `cas_head` in [basic/tapehead.asm](../../basic/tapehead.asm),
  `cas_wbyte` and `cas_ascii_finish` in [basic/tapewbyte.asm](../../basic/tapewbyte.asm).

The tests are `make savedev-acceptance kwsweep savetail-acceptance diskascii-acceptance asavedev-acceptance savedate-acceptance diskfull-acceptance wprotect-acceptance asavechan-acceptance cassave-acceptance listflt-acceptance caswbrk-acceptance nodiskverbs-acceptance statesweep-acceptance`.

## Not measured

- The rules for a file on a tape: [the cassette](../concepts/cassette.md) says what is known.
- A full or write-protected disk is not among these cases.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the National CF-3300, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/save_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/save_rules.py --write` -->

**7 rules; 7 hold on the reference. Of the 201 recorded outputs (what the screen shows after each command, what the printer got, and the files on the disk that are new or changed): 201 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. What it does

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SAVE-FILE** SAVE writes the byte &HFF and then the program as it stands in memory, with the addresses of the lines. A file of that name is replaced. The statements behind it run. | 13 | ✓ | ✓ |
| **R-SAVE-TEXT** With ,A the file is the text that LIST shows, each line with CR and LF behind it, and &H1A at the end. This ends the program or the typed line; the variables stay. | 11 | ✓ | ✓ |
| **R-SAVE-DEVICE** To CRT: and LPT: SAVE writes the text of the program, with or without ,A, and ends the program as well. GRP: is error 5 (Illegal function call) on a text screen; on a drawing screen the text is drawn. | 8 | ✓ | ✓ |
| **R-SAVE-CHANNELS** Open files and the variables stay as they are. A file that is open is error 54 (File already open). | 5 | ✓ | ✓ |

#### 2. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SAVE-NAME** The name follows the rules of OPEN. An empty one and one with * or ? are error 56 (Bad file name), a drive that is not there is error 62 (Bad drive name), a number is error 13 (Type mismatch). | 12 | ✓ | ✓ |
| **R-SAVE-FORM** Nothing behind the word is error 24 (Missing operand). Other wrong forms are error 2 (Syntax error), also a comma with nothing behind it. The only letter behind the comma is A. | 16 | ✓ | ✓ |
| **R-SAVE-ORDER** First the name is checked, then the rest of the statement. A file of that name stays as it was when there is an error. | 6 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kprg.py`](../../probes/basic/spec/kprg.py) types the lines of each case at the first prompt of a National CF-3300 and of zerobas, with a disk that holds our own small files; `⏎` stands for the Return key. The files are listed in `FILES` in the program.
What is kept: what the screen shows after each command up to the next `Ok`, what the printer got, and the files that are new or changed on the disk.
[Its results](../../evidence/KPG_run1.out) are compared with what the model in [`kprg_model.py`](../../probes/basic/spec/kprg_model.py) says must come out.
The cases, `[KPG SAVE 0]` and on:

- 0: `['10 PRINT "A"', '20 END', 'SAVE"W"']`, 1: `['10 PRINT "A"', '20 END', 'SAVE"A:W"']`, 2: `['10 PRINT "A"', '20 END', 'SAVE"W.BAS"']`, 3: `['10 PRINT "A"', '20 END', 'SAVE"W":PRINT 1']`, 4: `['10 PRINT "A"', '20 END', 'SAVE"OLD"']`, 5: `['10 PRINT "A"', '20 END', 'A$="W":SAVEA$+"X"', 'PRINT A$']`, 6: `['10 PRINT "A"', '20 END', 'SAVE"W"', 'NEW', 'LOAD"W"', 'LIST']`, 7: `['10 PRINT "A"', '20 END', 'SAVE"W"', '15 BEEP', 'SAVE"W"']`, 8: `['10 PRINT "A"', '20 END', 'SAVE"w"', 'LIST']`, 9: `['SAVE"W"']`, 10: `['10 SAVE"W":PRINT "B"', '20 PRINT 2', 'RUN']`, 11: `['10 PRINT 1', '20 REM x y', '30 PRINT "a";2', '65529 END', 'SAVE"W"']`, 12: `['5 PRINT &HFF', 'SAVE"W"', 'LIST']`
- 13: `['10 PRINT "A"', '20 END', 'SAVE"W",A']`, 14: `['10 PRINT "A"', '20 END', 'SAVE"W",a']`, 15: `['10 PRINT "A"', '20 END', 'SAVE"W",A:PRINT 1']`, 16: `['10 PRINT "A"', '20 END', 'SAVE"OLD",A']`, 17: `['10 PRINT "A"', '20 END', 'SAVE"W" , A ']`, 18: `['10 PRINT "A"', '20 END', 'SAVE"W",A', 'NEW', 'LOAD"W"', 'LIST']`, 19: `['10 PRINT "A"', '20 END', 'A=5:SAVE"W",A', 'PRINT A']`, 20: `['SAVE"W",A']`, 21: `['10 PRINT 1:SAVE"W",A:PRINT 2', '20 PRINT 3', 'RUN']`, 22: `['10 print"a":rem Xy', '20 PRINT 1.50;1E3', 'SAVE"W",A']`, 23: `['10 PRINT 1:SAVE"W",A', 'RUN', 'CONT']`
- 24: `['10 PRINT "A"', '20 END', 'SAVE"CRT:"']`, 25: `['10 PRINT "A"', '20 END', 'SAVE"CRT:",A']`, 26: `['10 PRINT "A"', '20 END', 'SAVE"CRT:":PRINT 1']`, 27: `['10 PRINT "A"', '20 END', 'SAVE"LPT:"']`, 28: `['10 PRINT "A"', '20 END', 'SAVE"LPT:",A']`, 29: `['10 PRINT "A"', '20 END', 'SAVE"GRP:"']`, 30: `['10 PRINT "A"', '20 END', 'SAVE"crt:x"']`, 31: `['10 PRINT "A"', '20 END', 'SAVE"CRT:",B']`
- 32: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one":SAVE"X":PRINT#1,"two":CLOSE']`, 33: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one"', 'SAVE"X",A', 'PRINT#1,"two":CLOSE']`, 34: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one":SAVE"W"', 'PRINT#1,"two":CLOSE']`, 35: `['10 PRINT "A"', '20 END', 'OPEN"L"FORINPUTAS#1:SAVE"L"', 'PRINT LOF(1)']`, 36: `['10 PRINT "A"', '20 END', 'A=5:SAVE"W":PRINT A', 'PRINT A']`
- 37: `['10 PRINT "A"', '20 END', 'SAVE""', 'LIST']`, 38: `['10 PRINT "A"', '20 END', 'SAVE"P*"', 'LIST']`, 39: `['10 PRINT "A"', '20 END', 'SAVE"Q:P"', 'LIST']`, 40: `['10 PRINT "A"', '20 END', 'SAVE"XY:P"', 'LIST']`, 41: `['10 PRINT "A"', '20 END', 'SAVE5', 'LIST']`, 42: `['10 PRINT "A"', '20 END', 'SAVEA', 'LIST']`, 43: `['10 PRINT "A"', '20 END', 'SAVE1/0', 'LIST']`, 44: `['10 PRINT "A"', '20 END', 'SAVE"GRP:"', 'LIST']`, 45: `['10 PRINT "A"', '20 END', 'SAVE"W.B.C"']`, 46: `['10 PRINT "A"', '20 END', 'SAVE"NAMETOOLONG"']`, 47: `['10 PRINT "A"', '20 END', 'SAVE("W")']`, 48: `['10 PRINT "A"', '20 END', 'SAVE"W"+"X"']`
- 49: `['10 PRINT "A"', '20 END', 'SAVE']`, 50: `['10 PRINT "A"', '20 END', 'SAVE"W",']`, 51: `['10 PRINT "A"', '20 END', 'SAVE"W",B']`, 52: `['10 PRINT "A"', '20 END', 'SAVE"W",A,1']`, 53: `['10 PRINT "A"', '20 END', 'SAVE"W",A+1']`, 54: `['10 PRINT "A"', '20 END', 'SAVE"W" 5']`, 55: `['10 PRINT "A"', '20 END', 'SAVE"W";A']`, 56: `['10 PRINT "A"', '20 END', 'SAVE"W"X']`, 57: `['10 PRINT "A"', '20 END', 'SAVE"W"A']`, 58: `['10 PRINT "A"', '20 END', 'SAVE"W",AB']`, 59: `['10 PRINT "A"', '20 END', 'SAVE"W",(A)']`, 60: `['10 PRINT "A"', '20 END', 'SAVE#1,"W"']`, 61: `['10 PRINT "A"', '20 END', 'SAVE"W",A5']`, 62: `['10 PRINT "A"', '20 END', 'SAVE"W",,A']`, 63: `['10 PRINT "A"', '20 END', 'SAVE"W",A;']`, 64: `['10 PRINT "A"', '20 END', 'SAVEW']`
- 65: `['10 PRINT "A"', '20 END', 'SAVE"",B']`, 66: `['10 PRINT "A"', '20 END', 'SAVE"Q:W",B']`, 67: `['10 PRINT "A"', '20 END', 'SAVE"OLD",B']`, 68: `['10 PRINT "A"', '20 END', 'SAVE"OLD"X']`, 69: `['10 PRINT "A"', '20 END', 'SAVE"OLD",A,1']`, 70: `['10 PRINT "A"', '20 END', 'OPEN"W"FOROUTPUTAS1:?#1,"one":SAVE"W",B']`
