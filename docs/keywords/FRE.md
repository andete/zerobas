<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `FRE` — how much memory is free

> **Compared with the real machines:** no difference known.

## Summary

`FRE` reports free memory, and there are two kinds. `FRE(0)` — any number in the parentheses — is the space left for
program lines, variables and arrays. `FRE("")` — any string — is the space left in the string pool, whose size `CLEAR`
sets.

## Syntax

```
FRE(<numeric expression>)
FRE(<string expression>)
```

Only the *type* of the argument matters.

## Details

- **The answer is a single-precision number** in both forms, so `A%=FRE(0)` rounds nothing but can be
  `Overflow` above 32767.
- **The numeric argument is ignored:** `FRE(0)`, `FRE(1)`, `FRE(-1)` and
  `FRE(255)` all give the same answer when asked at the same point.
- **The string argument's content is ignored too:** `FRE("")`, `FRE("ABCDE")`
  and `FRE(A$)` agree. `FRE("")` also tidies the string pool first, so space
  from strings no longer in use is counted as free.
- **The string pool is exactly what `CLEAR` asked for:** after `CLEAR 300`,
  `FRE("")` is 300; at start-up it is 200.
- **A string costs its characters to the string pool and only its variable
  entry to the other one.** `A$=STRING$(100,"A")` takes 100 from `FRE("")`.
- **What things cost, as `FRE(0)` sees it**:
  a numeric variable 11 bytes; `DIM A(n)` 8 bytes per element plus 8.
- **Read both values at the same point.** `FRE(0)` counts down to the stack,
  so `FRE(0)-FRE(0)` is not 0: what the expression still has open when `FRE`
  runs costs memory — 6 bytes for each open parenthesis, 10 for an enclosing
  function, 8 plus the left operand's size for a pending `+` or `*`, and so on
  — and the statement matters too (`PRINT FRE(0)` reads 4 more than
  `A=FRE(0)`). To measure what something costs, create the variables you will
  store the readings in first, and read both readings with the same statement
  shape, as the example does.
- **Errors:** `FRE`, `FRE()`, `FRE(0,1)` and `FRE("","")` are `Syntax error` (error 2).

## Example

```
10 CLEAR 300
20 PRINT FRE("")
30 A$=STRING$(50,"X")
40 PRINT FRE("")
50 A=0:B=0:A=FRE(0):DIM Z(9):B=FRE(0)
60 PRINT A-B
70 ON ERROR GOTO 100
80 PRINT FRE()
90 END
100 PRINT "Error";ERR:RESUME NEXT
RUN
 300
 250
 88
Error 2
```

`DIM Z(9)` is ten 8-byte elements plus an 8-byte header: 88.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_fre.out)).

## Differences from the reference

None known.

**A freshly started machine** has as much free memory as the original: `FRE(0)` is 28815 without a disk drive and 23430 with one
([measured](../../evidence/freemem_probe.out)). MSX2 machines with a drive differ a little among themselves (NMS 8250 23432, FS-A1WSX 23414); zerobas has 23430.

Not measured: a `FRE(0)` in the second or third argument of `MID$`, `INSTR` or `STRING$`, in a string comparison, in the `TO` or `STEP` part of `FOR`, or inside
a `DEF FN`.

## Related concepts

- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM
- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live
- [Variables](../concepts/variables.md) — names, types, arrays, and where they live

## In zerobas

`fn_fre` in [basic/expr.asm](../../basic/expr.asm) picks the form from the argument's type. For
`FRE(0)` it takes the end of the variables (`STREND`) from the stack pointer. For `FRE("")` `str_gc` in
[basic/strspace.asm](../../basic/strspace.asm) collects garbage first.

The tests are `make binfre-acceptance clearpool-acceptance kwsweep kwram frestack-acceptance`.
