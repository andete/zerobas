<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `KILL` — delete a file from the disk

> **Compared with the real machines:** no difference known.

## Summary

`KILL "name"` deletes a file from the disk and gives its space back. The name
may contain the wildcards `?` and `*`, and then every matching file is
deleted. It is a statement of Disk BASIC.

## Syntax

```
KILL <file name>
```

The name is a string expression and may carry a drive (`"A:HI.TXT"`).

## Details

- **The space comes back at once**: deleting a small file on the test disk
  raises [`DSKF`](DSKF.md) by one.
- **A wildcard deletes every match**: `KILL "*.BAS"` removes all the `.BAS`
  files and leaves the rest.
- **An open file cannot be deleted** — open for input, output, append or
  random access, and also when it is only matched by a wildcard. A file that
  has been `CLOSE`d can be. The answer is `File still open` even without a disk
  in the drive, and the open file reads on as if nothing happened.
- **Deleting another file leaves an open one intact.**

### Errors

| situation | error |
|---|---|
| no such file | 53 `File not found` |
| the file is open, under the same spelling | 64 `File still open` |
| a drive that does not exist (`KILL "Q:A.TXT"`) | 62 `Bad drive name` |
| a number instead of a name (`KILL 5`) | 13 `Type mismatch` |
| no name at all (`KILL`) | 24 `Missing operand` |
| no disk in the drive | 70 `Disk offline` |
| no disk ROM | 5 `Illegal function call` |

## Example

On the test disk, which holds `TEST.BIN`, `HI.TXT`, `PROG.BIN`, `PROG.BAS`,
`PROG2.BAS` and `PROG3.BAS`:

```
10 ON ERROR GOTO 70
20 KILL "HI.TXT"
30 KILL "*.BAS"
40 KILL "HI.TXT"
50 FILES
60 END
70 PRINT "Error";ERR:RESUME NEXT
RUN
Error 53
TEST    .BIN PROG    .BIN
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_kill.out)).

## Differences from the reference

None known.

## Related concepts

- [Disk BASIC](../concepts/disk.md) — files on a 720 KB floppy

## In zerobas

A statement of the disk ROM: its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the hook itself, with `Illegal function call` under it for a machine
without a disk ROM.

In the disk ROM it is `hk_kill` ([disk/kernel-filecmd.asm](../../disk/kernel-filecmd.asm)). It works under MS-BASIC too.

The tests are `make diskbasic-acceptance kwsweep dout-acceptance nodiskerr-acceptance nodisk-acceptance kwram`.
