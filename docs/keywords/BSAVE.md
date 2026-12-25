<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `BSAVE` — save a block of memory to a file

> **Status (2026-10-11):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error not yet proven. No known
> divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`BSAVE "file",start,end` writes the bytes from `start` to `end` (both
included) to a file, with a header that lets [`BLOAD`](BLOAD.md) put them back
in the same place. An optional fourth address says where `BLOAD ...,R` should
start running them. It works on disk (the reference is the National CF-3300)
and on cassette (the Philips VG-8020).

## Syntax

```
BSAVE <file name>,<start>,<end>[,<exec>]
BSAVE <file name>,<start>,<end>,S          (disk only: save video memory)
```

The file name is a string expression and may carry a device (`"A:X.BIN"`,
`"CAS:X"`). The addresses are numeric expressions; a hexadecimal literal such
as `&HC800` is the usual way to write them.

## Details

- **The file is a 7-byte header plus the bytes.** The header is `&HFE`, then
  the start, end and exec addresses, low byte first.
- **The exec address defaults to the start.** With a fourth argument of
  `&HC900` on a block saved from `&HC800`, the header's seventh byte (the
  exec's high byte) reads 201; without it, 200.
- **The exec address can be a variable**: `BSAVE "F",&HC000,&HC00F,Q` saves
  with exec = Q.
- **`,S` saves video memory — on disk only.** On a disk `,S` is the VRAM flag,
  and `,SX` is `Syntax error`. On cassette there is no flag: in
  `BSAVE "CAS:X",&HC000,&HC010,S` the `S` is a variable used as the exec
  address, on both reference machines.
- **The exec is checked like an address**: `70000` is `Overflow` (6) and
  `"A"` is `Type mismatch` (13), and on disk the file is then not created.
- **The rest of the line runs**: `BSAVE "X.BIN",A,B:PRINT "saved"` prints.
- **Junk after the arguments is `Syntax error`, and no file is written**
  (`BSAVE "X.BIN",&HD000,&HD0FF 5`): the whole statement is read before the
  file is opened.
- **An open output file is left alone**: a `BSAVE` between two `PRINT #1`s
  does not disturb the file being written on channel 1.
- **On a diskless machine** a name with no device goes to the cassette, and
  a drive name (`"A:X"`) is `Bad file name` (56).

### Errors

| situation | error |
|---|---|
| the end address left out (`BSAVE "X.BIN",&HC000`) | 2 `Syntax error` |
| a fifth argument | 2 `Syntax error` |
| a string as an address (`BSAVE "X.BIN","A",1`) | 13 `Type mismatch` |
| a number instead of a name (`BSAVE 5,1,2`) | 13 `Type mismatch` |
| an exec past 65535 | 6 `Overflow` |
| a drive name on a diskless machine | 56 `Bad file name` |

The enumerated set is {2, 13} for both forms, the same on both machines.

## Example

```
10 ON ERROR GOTO 110
20 A=&HC800
30 FOR I=0 TO 4:POKE A+I,65+I:NEXT
40 BSAVE "ABC.BIN",A,A+4
50 FOR I=0 TO 4:POKE A+I,0:NEXT
60 BLOAD "ABC.BIN"
70 FOR I=0 TO 4:B$=B$+CHR$(PEEK(A+I))
80 NEXT:PRINT B$
90 BSAVE "X.BIN",A
100 END
110 PRINT "Error";ERR:RESUME NEXT
RUN
ABCDE
Error 2
```

