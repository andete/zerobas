<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `VARPTR` — the memory address of a variable or a file channel

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`VARPTR(variable)` returns the address in memory where a variable's value is stored; `VARPTR(#n)` returns the address of
file channel n's control block. Programs use it to hand data to machine code or to `PEEK` at a value's bytes.

## Syntax

```
VARPTR(<variable or array element>)
VARPTR(#<channel number>)
```

## Details

- **A numeric variable or element:** the address of its value bytes. Array
  elements are 8 bytes apart for the default (double precision) type, so
  `VARPTR(Z(1))-VARPTR(Z(0))` is 8.
- **The type is 3 bytes in front of a simple variable's value**:
  `PEEK(VARPTR(A)-3)` is 2 for an integer, 3 for a string, 4 for a single and
  8 for a double, and the two characters of the name follow it
  ([variables](../concepts/variables.md#where-variables-live)).
- **A string:** the address of its 3-byte descriptor — length, then a
  pointer to the characters. `PEEK(VARPTR(S$(0)))` is the string's length.
- **The address is a snapshot.** Simple variables are stored before arrays,
  so creating a new simple variable moves every array up by the new entry's
  size (11 bytes for a numeric variable). Take an address, use it, and do not
  create variables in between.
- **An array element that does not exist yet is created** (the array is
  dimensioned to 10, as on any read); an out-of-range subscript is
  `Subscript out of range` (error 9), a negative one error 5.
- **A simple variable that does not exist is `Illegal function call`**
  (error 5): `VARPTR` never creates one.
- **`VARPTR(#n)`** is the channel's control block: 265 bytes per channel (a
  9-byte header and a 256-byte buffer), the mode at +0, the device at +4 and
  the buffer position at +6. A channel past `MAXFILES` is `Bad file number`
  (error 52); `#-1` or `#256` is error 5.
- **Errors:**

| you write | you get |
|---|---|
| `VARPTR(Q)` with `Q` never assigned | error 5, `Illegal function call` |
| `VARPTR(#3)` with `MAXFILES=2` | error 52, `Bad file number` |
| `VARPTR(#-1)`, `VARPTR(#256)` | error 5 |
| `VARPTR(#"A")` | error 13, `Type mismatch` |
| `VARPTR(5)`, `VARPTR()`, `VARPTR(A,B)`, `VARPTR`, `VARPTR(#)` | error 2, `Syntax error` |

## Example

```
10 MAXFILES=2
20 A=0:B=0:DIM Z(4)
30 A=VARPTR(Z(0)):Q=1
40 B=VARPTR(Z(0))
50 PRINT VARPTR(Z(1))-B;B-A
60 S$(0)="hi":PRINT PEEK(VARPTR(S$(0)))
70 PRINT VARPTR(#2)-VARPTR(#1)
80 ON ERROR GOTO 120
90 PRINT VARPTR(W)
100 PRINT VARPTR(#3)
110 END
120 PRINT "Error";ERR:RESUME NEXT
RUN
 8  11
 2
 265
Error 5
Error 52
```

Line 30 creates `Q`, which moves the array `Z` up by 11 bytes.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_varptr.out)).

## Differences from the reference

- **The position byte of a file being read does not move.** On the CF-3300 `PEEK(VARPTR(#n)+6)` counts along as a disk file is read; here it stays 0.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer
- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM
- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live
- [Variables](../concepts/variables.md) — names, types, arrays, and where they live

## In zerobas

`ev_f_varptr` in [basic/expr.asm](../../basic/expr.asm) for variables;
`varptr_chan` in the same file for `#n`, using the channel check the file
functions share.

The tests are `make array-acceptance lvfix-acceptance fcbhdr-acceptance fcb0-acceptance kwsweep kwram`.
