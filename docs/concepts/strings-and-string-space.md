<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# Strings and string space — where string values live

> **Compared with the real machines:** the size of the string space, what each string costs, and when `Out of string
> space` and `String formula too complex` come agree. One edge of a single byte is
> listed [below](#differences-from-the-reference).

## Summary

MSX BASIC keeps the characters of strings in a separate area of memory, the
**string space**. Its size is set by `CLEAR n` — 200 bytes when the machine
starts — and `FRE("")` says how much of it is left. A string variable itself
is only a small entry that says how long the string is and where its
characters are; the characters may be in the string space, or, for a string
that came straight from the program (a literal or a `DATA` item), in the
program text itself, where they cost the string space nothing.

A string is at most 255 characters long. Joining strings past that is
`String too long` (error 15); running out of string space is
`Out of string space` (error 14); an expression that needs more than ten
unfinished string results at once is `String formula too complex` (error 16).

## How it works

### The descriptor

Every string value — a variable, an array element, an intermediate result —
is described by 3 bytes: the **length** (0 to 255), then the **address** of
its characters, low byte first. `VARPTR(A$)` returns the address of these 3
bytes, so `PEEK(VARPTR(A$))` is the length (see
[`VARPTR`](../keywords/VARPTR.md)). An empty string has length 0 and no
characters anywhere.

### What uses string space, and what does not

| statement (in a program) | string space used | why |
|---|---|---|
| `A$="HELLO"` | 0 | `A$` points at the characters in the program line |
| `READ A$` (from `DATA`) | 0 | the same: it points into the `DATA` line |
| `B$=A$`, when `A$` points into the program | 0 | the rule is *where the characters are*, not what was written |
| `B$=A$+"!"` | 6 | a computed string is always stored in the string space |
| `B$=A$`, when `A$` is in the string space | `LEN(A$)` | a copy: each variable owns its characters |
| `A$="HELLO"` typed **without** a line number | 5 | the typed line is not kept, so it is copied |
| `X=LEN(STRING$(100,"A"))` | 0 afterwards | an intermediate result is given back |
| `A$=FNA$("HELLO")`, with `DEF FNA$(X$)=X$` | 5 | what a `DEF FN` returns is copied ([measured](../../evidence/docfacts_probe.out)) |

The variable itself costs **6 bytes of `FRE(0)`**. The strings of an array use the same string space.

Writing into a string that points into the program with the `MID$` statement
first copies it into the string space, so the program line never changes (`LIST` shows the original on
both machines); with no room for the copy the `MID$` line is error 14.
Editing the program clears all variables, so nothing is left pointing at a
line that has gone.

### Size: `CLEAR n` and `FRE("")`

- `CLEAR n` makes the string space **exactly n bytes**; a bare `CLEAR`, `NEW`
  and `RUN` keep the last size, and moving the memory top (`CLEAR n,top`)
  does not change it. The space is carved out of the same
  memory as variables, so `FRE(0)` drops by exactly the difference: going from
  `CLEAR 200` to `CLEAR 1000` takes 800 bytes from `FRE(0)`.
- `FRE("")` (any string argument) first tidies the string space — see below —
  and then reports what is left. It reads `n` right after `CLEAR n`.
- A string that does not fit is `Out of string space` (error 14) and the
  failed allocation is undone: `FRE("")` afterwards reads what it read before.

### Garbage collection

Strings are stored from the top of the string space downwards. A string
variable's old characters stay behind, unused, when it gets a new value —
*garbage*. When a new string does not fit, every string still in use is moved
up against the top and the garbage disappears; only a string that still does
not fit is error 14. `FRE("")` compacts first, so it never counts garbage as
used. Nothing else a program sees depends on when compaction happens.

### Temporary strings

While an expression is evaluated, each unfinished string result —
`MID$(A$,1)` waiting for the `+` to its right, for example — holds a
*temporary descriptor*. Both machines have room for **10** of them: a nested
expression that needs 10 works, one that needs 11 is
`String formula too complex` (error 16). A temporary is given back as soon as
it is used up (by `LEN`, `ASC`, `VAL`, a `PRINT` item, a comparison, or the
`+` that consumed it), so a long *flat* chain such as
`PRINT MID$(A$,1);MID$(A$,1);…` with 11 or more items works on both.
While a `+` makes its result, both its operands still hold their characters: `A$=SPACE$(5)+SPACE$(5)` needs 20 bytes, not 10
([measured](../../probes/basic/answers/stringlimits.bas)).

On both machines the 10 descriptors sit at the published `TEMPST` (`$F67A`),
and the cursor `TEMPPT` (`$F678`) points at `$F67A` between statements.

### The 255-character limit

The length is one byte, so 255 is the maximum everywhere:

| you write | you get |
|---|---|
| a concatenation longer than 255 (`C$+C$` with `C$` 200 long), also when it would not fit | 15 `String too long` |
| `STRING$(256,"A")`, `SPACE$(256)`, `CHR$(256)` | 5 `Illegal function call` |
| `STRING$(255,"A")` in the 200-byte starting space | 14 `Out of string space` |

## Example

```
10 CLEAR 1000:A$="HELLO"
20 PRINT FRE("")
30 B$=A$+"!":PRINT FRE("")
40 C$=STRING$(200,"X"):PRINT FRE("")
50 ON ERROR GOTO 100
60 D$=C$+C$+C$
70 D$=SPACE$(250):E$=D$:F$=D$:G$=D$
80 PRINT FRE("");LEN(G$)
90 END
100 PRINT "Error";ERR:RESUME NEXT
RUN
 1000
 994
 794
Error 15
Error 14
 44  0
```

`A$` points into line 10 and costs nothing; `B$` costs 6 bytes, `C$` 200.
Line 60 would be 600 characters long. In line 70 `E$` and `F$` are 250-byte
copies of `D$`, and the copy for `G$` does not fit in the 44 bytes left.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_strings-and-string-space.out)).

