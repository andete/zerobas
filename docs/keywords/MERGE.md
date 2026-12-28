<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes answers='LIST|MERGE "NONE.BAS"' -->

# `MERGE` — add the lines of a text file to the program

> **Compared with the real machines:** no difference known.

## Summary

`MERGE "file"` reads a program saved as text (`SAVE "file",A`, or written line
by line with `PRINT #`) and adds its lines to the program in memory, as if
they had been typed: a new line number is inserted, an existing one is
replaced, and every other line stays. That is the difference from
[`LOAD`](LOAD.md), which throws the old program away. It works on disk and on cassette (`MERGE "CAS:name"`).

## Syntax

```
MERGE <file name>
```

The file name is a string expression (`MERGE A$` works) and may carry a
device (`"A:X.BAS"`, `"CAS:X"`).

## Details

- **`MERGE` ends the program.** Inside a running program the merge happens
  and the machine returns to `Ok`; the statements after `MERGE` do not run,
  on the same line or the next. Typed as a command followed by `:` and more
  statements, those do not run either.
- **The file must be text.** A tokenised program file (a plain `SAVE`) on
  disk is refused with `Bad file mode` (error 61) and nothing is merged.
- **The merged lines land exactly as typed lines would**: they go through the same tokeniser. The first one closes every open file, as a typed line does.
- **A line without a line number** stops it with `Direct statement in file` (57), which no `ON ERROR` sees; the lines before it stay.
- **On cassette** the tape is searched by name, and only ASCII files count; a
  tokenised or binary file of the same name is stepped over silently. The
  search prints `Skip :` and `Found:` rows, as `LOAD "CAS:"` does. Ctrl-STOP
  during the search is `Device I/O error` (19).
- **On a machine without a disk ROM** a name with no device reads the cassette, and a
  drive name (`"A:X"`) is `Bad file name` (56).

### Errors

| situation | error |
|---|---|
| the file does not exist | 53 `File not found` |
| a number instead of a name (`MERGE 5`) | 13 `Type mismatch` |
| no name at all (`MERGE`) | 24 `Missing operand` |
| a tape search broken with Ctrl-STOP | 19 `Device I/O error` |
| a drive name on a machine without a disk ROM | 56 `Bad file name` |

A `*` or `?` in the name is `Bad file name` (56).

## Example

The program writes a one-line text file and merges it: line 50 is replaced,
and the `PRINT "never"` after the `MERGE` does not run. `LIST` and a merge of
a missing file are then typed as commands:

```
10 OPEN "M.BAS" FOR OUTPUT AS #1
20 PRINT #1,"50 PRINT 2"
30 CLOSE #1:MERGE "M.BAS"
40 PRINT "never"
50 PRINT 1
RUN
LIST
10 OPEN "M.BAS" FOR OUTPUT AS #1
20 PRINT #1,"50 PRINT 2"
30 CLOSE #1:MERGE "M.BAS"
40 PRINT "never"
50 PRINT 2
MERGE "NONE.BAS"
File not found
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_merge.out)).

## Differences from the reference

None known.

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [Program text](../concepts/program-text.md) — how a typed line becomes a program line

## In zerobas

- `ex_merge` in [basic/filestmt.asm](../../basic/filestmt.asm): `LOAD` without the `NEW` in front of it. The prompt takes the lines from the file and stores them as if they
  were typed (`file_line`).
- The name: `file_name` in [basic/filename.asm](../../basic/filename.asm), one routine for every file statement and for the disk ROM (`$6A0E`).
- A disk file's bytes come from the disk ROM one at a time (H.INDS), a tape's from `cas_get` in
  [basic/tapefile.asm](../../basic/tapefile.asm).

The tests are `make kwsweep diskascii-acceptance castail-acceptance castype-acceptance casbrk-acceptance nodiskverbs-acceptance casrbrk-acceptance casdirect-acceptance kwram`.
