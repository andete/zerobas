<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `FILES` — list the files on the disk

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`FILES` prints the names of the files on the disk; `FILES "pattern"` prints
only the names that match, with `?` and `*` as wildcards. It is a statement of Disk BASIC. [`LFILES`](LFILES.md) is the same listing sent to the
printer.

## Syntax

```
FILES [<file name pattern>]
```

The pattern is a string expression and may carry a drive (`"A:*.BAS"`).

## Details

- **Each entry is printed as `NAME    .EXT`** — the name padded to eight
  characters, a dot, the extension — followed by a space. At `WIDTH 40` that
  makes three entries per row. A name without an extension has a space where the dot would be.
- **Entries come in directory order**, not sorted.
- **A drive alone** lists the whole disk: `FILES "B:"`. `FILES ""` is `Bad file name`.
- **Wildcards** work as in file names: `FILES "*.BAS"` lists `PROG.BAS`,
  `PROG2.BAS` and `PROG3.BAS` on the test disk, and `FILES "PROG*.*"` adds
  `PROG.BIN`.
- **The cursor stays after the last entry**, on its row; the listing does
  not end with a new line of its own.
- **Nothing matches** — a pattern that finds no file, or a bare `FILES` on an
  empty disk — is `File not found` (error 53).

### Errors

| situation | error |
|---|---|
| no file matches the pattern | 53 `File not found` |
| an empty disk (bare `FILES`) | 53 `File not found` |
| a drive that does not exist (`FILES "Q:*.*"`) | 62 `Bad drive name` |
| a number instead of a pattern (`FILES 5`) | 13 `Type mismatch` |
| junk after the statement (`FILES,`) | 2 `Syntax error` |
| no disk in the drive | 70 `Disk offline` |
| no disk ROM | 5 `Illegal function call` |

## Example

On the test disk, which holds `TEST.BIN`, `HI.TXT`, `PROG.BIN`, `PROG.BAS`,
`PROG2.BAS` and `PROG3.BAS`:

```
10 FILES:PRINT
20 FILES "*.BAS":PRINT
30 ON ERROR GOTO 60
40 FILES "NONE.*"
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
TEST    .BIN HI      .TXT PROG    .BIN
PROG    .BAS PROG2   .BAS PROG3   .BAS
PROG    .BAS PROG2   .BAS PROG3   .BAS
Error 53
```

The `PRINT` after each `FILES` ends the listing's last row, which `FILES`
leaves open.

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_files.out)).

## Differences from the reference

- `FILES "A:   .   "`, blanks around a point alone, lists every file on the original machines; here it is `Bad file name`. `COPY` with such a name too
  ([measured](../../evidence/blankname_probe.out)).

## Related concepts

- [MSX-DOS](../concepts/msx-dos.md) — booting DOS, the BDOS, and the way back to BASIC
- [How the ROMs fit together](../concepts/rom-layout.md)

## In zerobas

A statement of the disk ROM: its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the hook itself, with `Illegal function call` under it for a machine
without a disk ROM.

In the disk ROM `hk_files` ([disk/kernel-filecmd.asm](../../disk/kernel-filecmd.asm)) reads the pattern and walks the directory, for `FILES` and `LFILES`. It works under
MS-BASIC too.

The tests are `make filesnl-acceptance diskbasic-acceptance kwsweep lptverb-acceptance nodiskerr-acceptance nodisk-acceptance kwram`.
