<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `RSET` — fill a string in place, right-justified

> **Compared with the real machines:** no difference known.

## Summary

`RSET v$ = s$` copies `s$` into the bytes `v$` already has, against the
right edge, with spaces in front. The length of `v$` never changes. It is the
mirror of [`LSET`](LSET.md), and like it is mostly used on
[`FIELD`](FIELD.md) variables before `PUT` writes a record. It is a statement of Disk BASIC.

## Syntax

```
RSET <string variable> = <string expression>
```

## Details

- **Right-justified, space-padded**: `RSET A$="HI"` on a 6-byte field makes
  it `    HI`.
- **A longer value is cut to fit, keeping its FIRST characters** — the same
  end `LSET` keeps, not the last ones: `RSET B$="HELLO"` on a 2-character
  `B$` makes it `HE`, not `LO`.
- **It works on any string variable**, fielded or not; on a plain variable
  it overwrites the current characters in place (`RSET A$="HI"` on
  `A$="XXXXX"` gives `   HI`). An empty or never-assigned target is left
  alone, with no error.
- **On a machine without a disk ROM** `RSET` is `Illegal
  function call` (error 5).

### Errors

| situation | error |
|---|---|
| a numeric target (`RSET A=1`) | 13 `Type mismatch` |
| a numeric value (`RSET A$=5`) | 13 `Type mismatch` |
| no value after `=` (`RSET A$=`) | 24 `Missing operand` |
| no `=` at all (`RSET A$`) | 2 `Syntax error` |
| not a variable (`RSET 5="A"`) | 2 `Syntax error` |

## Example

```
10 OPEN "R.DAT" AS #1 LEN=6
20 FIELD #1,6 AS A$
30 RSET A$="HI":PRINT "[";A$;"]"
40 B$="AB":RSET B$="HELLO":PRINT B$
50 ON ERROR GOTO 80
60 RSET A$
70 CLOSE:END
80 PRINT "Error";ERR:RESUME NEXT
RUN
[    HI]
HE
Error 2
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_rset.out)).

## Differences from the reference

None known.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer

## In zerobas

A statement of the disk ROM: its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the hook itself, with `Illegal function call` under it for a machine
without a disk ROM.

In the disk ROM `ms_rset` ([disk/kernel-console.asm](../../disk/kernel-console.asm)) shares its code with `LSET`. It stores into the variable's own bytes, which for a `FIELD`
variable lie in the file's record.

The tests are `make diskbasic-acceptance lrvar-acceptance kwsweep nodisk-acceptance kwram`.
