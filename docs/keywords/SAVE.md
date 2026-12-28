<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes run='SAVE "MY.BAS"' answers='SAVE "MY.TXT",A|NEW|LOAD "MY.TXT"|LIST|FILES "MY.*"' -->

# `SAVE` — write the program to a file

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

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
- **On cassette every `SAVE` is a text save**, `,A` or not: the tape file has
  the ASCII type byte `&HEA`. It ends a running
  program, as a disk text save does.
- **Anything after the name except `,A` is `Syntax error`**:
  `SAVE "J.BAS" 5`, `SAVE "X.BAS",B`, `SAVE "X.BAS",A,1`. Nothing is written then. The same errors hold on cassette.
- **The file gets the date and time** of the clock chip, on a machine that has one. Without it the date is 1984-01-01, or what was typed at the start.
- **No wildcards**: a `*` or `?` in the name is `Bad file name` (56).
- **Other devices.** `SAVE "LPT:"` prints the listing on the printer and `SAVE "CRT:"` lists it on the screen. `SAVE "GRP:"` is `Illegal function call`.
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
- Without `,A` a disk file is saved as it is in memory: `sav_tokens` ([basic/pubent-ptrget.inc](../../basic/pubent-ptrget.inc)), then the disk ROM through H.BINS (`ms_bins` in [disk/kernel.asm](../../disk/kernel.asm)).
- The tape's header, its blocks and its end: `cas_head` in [basic/tapehead.asm](../../basic/tapehead.asm),
  `cas_wbyte` and `cas_ascii_finish` in [basic/tapewbyte.asm](../../basic/tapewbyte.asm).

The tests are `make savedev-acceptance kwsweep savetail-acceptance diskascii-acceptance asavedev-acceptance savedate-acceptance diskfull-acceptance wprotect-acceptance asavechan-acceptance cassave-acceptance listflt-acceptance caswbrk-acceptance nodiskverbs-acceptance kwram`.
