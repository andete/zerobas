<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes run='LOAD "PROG3.BAS"' answers='LIST|LOAD "PROG3.BAS",R|LOAD "NONE.BAS"' -->

# `LOAD` — replace the program with one from a file

> **Status (2026-11-07):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known user-visible
> divergence; one open internal item, and one edge not yet measured on the
> reference (below).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`LOAD "file"` reads a BASIC program from disk or cassette and makes it the
program in memory; the old one is gone. With `,R` it then runs it. On disk
the reference is the National CF-3300, and `LOAD` reads both a tokenised file
(written by [`SAVE`](SAVE.md)) and an ASCII one (written by `SAVE ...,A`). On
cassette the reference is the Philips VG-8020, and `LOAD "CAS:..."` reads an
ASCII program; a tokenised tape program is [`CLOAD`](CLOAD.md)'s.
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
- **A truncated tokenised file is not an error.** The CF-3300 loads what is
  there and stops, silently, at every point the file can be cut.
- **A listing from a text editor** loads when each line ends in CR or CR LF. TABs between the words are fine, and
  so are blank lines, lines out of order, small letters and a last line with no end. What does not work is the same
  on the CF-3300: LF alone does not end a line, so a Unix file becomes one long line; a byte order mark in front of
  the first number is `Direct statement in file`.
- **A line in a file has at most 255 characters**, one more than a typed line. The 256th begins the next line, so a
  longer line usually ends in `Direct statement in file`. A line number past 65529 is cut before the digit that
  would pass it: `65530 PRINT` is line 6553 with `0 PRINT` in it. A line with a number in it
  that is too big (`1E99`, `&H10000`) stops the load with `Overflow`.
  Evidence: [`tabs.out`](../../evidence/tabs.out).
- **On cassette**, the tape is searched by name; a bare `LOAD "CAS:"` takes the
  next program. Only ASCII programs count: a tokenised program or a binary
  file of the same name is stepped over without a message. The search prints
  `Skip :` for each ASCII program with another name and `Found:` for the one
  taken.
  A program that is not on the tape is not an error — the machine keeps
  searching; Ctrl-STOP during the search is `Device I/O error` (19).
- **On a diskless machine** a name with no device reads the cassette, and a
  drive name (`"A:X"`) is `Bad file name` (56).

### Errors

| situation | error |
|---|---|
| the file does not exist on the disk | 53 `File not found` |
| a number instead of a name (`LOAD 5`) | 13 `Type mismatch` |
| no name at all (`LOAD`) | 24 `Missing operand` |
| an option other than `,R` (`LOAD "X.BAS",Q`, `,S`) | 2 `Syntax error` |
| a tape search broken with Ctrl-STOP | 19 `Device I/O error` |
| a drive name on a diskless machine | 56 `Bad file name` |

The enumerated set is {13, 24, 53} for the plain form and {2, 53} for `,R`,
the same on both machines.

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

Run on the CF-3300 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_load.out`](../../evidence/kwdoc_load.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

On disk, one user-visible difference is known:

- **`LOAD` from disk leaves open files open** (D-LOADCLOSE, measured
  2026-12-01). On the CF-3300 a successful `LOAD`, tokenised or ASCII, closes
  every open file, so a later `PRINT #1` says `File not OPEN`. zerobas keeps
  them open. A `LOAD` that fails (for example `Disk offline`) leaves them open
  on both ([readings](../../evidence/AE_closeall.out)).

Two items concern `LOAD`:

- **One open internal item is filed against `LOAD`**: moving the disk channels
  of `OPEN` into the disk ROM, as `LOAD` itself already was (2026-09-20). Joost
  ruled on 2026-10-09: *"defer to later"*. It was tagged TIER 2 (reasonable
  time); `LOAD` was measured inside that bar on 2026-10-10, so it is TIER 5 now
  ([readings](../../evidence/loadclock_after.out)).
- **A tokenised program on tape.** On 2026-09-27 Joost ruled to *"keep the
  feature"* that let `LOAD "CAS:"` read a tokenised tape program, where the
  VG-8020 skips it and searches on. Since D-CASTYPE (2026-10-08) zerobas's
  tape search filters by file type as the VG-8020 does, so `LOAD "CAS:"` now
  steps over a tokenised program too; a tape holding only a tokenised program
  has not been re-measured since. Joost then ruled on 2026-10-09: *"if we're
  more compliant with reference now that is fine"* — the reference's
  behaviour stands, and the earlier ruling is superseded.

