<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# `LSET` — fill a string in place, left-justified

> **Compared with the real machines:** no difference known.

## Summary

`LSET v$ = s$` copies `s$` into the bytes `v$` already has, from the left,
and fills the rest with spaces. The length of `v$` never changes. Its usual
job is to fill a [`FIELD`](FIELD.md) variable — a piece of a random-file
record — before `PUT` writes the record. [`RSET`](RSET.md) is the same with
right-justification. It is a statement of Disk BASIC.

## Syntax

```
LSET <string variable> = <string expression>
```

## Details

- **Left-justified, space-padded**: `LSET A$="HI"` on a 6-byte field makes
  it `HI    `.
- **A longer value is cut to fit, keeping its first characters**:
  `LSET B$="HELLO"` on a 2-character `B$` makes it `HE`.
- **It works on any string variable**, fielded or not, and on array
  elements. On a plain variable it overwrites the variable's current
  characters in place; `LSET A$="HI"` on `A$="XXXXX"` gives `HI   `, still
  five long.
- **The program itself does not change**: a string that is a constant in the program, as in `A$="HELLO"`, is copied to
  the string space first. That needs room for it there.
- **An empty or never-assigned target is left alone**: no error, and its
  length stays 0.
- **The value must be a string**, and so must the target.
- **On a machine without a disk ROM** `LSET` is `Illegal
  function call` (error 5), fielded variable or not.
- Not measured: `LSET A$=A$`, a target that is its own source.

### Errors

| situation | error |
|---|---|
| a numeric target (`LSET A=1`) | 13 `Type mismatch` |
| a numeric value (`LSET A$=5`) | 13 `Type mismatch` |
| no value after `=` (`LSET A$=`) | 24 `Missing operand` |
| no `=` at all (`LSET A$`) | 2 `Syntax error` |
| not a variable (`LSET 5="A"`) | 2 `Syntax error` |

## Example

```
10 OPEN "R.DAT" AS #1 LEN=6
20 FIELD #1,6 AS A$
30 LSET A$="HI":PRINT "[";A$;"]"
40 B$="AB":LSET B$="HELLO":PRINT B$
50 ON ERROR GOTO 80
60 LSET A=1
70 CLOSE:END
80 PRINT "Error";ERR:RESUME NEXT
RUN
[HI    ]
HE
Error 13
```

The CF-3300 and zerobas print the same ([screens](../../evidence/kwdoc_lset.out)).

## Differences from the reference

None known.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer

## In zerobas

A statement of the disk ROM: its row in the statement table ([basic/field.asm](../../basic/field.asm)) is the hook itself, with `Illegal function call` under it for a machine
without a disk ROM.

In the disk ROM `ms_lset` ([disk/kernel-console.asm](../../disk/kernel-console.asm)) reads the variable, the `=` and the value, and stores into the variable's own bytes. For
a `FIELD` variable those lie in the file's record.

The tests are `make diskbasic-acceptance lrvar-acceptance kwsweep nodisk-acceptance kwram`.
