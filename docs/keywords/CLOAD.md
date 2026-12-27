<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no run='CLOAD "ZR"' answers=LIST verify=no reason="needs a cassette" -->

# `CLOAD` — load a BASIC program from cassette

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`CLOAD "name"` searches the cassette for a BASIC program saved with
[`CSAVE`](CSAVE.md) under that name and makes it the program in memory,
replacing the old one. Bare `CLOAD` takes the next such program on the tape.
The reference is the Philips VG-8020, a cassette-only MSX; where a tape row
was also run on the National CF-3300, it agreed. zerobas finds, skips and
loads the same files, and prints the same search messages.

## Syntax

```
CLOAD [<name>]
CLOAD? [<name>]
```

The name is a string expression (`CLOAD A$` works). `CLOAD?` compares the
tape with the program in memory instead of loading it; a difference is error
20, `Verify error`, and the program in memory is left as it was.

## Details

- **The search prints what it sees.** Every program passed over prints
  `Skip :` and its name, and the one taken prints `Found:` and its name, the
  same rows on both machines.
- **Only tokenised programs count.** `CLOAD` looks for files written by
  `CSAVE`; an ASCII program (written by `SAVE "CAS:..."`) or a binary file
  (written by `BSAVE`) is stepped over silently, even under the same name — no
  `Skip :` row is printed for it.
- **A missing program is not an error.** The machine keeps searching the tape
  for as long as it plays; the only way out is Ctrl-STOP.
- **Ctrl-STOP during the search** is `Device I/O error` (19), which an
  `ON ERROR` handler can trap.
- **Run from a program, `CLOAD` stops it**: after the load the machine returns
  to `Ok`, and the rest of the old program does not run. A successful `CLOAD?`
  also ends the line. The screen mode stays: after a `CLOAD` in `SCREEN 2` the machine reads its next line there, without a visible
  `Ok` ([`tapestart_probe.out`](../../evidence/tapestart_probe.out)).
- **Two programs on one tape both load**, by name or with two bare `CLOAD`s in
  a row.

### Errors

| situation | error |
|---|---|
| a number instead of a name (`CLOAD 5`) | 13 `Type mismatch` |
| Ctrl-STOP during the search | 19 `Device I/O error` |

`CLOAD`'s full error set has never been enumerated on the reference, because
every other `CLOAD` form waits for the tape; that is why **every error** is not
yet ticked.

## Example

A tape holding two programs saved with `CSAVE`: `ZQ` (`10 PRINT"[Z9]"`) and
then `ZR` (`10 PRINT"[Z8]"`). Typed with the tape rewound:

```
CLOAD "ZR"
Skip :ZQ
Found:ZR
LIST
10 PRINT"[Z8]"
```

This example needs a cassette, so it is not run by the example checker. The
same search — `CLOAD"ZR"` reading `Skip :ZQ` and `Found:ZR`, and bare `CLOAD`
reading `Found:ZQ` — is a row of `make kwsweep`, run against the VG-8020 with
that two-program tape.

## Differences from the reference

None known.

**Every error** and **RAM usage** are not yet proven.

## On a turbo R

