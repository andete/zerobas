<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes run='SAVE "MY.BAS"' answers='SAVE "MY.TXT",A|NEW|LOAD "MY.TXT"|LIST|FILES "MY.*"' -->

# `SAVE` — write the program to a file

> **Status (2026-10-11):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error not yet proven. No known
> divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`SAVE "file"` writes the program in memory to a disk file in its tokenised
(compact, internal) form; `SAVE "file",A` writes it as plain text, the same
lines `LIST` shows. [`LOAD`](LOAD.md) reads either back. On disk the reference
is the National CF-3300; on cassette (`SAVE "CAS:name"`) it is the Philips
VG-8020, and there a `SAVE` always writes text — the tokenised tape save is
[`CSAVE`](CSAVE.md).

## Syntax

```
SAVE <file name>[,A]
```

The file name is a string expression and may carry a device (`"A:X.BAS"`,
`"CAS:X"`).

## Details

- **Tokenised by default, text with `,A`.** The tokenised file starts with the
  byte `&HFF`, then the program as it sits in memory. Saved from the same
  program, the file has the same length on both machines (68 bytes for the
  sweep's one-line program, read back with `LOF`).
- **A text save ends the program.** `SAVE "X",A` inside a program writes the
  file and returns to `Ok`; the next statement never runs. (It drives the same
  walk as `LIST`, which also ends a program.) A tokenised `SAVE` does not:
  the rest of the line, and the program, carry on.
- **On cassette every `SAVE` is a text save**, `,A` or not: the tape file has
  the ASCII type byte `&HEA`, on both reference machines. It ends a running
  program, as a disk text save does.
- **Anything after the name except `,A` is `Syntax error`**:
  `SAVE "J.BAS" 5`, `SAVE "X.BAS",B`, `SAVE "X.BAS",A,1`. For the first, the
  CF-3300 raises it before writing anything and creates no file. The same
  errors hold on cassette.
- **The directory entry is dated as on the CF-3300**: 1984-01-01, time 0, for
  `SAVE` and `SAVE ,A` alike (Joost, 2026-10-01: *"Stamp as 3300"*).
- **Disk faults are reported**: a full disk is `Disk full` (66), a
  write-protected one `Disk write protected` (68).
- **Open files are safe.** A `SAVE` with a data file open saves, and a
  `SAVE ,A` between two `PRINT #1`s leaves channel 1's file whole.
- **On a diskless machine** a name with no device goes to the cassette, and a
  drive name (`"A:X"`) is `Bad file name` (56).

### Errors

| situation | error |
|---|---|
| no name (`SAVE`) | 24 `Missing operand` |
| a number instead of a name (`SAVE 5`) | 13 `Type mismatch` |
| a drive that does not exist (`SAVE "Q:X.BAS"`) | 62 `Bad drive name` |
| anything after the name but `,A` | 2 `Syntax error` |
| the disk is full | 66 `Disk full` |
| the disk is write-protected | 68 `Disk write protected` |
| a drive name on a diskless machine | 56 `Bad file name` |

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

Run on the CF-3300 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_save.out`](../../evidence/kwdoc_save.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known.

**Every error** is not yet ticked: re-measured on 2026-10-07 every case of
`SAVE`'s enumerated error set ({2, 13, 24, 62} tokenised, {2} with `,A`)
agrees with the CF-3300
([`t6enum_b8_zb_1007.out`](../../evidence/t6enum_b8_zb_1007.out)), but the
keyword sweep does not yet carry a row for every code of every form.
**RAM usage** is not yet proven either.

Related, and not about `SAVE` alone: keys typed while a long disk write runs
are nearly all kept here (at most one in 22 lost in the timings measured, a
key that lands while a sector's bytes move) and partly lost on the CF-3300
(about 77 % kept there). Until
2026-10-11 zerobas kept fewer, about 42 %; the disk driver now waits for each
sector with interrupts on (D-FDCDI).

## What we found, and how

- **After a `SAVE` that fails its file is closed at the prompt** (2026-12-25). `SAVE` writes to file 0; a full or a protected disk leaves that
  file open, and the next `SAVE` works again, as on the references ([readings](../../evidence/saveerr_probe.out)).
- **A wildcard in a file name loaded the first match, or saved a file named
  with `?`** (fixed 2026-11-07, D-WILDSAVE, found by typed session S14_diskbin).
  On the CF-3300, `SAVE`, `SAVE ,A`, `BSAVE`, `LOAD`, `RUN`, `MERGE` and `BLOAD`
  with a `*` or `?` in the name are `Bad file name`, even when a file matches;
  zerobas wrote a file literally named `P???????.BAS`, or loaded the first match.
  `KILL`, `NAME`, `FILES` and `COPY` take wildcards on both
  ([`wildsave_snap_cf.out`](../../evidence/wildsave_snap_cf.out),
  [`wildload_snap_cf.out`](../../evidence/wildload_snap_cf.out),
  [after](../../evidence/wildsave_after.out)).

- **`SAVE "LPT:"`, `"CRT:"` and `"GRP:"` were `Bad file name`** (fixed
  2026-10-29, D-SAVEDEV). On both references the program stops first; then
  `SAVE "LPT:"` prints the listing on the printer, `SAVE "CRT:"` lists it on
  the screen as `LIST` does, and `SAVE "GRP:"` is `Illegal function call` —
  reported as happening outside the program (line 65535), yet still caught by
  `ON ERROR`. Found while measuring how a diskless machine treats device names
  for an error-handling program written for the project's program ladder
  ([`savedev_gate.out`](../../evidence/savedev_gate.out)).
- **A tape name of four or more letters was written corrupted** (fixed
  2026-10-17, D-TSVOVL; broken the day before): `SAVE "CAS:PDXY"` put
  `PDXYPD` on the tape. The bytes the name was built in overlapped the copy of
  the statement it was read from. And a `.` now ends the name, as on the
  VG-8020 and the CF-3300: `SAVE "CAS:PD.X"` writes `PD` (D-CASDOT;
  `cassave-acceptance` rows `sav-cas-4`, `sav-cas-dot`).
- **A text save wrote garbage for any number with a fraction or an exponent**
  (fixed 2026-10-11, D-LISTFLT; reported by Vampier). `SAVE "…",A` writes
  what `LIST` prints, and `LIST` printed such a number's stored bytes; the
  file then loaded as a different program. A save, `NEW`, `LOAD`, `LIST` and
  `RUN` round trip now reads the same as on the CF-3300.
- **Ctrl-STOP could not break a tape write** (fixed 2026-10-11, D-CASWBRK).
  On the VG-8020 a `CSAVE`, `BSAVE`, `SAVE` or `PRINT #` to tape broken in its
  data raises `Device I/O error` (19) in the line, which `ON ERROR` traps;
  zerobas wrote on to the end. The first try at measuring it broke each save
  a second in, inside the long leader that opens a file, where the VG-8020
  does not look at the keyboard — both machines ran on, which looked like
  agreement ([`caswbrk_diag4.out`](../../evidence/caswbrk_diag4.out)).
  A tape `SAVE` in a program reports it in line 65535 on the VG-8020, the
  direct-mode line, because the save leaves the run before it writes; its
  handler is still taken. zerobas does the same now.

- **The clock stopped while the disk worked** (fixed 2026-10-10, D-HOOKDI):
  a long `SAVE` kept `TIME` running for none of its work here, against 29 %
  on the CF-3300; now 24 %. The disk ROM's code ran with interrupts off, so keys typed meanwhile
  were lost too. The CF-3300 switches them off only while it moves each
  sector, and since 2026-10-11 so does zerobas (D-FDCDI)
  ([before](../../evidence/verbclock_run2.out),
  [after](../../evidence/verbclock_after.out)).
  `make loaddi-acceptance` has a `save` row.

- **`SAVE ,A` beside an open output file emptied that file** (fixed
  2026-10-03, D-ASAVECHAN), and a `SAVE ,A` after a `PRINT #` to `CRT:` listed
  the program to the screen and left the file empty (fixed 2026-10-08,
  D-ASAVEDEV).
- **Write errors never reached BASIC** (fixed 2026-09-28, D-WPROTECT): one
  instruction in our disk driver cleared the error flag on every failed
  write, so a write-protected disk "saved". The same work found that a `SAVE`
  with any file open wrote nothing and said nothing (D-SAVEOPEN). A full disk
  printed `load error` until D-DISKFULL (2026-10-02).
- **`SAVE` ended the line**, and read a `:` after the name as junk (fixed
  2026-09-28, D-SAVECOLON).
- **A text save did not end the program** (fixed 2026-09-15, D-KWSAVEEND,
  on disk; 2026-10-07, D-NODISKVERBS, on cassette).
- **`SAVE "CAS:name"` wrote a tokenised tape** (fixed 2026-08-07,
  D-CASSAVE). Both references write text; decoding the recordings of both
  forms on both machines showed `SAVE "CAS:x"` and `SAVE "CAS:x",A` are one
  behaviour: [cassave-msx1-characterization.md](../cassave-msx1-characterization.md).
- **A mistyped option printed `load error`** (fixed 2026-10-06, D-SAVETAIL);
  both references raise a trappable `Syntax error`.

## Where it lives

- `ex_save` in [basic/filestmt.asm](../../basic/filestmt.asm): open file 0, `LIST` into it (`list_all`), close it.
- The name: `file_name` in [basic/filename.asm](../../basic/filename.asm), one routine for every file statement and for the disk ROM (`$6A0E`).
- Without `,A` a disk file is saved as it is in memory: `sav_tokens`, then the disk ROM through H.BINS (`hk_dpsave` in [disk/kernel.asm](../../disk/kernel.asm)).
- The tape's header, its blocks and its end: `cas_head` in [basic/tapehead.asm](../../basic/tapehead.asm),
  `cas_wbyte` and `cas_ascii_finish` in [basic/tapewbyte.asm](../../basic/tapewbyte.asm).

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them
- [MSX-DOS](../concepts/msx-dos.md) — booting DOS, the BDOS, and the way back to BASIC
- [Program text](../concepts/program-text.md) — how a typed line becomes a program line

## Tests that cover it

- `make savedev-acceptance` — `SAVE` to the printer, the screen and `GRP:`, on
  both targets against their references (D-SAVEDEV).
- `make kwsweep` — a tokenised save read back with `LOF`, the text save ending
  the run, the error rows, and `SAVE` followed by more statements.
- `make savetail-acceptance` — the option errors, on disk and on cassette.
- `make diskascii-acceptance` and `make asavedev-acceptance` — the text file,
  byte for byte against the CF-3300.
- `make savedate-acceptance`, `make diskfull-acceptance`,
  `make wprotect-acceptance`, `make asavechan-acceptance` — the date stamp,
  a full disk, a protected disk, an open channel.
- `make cassave-acceptance` — what a cassette `SAVE` writes.
- `make listflt-acceptance` — a text save, `LOAD`, `LIST` and `RUN` of a
  program with fractional and large numbers, against the CF-3300.
- `make caswbrk-acceptance` — a tape `SAVE` broken with Ctrl-STOP.
- `make nodiskverbs-acceptance` — the diskless machine.
- `make kwram` — the RAM-usage comparison.
