<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no run='CLOAD "ZR"' answers=LIST verify=no reason="needs a cassette" -->

# `CLOAD` — load a BASIC program from cassette

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`CLOAD "name"` searches the cassette for a BASIC program saved with [`CSAVE`](CSAVE.md) under that name and makes it the
program in memory, replacing the old one. Bare `CLOAD` takes the next such program on the tape. 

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
  same rows.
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
  also ends the line. The screen mode stays: after a `CLOAD` in `SCREEN 2` the machine reads its next line there, without a visible `Ok`.
- **What stands behind the name is not looked at**: `CLOAD:PRINT 7` prints nothing.
- **The old program goes when the new one is found.** Broken with Ctrl-STOP during the search, the old one is still there; broken in the data, the memory
  holds an empty program.
- **A `CLOAD?` that finds no difference clears the variables**, as a load does.
- **Two programs on one tape both load**, by name or with two bare `CLOAD`s in
  a row.

### Errors

| situation | error |
|---|---|
| a number instead of a name (`CLOAD 5`) | 13 `Type mismatch` |
| Ctrl-STOP during the search | 19 `Device I/O error` |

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

## On a turbo R

A turbo R has no cassette port: `CLOAD` is a `Syntax error` there, on the FS-A1GT and on zerobas
([the turbo R's own statements](../concepts/turbor-statements.md)).

## Related concepts

- [The cassette](../concepts/cassette.md) — files on tape, and how BASIC finds them

## In zerobas

- `ex_cload` in [basic/tape.asm](../../basic/tape.asm): the `?`, the name, and the load. Bytes are stored until ten zeros in a row have come: a stored
  program ends in three and `CSAVE` writes seven more.
- `cas_find` there searches: behind each header tone the first ten bytes must be the type; at the first that is not, the next tone is
  looked for.
- The tape signal itself is the BIOS's ([cbios/src/tape.asm](../../cbios/src/tape.asm)).

The tests are `make unit-test tapeload-acceptance kwsweep castail-acceptance castype-acceptance casbin-acceptance casbrk-acceptance casrbrk-acceptance kwram cloadverr-acceptance`.