A turbo R has no cassette port: `CLOAD` is a `Syntax error` there, on the FS-A1GT and on zerobas
([the turbo R's own statements](../concepts/turbor-statements.md)).

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them

## What we found, and how

- **`CLOAD` in a graphics program went back to a text screen** (fixed 2026-12-27). A course on tape puts `CLOAD` and `RUN` into the
  keyboard buffer and does a `CLOAD` of its own in `SCREEN 2`: on the VG-8020 the typed `CLOAD` gets lost in the graphics screen and the
  `RUN` starts the new program. Here the `CLOAD` was read, and waited for a next program that is not there.
- **`CLOAD` looked at the rest of the line, and `CLOAD?` kept the variables** (fixed 2026-12-25). On the VG-8020 and the NMS 8250 whatever
  stands behind the name is not looked at (`CLOAD "X",1` loads, `CLOAD:PRINT 7` prints nothing), and a `CLOAD?` that finds no difference
  clears the variables as a load does ([`tapeload_probe.out`](../../evidence/tapeload_probe.out)).
- **The old program goes when the new one is found.** Broken with Ctrl-STOP in the search the old one is still there; broken in the data
  the memory holds an empty program. Both as on the references since the same day.
- **A `CLOAD?` mismatch printed `Verify error` but was not an error** (fixed
  2026-10-28). On the VG-8020 `PRINT ERR` reads 20 afterwards; here it read 0,
  because the text was printed without the error being raised
  ([`cloadverr_run.out`](../../evidence/cloadverr_run.out)). It is now raised
  as error 20, the same text.
- **A program saved from another start address loaded as garbage** (fixed
  2026-10-22, D-LOADBASE). A saved program records where each line sat on
  the machine that saved it. zerobas worked out the first line's length by
  assuming that machine's program started at `&H8001`, as its own does; one
  saved with the start moved to `&HC001` (a 16 KB machine's, or after
  `POKE &HF676`) listed as junk. The CF-3300 loads it, also when that line
  holds numbers like `256` whose stored form contains a zero byte
  ([`txttab_saveload.out`](../../evidence/txttab_saveload.out),
  [`txttab_saveload2.out`](../../evidence/txttab_saveload2.out)). zerobas
  now reads the first line to its end instead, on tape and on disk
  ([`loadbase_zb.out`](../../evidence/loadbase_zb.out)).
- **Ctrl-STOP could not break a tape read once the file was found** (fixed
  2026-10-11, D-CASRBRK). The VG-8020 stops the read and says `Device I/O
  error` (19); zerobas read on to the end, because its cassette routines
  never looked at the keyboard after the search
  ([`casrbrk_diag.out`](../../evidence/casrbrk_diag.out)).
- **The tape search did not filter by file type** (fixed 2026-10-08,
  D-CASTYPE). On a tape holding an ASCII `X` and then a tokenised `X`,
  `CLOAD "X"` read the ASCII one here and the tokenised one on the VG-8020,
  which steps over the other type as it steps over a wrong name
  ([`castype_after.out`](../../evidence/castype_after.out)). A binary file
  ahead of the program stopped the search with an error (D-CASBIN, the same
  day).
- **Ctrl-STOP during the search printed `load error` and the program ran on**
  (fixed 2026-10-08, D-CASBRK). The VG-8020 raises 19, and a handler sees it.
- **A second program on a real tape could not be loaded** (fixed 2026-09-28,
  D-CASRELOCK). After skipping or loading a program, the tape reader tried to
  lock onto the seven zero bytes a CSAVE writes after it, and read
  `load error`. An earlier report of this (D-CLOADSKIP, 2026-09-23) had been
  withdrawn on the strength of a test tape that no real machine writes.
- **`CLOAD` in a program kept running the program it had just replaced**
  (fixed 2026-09-28, D-CLOADPROG): `Syntax error in 3346`, a line number read
  out of the new program, where both references stop at `Ok`.
- **`CLOAD 5` printed `load error`** (fixed 2026-09-05, D-CSAVEEXPR); both
  references say `Type mismatch`, and the name became a string expression.
- **zerobas printed no search messages** (fixed 2026-08-07, D-CASSEARCH).
  Both references print `Found:` and `Skip :` rows for every verb that
  searches the tape: [cassearch-msx1-characterization.md](../cassearch-msx1-characterization.md).

## Where it lives

- `ex_cload` in [basic/tape.asm](../../basic/tape.asm): the `?`, the name or none (`cas_name` in [basic/tapename.asm](../../basic/tapename.asm)), and the
  load. Bytes are stored until ten zeros in a row have come: a stored program ends in three and `CSAVE` writes seven more. `relink_from`
  then finds the program's end by its lines.
- The search, `cas_find` there: behind each header tone the first ten bytes must be the type; at the first that is not, the next tone is looked
  for. So a file's data is passed without a look at what is in it.
- The tape signal itself: [tape/tape.asm@b9fe47e1a](https://github.com/andete/zerobas/blob/b9fe47e1a6c2/tape/tape.asm).

## Tests that cover it

- `tests/test_loadbase.py` (in `make unit-test`) — a program saved from
  another start address loads the same, and one that ends in a double-precision 0.
- `make tapeload-acceptance` — `CLOAD` and `CLOAD?` after a `RUN`, with a longer or shorter program in memory, with text behind the name, in
  a program, under `ON ERROR`, and broken with Ctrl-STOP in the search and in the data.
- `make kwsweep` — the named form (`Skip :ZQ` then `Found:ZR`), the bare form,
  and `CLOAD 5`, against the VG-8020 with a prepared tape.
- `make castail-acceptance` — the search rows, two programs on one tape, and
  `CLOAD` from a running program, on the VG-8020, the CF-3300 and zerobas.
- `make castype-acceptance` and `make casbin-acceptance` — the search by file
  type.
- `make casbrk-acceptance` — Ctrl-STOP during the search.
- `make casrbrk-acceptance` — the tape read broken with Ctrl-STOP, in the
  header leader and in the data.
- `make kwram` — the RAM-usage comparison.
- `make cloadverr-acceptance` — a `CLOAD?` mismatch, then `PRINT ERR`, on
  the VG-8020 and zerobas.
