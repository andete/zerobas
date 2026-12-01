<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes answers='LIST|MERGE "NONE.BAS"' -->

# `MERGE` — add the lines of a text file to the program

> **Status (2026-11-06):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`MERGE "file"` reads a program saved as text (`SAVE "file",A`, or written line
by line with `PRINT #`) and adds its lines to the program in memory, as if
they had been typed: a new line number is inserted, an existing one is
replaced, and every other line stays. That is the difference from
[`LOAD`](LOAD.md), which throws the old program away. On disk the reference
is the National CF-3300; on cassette (`MERGE "CAS:name"`) the Philips VG-8020.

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
- **The merged lines land exactly as typed lines would**: they go through the
  same tokeniser, and on both machines `LIST` shows the same result.
- **On cassette** the tape is searched by name, and only ASCII files count; a
  tokenised or binary file of the same name is stepped over silently. The
  search prints `Skip :` and `Found:` rows, as `LOAD "CAS:"` does. Ctrl-STOP
  during the search is `Device I/O error` (19).
- **On a diskless machine** a name with no device reads the cassette, and a
  drive name (`"A:X"`) is `Bad file name` (56).

### Errors

| situation | error |
|---|---|
| the file does not exist | 53 `File not found` |
| a number instead of a name (`MERGE 5`) | 13 `Type mismatch` |
| no name at all (`MERGE`) | 24 `Missing operand` |
| a tape search broken with Ctrl-STOP | 19 `Device I/O error` |
| a drive name on a diskless machine | 56 `Bad file name` |

The enumerated set is {13, 24, 53}, the same on both machines.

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

Run on the CF-3300 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_merge.out`](../../scratchpad/kwdoc_merge.out), from
[`kwdoc_examples.py`](../../scratchpad/kwdoc_examples.py)).

## Differences from the reference

- **`MERGE` leaves open files open** (D-LOADCLOSE, measured 2026-12-01). On
  the CF-3300 a successful `MERGE` closes every open file, as `LOAD` does, so a
  later `PRINT #1` says `File not OPEN`. zerobas keeps them open
  ([readings](../../scratchpad/AE_closeall.out)).

The one rung not yet proven is **RAM usage**.

## What we found, and how

- **A wildcard in a file name loaded the first match, or saved a file named
  with `?`** (fixed 2026-11-07, D-WILDSAVE, found by typed session S14_diskbin).
  On the CF-3300, `SAVE`, `SAVE ,A`, `BSAVE`, `LOAD`, `RUN`, `MERGE` and `BLOAD`
  with a `*` or `?` in the name are `Bad file name`, even when a file matches;
  zerobas wrote a file literally named `P???????.BAS`, or loaded the first match.
  `KILL`, `NAME`, `FILES` and `COPY` take wildcards on both
  ([`wildsave_snap_cf.out`](../../scratchpad/wildsave_snap_cf.out),
  [`wildload_snap_cf.out`](../../scratchpad/wildload_snap_cf.out),
  [after](../../scratchpad/wildsave_after.out)).

- **`MERGE` of a tokenised file gave the wrong error** (fixed 2026-11-06,
  D-MERGETOK; found by a typed session). The CF-3300 refuses it with
  `Bad file mode`; zerobas read the program's bytes as text and stopped on the
  first "line" with `Direct statement in file`. zerobas now looks at the
  file's first byte, the same marker `LOAD` uses to tell the two formats apart
  ([session](../../probes/sessions/S5_disk.ses)).

- **A dot in a tape name** (fixed 2026-10-17, D-CASDOT): `MERGE "CAS:AB.C"`
  looks for `AB`, as on the VG-8020
  ([`casname_run7.out`](../../scratchpad/casname_run7.out)).
- **A tape `MERGE` broken while it read the file's first block raised error 255**
  (fixed 2026-10-11, D-CASPRIME) -- a stale disk code, on a machine with no
  disk. The VG-8020 raises `Device I/O error` (19) with no line number, and an
  `ON ERROR` handler still sees it
  ([`casprime_after.out`](../../scratchpad/casprime_after.out)).
- **A line with no line number in the merged file raised `Syntax error`**
  (fixed 2026-10-11, D-CASDIRECT), inside a program with a garbage line
  number. Both references print `Direct statement in file` (57) with no line
  number, from tape and from disk, and no handler sees it; the lines before
  it stay merged ([`casdirect_after.out`](../../scratchpad/casdirect_after.out)).
- **Ctrl-STOP could not break a tape read once the file was found** (fixed
  2026-10-11, D-CASRBRK). The VG-8020 stops the read and says `Device I/O
  error` (19); zerobas read on to the end, because its cassette routines
  never looked at the keyboard after the search
  ([`casrbrk_diag.out`](../../scratchpad/casrbrk_diag.out)).
  The lines read before the break were merged and nothing was said.
- **On cassette, MERGE stopped at a tokenised file of the right name** (fixed
  2026-10-08, D-CASTYPE): the VG-8020 steps over it and searches on.
- **Ctrl-STOP during a tape MERGE raised error 255** (fixed 2026-10-08,
  D-CASBRK): a stale disk error code, on a machine with no disk. The VG-8020
  raises 19.
- **The file name had to be a literal** (fixed 2026-09-07, D-MERGEXPR).
  `MERGE A$` was `Syntax error`, and so were `MERGE 5` and a bare `MERGE`,
  where the CF-3300 answers 53, 13 and 24. Found by reading the code: the
  other file verbs had been converted on 2026-08-21 and `MERGE` was missed.
- **`MERGE` did not end the program** (fixed 2026-09-12, D-MERGERET). The merge
  itself was always right; the statements after it ran on, so
  `20 MERGE "N.BAS" / 30 POKE ...` poked here and not on the CF-3300. The
  same check found the identical fault in `LOAD`.
- **A missing file printed `load error` and the program ran on** (fixed
  2026-08-20, D-LOADERR-FIX); both references raise 53 and stop.

## Where it lives

- `fs_merge` in [sub2/filestmt.asm](../../sub2/filestmt.asm), in the
  sub-ROM's page 0 since 2026-11-04 (the second sub-ROM's from 2026-10-21; main's `ex_merge` hands it over): the
  name, the device, and the end of the program. A disk file is opened by the disk ROM
  (`dsk_aopen`) and its bytes are read through it one at a time
  (`dsk_ascii_drive`); each line is tokenised and stored in main, as on the
  CF-3300, where `MERGE` and an ASCII `LOAD` are one mechanism.
- `fm_cas`, in the same file, is the cassette arm; the readers it calls back
  (`cas_ascii_drive`, `dsk_ascii_drive`, `ascii_read_lines`) stay in main,
  shared with `LOAD`.

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [Program text](../concepts/program-text.md) — how a typed line becomes a program line

## Tests that cover it

- `make kwsweep` — `MERGE` of a file written with `PRINT #` ending the run,
  and the error rows.
- `make diskascii-acceptance` — `MERGE` against the CF-3300: a program built
  with `PRINT #`, merged, run.
- `make castail-acceptance` — the tape search rows for `MERGE "CAS:"`.
- `make castype-acceptance` and `make casbrk-acceptance` — the tape type
  filter and Ctrl-STOP.
- `make nodiskverbs-acceptance` — the diskless machine.
- `make casrbrk-acceptance` — the tape read broken with Ctrl-STOP, in the
  header leader and in the data.
- `make casdirect-acceptance` — a line with no number in the program file,
  tape and disk, typed and under `ON ERROR`.
- `make kwram` — the RAM-usage comparison.
