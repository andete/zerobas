<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes verify=no reason="needs a printer" -->

# `LFILES` — list the files on the disk to the printer

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`LFILES` prints the disk's directory on the printer instead of the screen; `LFILES "pattern"` prints only the names that
match. It is [`FILES`](FILES.md) with a different destination and a different layout. It needs both a disk and a printer.

## Syntax

```
LFILES [<file name pattern>]
```

The pattern is a string expression with the wildcards `?` and `*`, as for
`FILES`.

## Details

- **One entry per line**, not three per row: each entry is `NAME    .EXT`,
  a space, then a carriage return and line feed. The screen form packs
  entries side by side; the printer form does not.
- **A pattern filters**, with wildcards: `LFILES "*.BAS"` prints only the
  `.BAS` files.
- **Nothing matches** — or a bare `LFILES` on an empty disk — prints nothing
  on the printer and `File not found` (error 53) on the screen.
- **The printer head ends at column 0**, because every entry ends its own
  line; `LPOS(0)` reads 0 afterwards even if an `LPRINT "AB";` had left the
  head part-way along a line before.
- **The screen is the output again for the next statement**:
  `LFILES:PRINT "X"` puts the `X` on the screen, not the printer.
- **With no printer connected** it waits for one: in a test run without a
  printer, `LFILES` never finished.
- **On a machine without a disk ROM** `LFILES` is `Illegal
  function call` (error 5).

The errors are those of [`FILES`](FILES.md), as far as they were measured; `LFILES 5` and a bad drive name were not.

## Example

On the test disk, which holds `TEST.BIN`, `HI.TXT`, `PROG.BIN`, `PROG.BAS`,
`PROG2.BAS` and `PROG3.BAS`, with a printer attached:

```
10 ON ERROR GOTO 50
20 LFILES "*.BAS"
30 LFILES "NONE.*"
40 END
50 PRINT "Error";ERR:RESUME NEXT
RUN
Error 53
```

The screen shows only the error from line 30. The printer receives three
lines, one per `.BAS` file:

```
PROG    .BAS
PROG2   .BAS
PROG3   .BAS
```

(each with a trailing space before the line end). This example needs a printer,
so the example checker does not run it; `make lptverb-acceptance` measures the
same behaviour — the printer's log, byte for byte — on zerobas and the
CF-3300.

## Differences from the reference

None known.

## Related concepts

- [Disk BASIC](../concepts/disk.md) — files on a 720 KB floppy

## In zerobas

A statement of the disk ROM: its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the hook itself, with `Illegal function call` under it for a machine
without a disk ROM.

In the disk ROM `hk_files` ([disk/kernel-filecmd.asm](../../disk/kernel-filecmd.asm)) serves both `FILES` and `LFILES`; BASIC calls the hook with A = 1 for `LFILES`.

The tests are `make lptverb-acceptance kwsweep nodisk-acceptance kwram`.