Run on the CF-3300 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_bsave.out`](../../evidence/kwdoc_bsave.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known.

**Every error** is not yet ticked: re-measured on 2026-10-07 every case of
`BSAVE`'s error set agrees with the CF-3300
([`t6enum_b8_zb_1007.out`](../../evidence/t6enum_b8_zb_1007.out)), but the
keyword sweep does not yet carry a row for each code of each form, which the
rung requires. **RAM usage** is not yet proven either.

## What we found, and how

- **A wildcard in a file name loaded the first match, or saved a file named
  with `?`** (fixed 2026-11-07, D-WILDSAVE, found by typed session S14_diskbin).
  On the CF-3300, `SAVE`, `SAVE ,A`, `BSAVE`, `LOAD`, `RUN`, `MERGE` and `BLOAD`
  with a `*` or `?` in the name are `Bad file name`, even when a file matches;
  zerobas wrote a file literally named `P???????.BAS`, or loaded the first match.
  `KILL`, `NAME`, `FILES` and `COPY` take wildcards on both
  ([`wildsave_snap_cf.out`](../../evidence/wildsave_snap_cf.out),
  [`wildload_snap_cf.out`](../../evidence/wildload_snap_cf.out),
  [after](../../evidence/wildsave_after.out)).

- **Junk after the arguments wrote the file first** (changed 2026-10-19,
  D-ROMSIZE step 1): `BSAVE "X.BIN",&HD000,&HD0FF 5` saved X.BIN and only then
  raised `Syntax error`; on the CF-3300 the same line is `Syntax error` with no
  file written ([`bsave_hook_run.out`](../../evidence/bsave_hook_run.out),
  from [`bsave_hook_probe.py`](../../evidence/bsave_hook_probe.py)). The end
  of the statement is now required before the open, as `SAVE` already did.
- **A tape name of four or more letters was written corrupted** (fixed
  2026-10-17, D-TSVOVL; broken the day before), as with `SAVE`. And a `.` now
  ends the name, as on the VG-8020 and the CF-3300: `BSAVE "CAS:PF.X",…` writes
  `PF` (D-CASDOT; `cassave-acceptance` row `bsv-cas-dot`).
- **Ctrl-STOP could not break a tape write** (fixed 2026-10-11, D-CASWBRK).
  On the VG-8020 a `CSAVE`, `BSAVE`, `SAVE` or `PRINT #` to tape broken in its
  data raises `Device I/O error` (19) in the line, which `ON ERROR` traps;
  zerobas wrote on to the end. The first try at measuring it broke each save
  a second in, inside the long leader that opens a file, where the VG-8020
  does not look at the keyboard — both machines ran on, which looked like
  agreement ([`caswbrk_diag4.out`](../../evidence/caswbrk_diag4.out)).

- **The clock stopped while the disk worked** (fixed 2026-10-10, D-BLDI):
  a long `BSAVE` to disk kept `TIME` running for none of its work here,
  against 30 % on the CF-3300; now 27 %. After the first sector every disk transfer came back with
  interrupts off, so keys typed meanwhile were lost too; now each one gives
  back the state it found ([before](../../evidence/verbclock_run.out),
  [after](../../evidence/verbclock_bldi.out)). `make loaddi-acceptance`
  has a `bsave` row.

- **A variable exec address was refused** (fixed 2026-10-07, D-BSAVEVAR).
  `BSAVE "F",&HC000,&HC00F,Q` printed `load error` and saved nothing; both
  references save with exec = Q
  ([`bsavevar_before.out`](../../evidence/bsavevar_before.out)).
- **Bad tails on cassette printed `load error`** (fixed 2026-10-07,
  D-TAPETAIL), and measuring them showed that a tape `BSAVE` has no `,S` flag
  on either reference — `S=70000` first makes it `Overflow`, which only a
  variable can do ([`tapetail_after.out`](../../evidence/tapetail_after.out)).
- **A disk `BSAVE` beside an open output file emptied that file** (fixed
  2026-10-03, D-ASAVECHAN): the save streamed through the same buffers as the
  open channel, and the CF-3300's file came back whole where ours was 0 bytes.
- **`BSAVE` ended the line** (fixed 2026-09-28, D-SAVECOLON).
- **The file name had to be a literal** (fixed 2026-08-21, D-FNEXPR2); it is a
  string expression on both references.

## Where it lives

- `ex_bsave` in [basic/filestmt.asm](../../basic/filestmt.asm) and `bsv_name` in [basic/files.asm](../../basic/files.asm): the name. A disk ROM takes the statement over there (H.PARD); it knows it by the
  return address `$6E95`, as on the references, and writes the file: `hk_dpbsave` in [disk/kernel.asm](../../disk/kernel.asm) over
  [basic/sv-bsvdisk.inc](../../basic/sv-bsvdisk.inc).
- Tape: the addresses are read in [overflow/loadsave.asm](../../overflow/loadsave.asm), and [overflow/save.asm](../../overflow/save.asm) writes the file
  ([basic/sv-bsvcas.inc](../../basic/sv-bsvcas.inc)).

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them

## Tests that cover it

- `make kwsweep` — a round trip through the disk (save, overwrite, load, read
  back), the exec address read out of the header, `,R` running what was saved,
  `,S` with `BLOAD`, the error row for a missing end address, and `BSAVE`
  followed by more statements.
- `make bsavevar-acceptance` — a variable as the exec address, and `,SX`.
- `make caswbrk-acceptance` — a tape `BSAVE` broken with Ctrl-STOP.
- `make tapetail-acceptance` — the cassette tails and the exec typed as an
  address, on both references.
- `make asavechan-acceptance` — `BSAVE` beside an open output channel.
- `make nodiskverbs-acceptance` — the diskless machine.
- `make kwram` — the RAM-usage comparison.
