<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `NAME` — rename a file on the disk

> **Compared with the real machines:** no difference known.

## Summary

`NAME "old" AS "new"` gives a file on the disk a new name. The file's bytes
stay where they are; only its directory entry changes, so it keeps its place
in the [`FILES`](FILES.md) listing. It is a statement of Disk BASIC.

## Syntax

```
NAME <old file name> AS <new file name>
```

Both names are string expressions.

## Details

- **The new name carries the old file's bytes**: a 5-byte file renamed and
  reopened under its new name still has `LOF` 5.
- **An open file cannot be renamed** (`File still open`, error 64) — under
  the spelling it was opened with; a different case goes through. This comes
  before everything behind the old name: `NAME "A"` with no `AS`, a wrong new
  name and one that exists are all error 64 while `A` is open.
- **The old name is looked up next**, before the new name is even read. So
  if the old file is missing the answer is `File not found` whatever follows:
  `NAME "X.DAT" AS 5` and `NAME "NOPE.TXT"` (no `AS` at all) are both
  error 53.
- **Then the new name is checked**: if the old file exists, `NAME "HI.TXT"
  AS 5` is `Type mismatch` and `NAME "HI.TXT"` with no `AS` is `Syntax error`.
- **Blanks may stand inside `AS`**: `NAME "A.TXT" A S "B.TXT"` works.
- **The new name must be free**: renaming onto an existing file is
  `File already exists` (error 65).

### Errors

| situation | error |
|---|---|
| the old file does not exist (with or without `AS`) | 53 `File not found` |
| the new name already exists | 65 `File already exists` |
| the old file is open, whatever follows its name | 64 `File still open` |
| a number as the old name (`NAME 5 AS "B"`) | 13 `Type mismatch` |
| a number as the new name, old file present | 13 `Type mismatch` |
| no `AS` part, old file present | 2 `Syntax error` |
| a new name with the other drive (`NAME "A.TXT" AS "B:C.TXT"`) | 71 `Rename across disk` |
| no disk in the drive | 70 `Disk offline` |
| no disk ROM | 5 `Illegal function call` |

## Example

On the test disk, which holds `TEST.BIN`, `HI.TXT`, `PROG.BIN`, `PROG.BAS`,
`PROG2.BAS` and `PROG3.BAS`:

```
10 ON ERROR GOTO 80
20 NAME "HI.TXT" AS "HELLO.TXT"
30 NAME "NONE.TXT" AS "X.TXT"
40 NAME "PROG.BAS" AS "PROG2.BAS"
50 FILES
60 END
80 PRINT "Error";ERR:RESUME NEXT
RUN
Error 53
Error 65
TEST    .BIN HELLO   .TXT PROG    .BIN
PROG    .BAS PROG2   .BAS PROG3   .BAS
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_name.out)).

## Differences from the reference

None known.

## Related concepts

- [Disk BASIC](../concepts/disk.md) — files on a 720 KB floppy

## In zerobas

A statement of the disk ROM: its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the hook itself, with `Illegal function call` under it for a machine
without a disk ROM.

In the disk ROM it is `hk_name` ([disk/kernel-filecmd.asm](../../disk/kernel-filecmd.asm)). It works under MS-BASIC too.

The tests are `make diskbasic-acceptance kwsweep namegate-acceptance nameord-acceptance nodiskerr-acceptance nodisk-acceptance kwram`.