## Differences from the reference

After `CLEAR n,address` one more byte fits on the VG-8020. `CLEAR 20,&HC000:A$=STRING$(21,"X")` works there and is `Out of string space` here
([measured](../../evidence/docfacts_probe.out)).

## In zerobas

Strings are made in [basic/strmake.asm](../../basic/strmake.asm), [basic/strjoin.asm](../../basic/strjoin.asm) and [basic/strstore.asm](../../basic/strstore.asm). The temporary
descriptors, and the test whether characters lie in the program text, are in [basic/str-engine.asm](../../basic/str-engine.asm).

Garbage is collected by [basic/strspace.asm](../../basic/strspace.asm). It looks through all strings for the highest one that has not moved, moves it up, and starts
again. It needs no extra memory, but with many strings it takes long, as on the VG-8020: with 400 strings 11.7 seconds, where the VG-8020 takes 15.3
([times](../../evidence/gcwalk_probe.out)). Interrupts stay on, so the clock, the keyboard and the music go on.

The tests are `make string-acceptance clearpool-acceptance binfre-acceptance readref-acceptance litref-acceptance strtop-acceptance concat3-acceptance gcdi-acceptance`.

## Related pages

- Keywords: [`CLEAR`](../keywords/CLEAR.md), [`FRE`](../keywords/FRE.md),
  [`VARPTR`](../keywords/VARPTR.md), [`READ`](../keywords/READ.md),
  [`DATA`](../keywords/DATA.md), [`MID$`](../keywords/MID$.md),
  [`STRING$`](../keywords/STRING$.md), [`SPACE$`](../keywords/SPACE$.md),
  [`LET`](../keywords/LET.md), [`FN`](../keywords/FN.md).
- Concepts: [memory-map.md](memory-map.md) (where the string space sits),
  [variables.md](variables.md), [program-text.md](program-text.md),
  [errors.md](errors.md).
- More keywords: [`ASC`](../keywords/ASC.md), [`CHR$`](../keywords/CHR$.md), [`LEN`](../keywords/LEN.md).
