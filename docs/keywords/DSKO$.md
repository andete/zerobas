<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `DSKO$` — write a raw disk sector

> **Compared with the real machines:** no difference known.

## Summary

`DSKO$ d,s` writes the disk system's sector buffer to sector `s` of drive
`d`. The buffer is the one [`DSKI$`](DSKI$.md) reads into, and its address is
the word at `&HF351`; the usual pattern is read a sector with `DSKI$`, change
bytes with `POKE`, write it back with `DSKO$`. It writes below the file
system, so it can damage a disk. It is a statement of Disk BASIC: the reference
is the National CF-3300.

## Syntax

```
DSKO$ <drive number>, <sector number>
```

Two arguments, always. `DSKO$` is a statement only: `A$=DSKO$(0,0)` is
`Syntax error`.

## Details

- **It writes whatever is in the buffer**, to the sector named;
  `A$=DSKI$(0,0):DSKO$ 0,0` runs without an error.
- **The change is on the disk at once.** Writing a changed root-directory
  sector renames a file as far as `FILES` is concerned — the example does
  exactly that.
- **The drive is checked as for `DSKI$`**: drive 0 is the one drive, and a drive that does not exist is `Bad drive name` (error 62).
- **A write that fails is silent.** A sector past the disk's end (`DSKO$ 0,1440` on a 720 KB disk) and a **write-protected disk** give no error, and nothing is written.
- **A string argument** (`DSKO$ "A",0`) is `Type mismatch` (error 13);
  **one argument** (`DSKO$ 0`) is `Syntax error` (error 2).
- **No disk in the drive** is `Disk offline` (error 70), trappable.
- **On a machine without a disk ROM** `DSKO$` is `Illegal
  function call` (error 5) — even `DSKO$ 0`, because the word is refused
  before its arguments are read.

| you write | you get |
|---|---|
| `DSKO$ 0,7` | the buffer is written to sector 7 |
| `DSKO$ 5,0` | error 62, `Bad drive name` |
| `DSKO$ "A",0` | error 13, `Type mismatch` |
| `DSKO$ 0` | error 2, `Syntax error` |
| `DSKO$ 0,0` with no disk | error 70, `Disk offline` |

## Example

This changes the first letter of the first directory entry, so `TEST.BIN`
is listed as `XEST.BIN` afterwards. The other files are untouched.

```
10 A$=DSKI$(0,7)
20 B=PEEK(&HF351)+256*PEEK(&HF352)
30 POKE B,ASC("X")
40 DSKO$ 0,7
50 FILES:PRINT
60 ON ERROR GOTO 90
70 DSKO$ 5,0
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
XEST    .BIN HI      .TXT PROG    .BIN
PROG    .BAS PROG2   .BAS PROG3   .BAS
Error 62
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_dsko_s.out)).

## Differences from the reference

None known.

## Related concepts

- [Disk BASIC](../concepts/disk.md) — files on a 720 KB floppy

## In zerobas

A statement of the disk ROM: its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the hook itself, with `Illegal function call` under it for a machine
without a disk ROM.

In the disk ROM it is `hk_dsko` ([disk/kernel-console.asm](../../disk/kernel-console.asm)).

The tests are `make dskio-acceptance kwsweep nodiskerr-acceptance nodisk-acceptance kwram`.