- **A program too big for memory is refused before it is read** (since
  2026-11-07, D-LOADDIRECT). zerobas compares the file's size with the free
  program space first and, when it does not fit, says `Out of memory` and
  leaves an empty program without reading the file. Before, it read the
  program until memory ran out and then said the same thing, so what the user
  sees is unchanged; the size at which the message starts moved by a couple
  of bytes. What the CF-3300 does with a file that does not fit has **not been
  measured** yet.

**RAM usage** is not yet proven.

## What we found, and how

- **A disk `LOAD` went through a sector buffer, and lost its place on the
  disk** (fixed 2026-11-07, D-LOADDIRECT). Logging the floppy controller's
  commands showed how the CF-3300 reads a program: the first sector (which
  carries the file's type byte) goes to a buffer, then **every full sector goes
  straight to its final place in the program area**, one read command each, and
  only the last part-sector passes through the buffer again
  ([`fdccmd_cf1107.out`](../../evidence/fdccmd_cf1107.out)). zerobas read
  every sector into a buffer and sorted out the lines from there, and that
  work made it miss the next sector as the disk turned, so the drive had to
  come round again. It now reads the way the CF-3300 does
  ([after](../../evidence/fdccmd_direct.out)), then checks the lines in place
  by the same rules as before.

- **A wildcard in a file name loaded the first match, or saved a file named
  with `?`** (fixed 2026-11-07, D-WILDSAVE, found by typed session S14_diskbin).
  On the CF-3300, `SAVE`, `SAVE ,A`, `BSAVE`, `LOAD`, `RUN`, `MERGE` and `BLOAD`
  with a `*` or `?` in the name are `Bad file name`, even when a file matches;
  zerobas wrote a file literally named `P???????.BAS`, or loaded the first match.
  `KILL`, `NAME`, `FILES` and `COPY` take wildcards on both
  ([`wildsave_snap_cf.out`](../../evidence/wildsave_snap_cf.out),
  [`wildload_snap_cf.out`](../../evidence/wildload_snap_cf.out),
  [after](../../evidence/wildsave_after.out)).

- **A program saved from another start address loaded as garbage** (fixed
  2026-10-22, D-LOADBASE). A saved program records where each line sat on
  the machine that saved it. zerobas worked out the first line's length by
  assuming that machine's program started at `&H8001`, as its own does; one
  saved with the start moved to `&HC001` (a 16 KB machine's, or after
  `POKE &HF676`) listed as junk. The CF-3300 loads it, also when that line
  holds numbers like `256` whose stored form contains a zero byte
  ([`txttab_saveload.out`](../../evidence/txttab_saveload.out),
  [`txttab_saveload2.out`](../../evidence/txttab_saveload2.out)). zerobas
  now reads the first line to its end instead, on disk and on tape
  ([`loadbase_zb.out`](../../evidence/loadbase_zb.out)).
- **A dot in a tape name** (fixed 2026-10-17, D-CASDOT): `LOAD "CAS:AB.C"`
  looks for `AB`, as on the VG-8020
  ([`casname_run7.out`](../../evidence/casname_run7.out)).
- **A line with no line number in an ASCII program printed `load error`, and a
  program went on running** (fixed 2026-10-11, D-CASDIRECT). Both references
  print `Direct statement in file` (57) with no line number, from tape and
  from disk, and no `ON ERROR` handler sees it: the program is already gone.
  A BSAVE binary loaded as a program gets the same message on the CF-3300
  ([`casdirect_after.out`](../../evidence/casdirect_after.out)).
- **Ctrl-STOP could not break a tape read once the file was found** (fixed
  2026-10-11, D-CASRBRK). The VG-8020 stops the read and says `Device I/O
  error` (19); zerobas read on to the end, because its cassette routines
  never looked at the keyboard after the search
  ([`casrbrk_diag.out`](../../evidence/casrbrk_diag.out)).
  A `LOAD "CAS:"` broken that way also kept the lines read so far,
  silently. The program is gone from `Found:` on, as on the VG-8020, so the
  error has no handler left and no line number.
- **The clock stood still while a program loaded** (fixed 2026-10-10,
  D-LOADDI). Timed from outside the machine, a 14 KB `LOAD "x",R` advanced
  `TIME` by 3 ticks here and by 83 on the CF-3300. The keyboard was not read
  during the load either, so keys typed meanwhile were lost. The disk ROM's
  `LOAD` code ran with interrupts off from start to end; the CF-3300 turns them
  off only while it moves each sector. Now `TIME` runs for about 43 % of a
  load here and 50 % there
  ([before](../../evidence/loadclock_run.out),
  [after](../../evidence/loadclock_after.out)).
- **The tape search did not filter by file type** (fixed 2026-10-08,
  D-CASTYPE, and D-CASBIN for binary files): on a tape holding a tokenised
  `X` and then an ASCII `X`, the VG-8020 loads the ASCII one and zerobas
  loaded the first ([`castype_after.out`](../../evidence/castype_after.out)).
- **Ctrl-STOP during a tape search printed `load error` and ran on to the
  next line** (fixed 2026-10-08, D-CASBRK); the VG-8020 raises 19.
- **A wrong option printed `load error`** (fixed 2026-10-07, D-LOADTAIL): the
  references raise a trappable `Syntax error` for `LOAD "X.BAS",Q`, and — found
  while building the test — for `,S` too
  ([`loadtail_after.out`](../../evidence/loadtail_after.out)).
- **`LOAD` in a running program did not stop it** (fixed 2026-09-12,
  D-MERGERET). It went on executing at a stale position in the new program and
  printed `Syntax error in 49924`; the CF-3300 returns to a clean `Ok`.
- **A missing file printed `load error` and the program ran on** (fixed
  2026-08-20, D-LOADERR-FIX); both references raise `File not found` and stop.
  The name became a string expression the next day (D-FNEXPR2).
- **A tape `LOAD "CAS:x",R` printed `Illegal function call in 3346` after the
  loaded program's own output** (fixed 2026-08-07, D-CASTAIL):
  [castail-msx1-characterization.md](../castail-msx1-characterization.md).

## Where it lives

- `ls_load` and `ls_pcr_load` (the `,R` tail) in
  [sub/loadsave.asm](../../sub/loadsave.asm), in the sub-ROM's page 1
  since 2026-11-03 (the second sub-ROM's page 0 from 2026-10-21; main's `ex_load` hands it over): the name, the device, the
  tail, and what happens after the load (back to the prompt, or `RUN`).
- Main ROM, called back from there: `disk_prog_load` in
  [basic/cload.asm](../../basic/cload.asm) hands a disk load to the disk ROM;
  an ASCII file goes through `ascii_load`, which tokenises each line as if it
  were typed; an ASCII tape goes through `cas_ascii_load`, whose tape reading
  runs entirely in main. A tokenised tape is read by `do_tape_prog` in
  [sub/tapeprog.asm](../../sub/tapeprog.asm), in the sub-ROM's page 1 since
  2026-11-03 (the second sub-ROM's from 2026-10-24), calling main's `TAPIN` for each byte.
- Disk ROM: `hk_dpload` in [disk/kernel.asm](../../disk/kernel.asm) mounts the
  disk and finds the file; `hdl_direct` in
  [disk/runtime.asm](../../disk/runtime.asm) reads it into place — the same split as on
  the CF-3300, whose whole sector loop runs on the disk ROM's side. BASIC then checks its
  lines there: `lw_tenant` in [sub/loadwalk.asm](../../sub/loadwalk.asm), called from main's
  `dpl_walk` (in the disk ROM until 2026-12-04).
- The tape search: [basic/casmatch-body.inc](../../basic/casmatch-body.inc).

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [Program text](../concepts/program-text.md) — how a typed line becomes a program line

## Tests that cover it

- `make kwsweep` — plain `LOAD` (read back with `LLIST`), `LOAD ...,R`, and
  the error rows.
- `make loadtail-acceptance` — the option errors, on disk and on cassette.
- `make loaddi-acceptance` — the clock keeps running during a disk `LOAD`,
  against the CF-3300.
- `tests/test_loadbase.py` (in `make unit-test`) — programs saved from `&H8001`,
  `&H9000` and `&HC001` load the same, from disk and from tape.
- `tests/test_loadrun.py` (in `make unit-test`) — the in-place read: files cut
  short, damaged line links and a failing sector give the same program as the
  earlier sector-by-sector reader; a file that does not fit is refused unread;
  every full sector is read straight to its place.
- `make diskascii-acceptance` — `LOAD` of an ASCII file, against the CF-3300.
- `make dskmsg-acceptance` — `File not found` and the other disk messages.
- `make castail-acceptance`, `make cas-ascii-acceptance`,
  `make castype-acceptance`, `make casbin-acceptance` and
  `make casbrk-acceptance` — the tape forms.
- `make nodiskverbs-acceptance` — the diskless machine.
- `make casrbrk-acceptance` — the tape read broken with Ctrl-STOP, in the
  header leader and in the data.
- `make casdirect-acceptance` — a line with no number in the program file,
  tape and disk, typed and under `ON ERROR`.
- `make kwram` — the RAM-usage comparison.
