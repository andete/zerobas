<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `MID$` — characters from the middle of a string, or overwrite them

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`MID$` is two things with one name. As a **function**, `MID$(a$,p,n)` returns `n` characters of `a$` starting at
position `p` (counting from 1), and `MID$(a$,p)` returns everything from `p` to the end. As a **statement**,
`MID$(A$,p,n)=b$` overwrites characters of the variable `A$` in place, without changing its length.

## Syntax

```
MID$(<string expression>,<position>[,<count>])          function
MID$(<string variable>,<position>[,<count>])=<string>    statement
```

## Details

### The function

- **Positions count from 1.** `MID$("ABCDEF",2,3)` is `"BCD"`.
- **Without a count, it runs to the end**: `MID$("hello",3)` is `"llo"`.
- **Asking for more than is there is fine**: the result just stops at the end.
  A position past the end gives `""`.
- **The position must be 1 to 255** — it starts at 1, as `INSTR`'s start does, so `MID$(a$,0)` is an error while `MID$(a$,255)` is not.
- **The count must be 0 to 255.**
- Each number is truncated toward zero and then checked in two steps: outside
  −32768 to 32767 → `Overflow` (error 6); otherwise out of range →
  `Illegal function call` (error 5). So −32768.5 and 32767.9 are error 5, and
  −32769 is error 6, for the position and for the count.
- **Arguments are checked left to right**, each completely before the next is
  even evaluated: `MID$(a$,70000,-1)` is error 6 (the position fails first),
  `MID$(a$,0,32768)` is error 5, and `MID$(a$,0,"A")` and `MID$(a$,0,1/0)` are
  5 too. A number as the string is 13 before anything else (`MID$(5,1/0)` is
  13).
- **Each number is checked as soon as it is read**, before the rest of the
  call: `MID$(a$,0,1,1)` and `MID$(a$,2,256,1)` are error 5, not 2.
- **A missing, empty or extra argument** (`MID$(a$)`, `MID$(a$,,1)`,
  `MID$(a$,1,)`, `MID$()`, `MID$(a$,1,1,1)`) is `Syntax error` (error 2).
- **Spaces are allowed** before and after the parenthesis and before and after
  the commas: `MID$ (a$,2,2)`, `MID$( a$ ,2 ,2 )` and `MID$(a$, 2, 2)` all
  give characters 2-3.
- **The string is any string expression**, and the result an ordinary string:
  a literal, a concatenation, an array element or another `MID$`
  (`MID$(MID$(a$,2),2,2)` is characters 3-4) as the source; the result can be
  concatenated, compared, passed to another function or stored in an array
  element, and `A$=MID$(A$,2)` slices the old value.

### The statement

- **The length of `A$` never changes.** The number of characters replaced is
  the smallest of: the count (if given), the length of `b$`, and the room left
  in `A$` from position `p`. Characters outside that span are untouched.
  `A$="HELLO":MID$(A$,4)="WXYZ"` makes `"HELWX"`.
- **`p` must be 1 to 255 and no more than `LEN(A$)`**; a position past the end
  of `A$` is error 5. The count must be 0 to 255. With a count of 0 nothing
  happens and `p` may be past the end: `MID$(A$,200,0)="X"` is no error.
- **The target can be an array element**: `MID$(A$(1),1,2)="XY"` works.
- **A string that stands in the program is copied before it is changed**, so `A$="HELLO"` and a `DATA` line are left as they were; `B$=A$` before it keeps the old text too ([measured](../../probes/basic/answers/edges4.bas)).
- **A space before the `=`** is allowed, and so are spaces around the arguments; but the
  `(` must stand right behind the word: `MID$ (A$,2)="X"` is a `Syntax error`.

- **The characters are moved one by one, from the left.** With `A$` on both sides, `MID$(A$,2)=A$` makes `HHHHH` of `HELLO`.
  The place of the text in memory makes no difference to that.
- **Order of the checks**: a position of 0 and a count above 255 are found before the right side is worked out, a position past the end of the text after it:
  `MID$(A$,1,256)=5` is error 5, `MID$(A$,9)=5` is error 13. With a count of 0 the right side still has to be a string ([measured](../../probes/basic/answers/stringlimits.bas)).
  What stands behind the value gives its error after the change. `LET` in front is `Syntax error` ([measured](../../probes/basic/answers/small_words.bas)).

### Errors

| situation | error |
|---|---|
| truncated position 0, negative, or 256 and up; truncated count negative or 256 and up | 5 `Illegal function call` |
| statement: position past the end of `A$` (`A$="AB":MID$(A$,3)="X"`), unless the count is 0 | 5 `Illegal function call` |
| a number outside −32768 to 32767 (`MID$(a$,70000,1)`) | 6 `Overflow` |
| a number where a string belongs, or a string where a number belongs | 13 `Type mismatch` |
| statement: the target is a numeric variable (`MID$(A,1,1)="X"`) | 13 `Type mismatch` |
| statement: a number on the right (`MID$(A$,1)=5`) | 13 `Type mismatch` |
| statement: nothing after `=` (`MID$(A$,2)=`) | 24 `Missing operand` |
| a missing or empty argument (`MID$(a$)`, `MID$(a$,,1)`, `MID$(a$,1,)`, `MID$()`) | 2 `Syntax error` |
| statement: a missing argument (`MID$(A$)="X"`), or no `=` | 2 `Syntax error` |
| an extra argument (`MID$(a$,1,1,1)`) | 2 `Syntax error` |
| statement: a target that is not a variable (`MID$(5,1)="X"`) | 2 `Syntax error` |

## Example

```
10 A$="ABCDEF"
20 PRINT MID$(A$,2,3);" ";MID$(A$,4)
30 PRINT LEN(MID$(A$,9))
40 MID$(A$,2,3)="XYZ":PRINT A$
50 MID$(A$,5)="12345":PRINT A$
60 ON ERROR GOTO 90
70 PRINT MID$(A$,0)
75 MID$(A$,7)="X"
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
BCD DEF
 0
AXYZEF
AXYZ12
Error 5
Error 5
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_mid_s.out)).

## Differences from the reference

None known.

## On MSX2, MSX2+ and turbo R

The same: 15 short programs give the VG-8020's answers on the NMS 8250, FS-A1WSX and FS-A1GT too ([results](../../evidence/genlist_probe.out)).
The longer lists of cases on this page were measured on MSX1 only.

## Related concepts

- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live

## In zerobas

- The function: `str_fn_mid` in
  [basic/island-font.asm](../../basic/island-font.asm), sharing its end
  (`str_cut`) with `LEFT$` and `RIGHT$`. The position and the count are
  checked by `get_byte_arg` in
  [basic/interp.asm](../../basic/interp.asm).
- The statement: `ex_mid_stmt` in
  [basic/str-engine.asm](../../basic/str-engine.asm) reads the target and the
  numbers; `mid_own` copies a `READ` string out first, and then
  the bytes are written.

The tests are `make str-domain-acceptance string-acceptance readref-acceptance kwsweep statesweep-acceptance missing-acceptance argspace-acceptance`.

## Not measured

- A `READ` string as the source.
- Errors 14 (`Out of string space`) and 15 (`String too long`) from the string argument or the result.

## How it was measured

> **Spec:** DRAFT 1 (2026-11-23)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/mid_s_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/mid_s_rules.py --write` -->

**14 rules; 14 hold on the reference. Of the 8273 recorded outputs (each case's error, the result's length, first and last byte and two checksums, the source's length and sum (and, in the MX and FY groups, its position-weighted sum)): 8273 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. MID$(a$, P [, M]) -- the function

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-MID-SLICE** The position P and the count M are truncated toward zero. With P from 1 to 255 and M from 0 to 255 the result is the M characters of a$ from position P (counting from 1), or the rest of a$ when fewer are left; a position past the end gives "". | 397 | ✓ | ✓ |
| **R-MID-REST** Without a count, MID$(a$,P) is everything from position P to the end ("" past the end). | 37 | ✓ | ✓ |
| **R-MID-POS** The position is checked first, completely: truncated, below -32768 or above 32767 is error 6, otherwise outside 1 to 255 is error 5, whatever the count is (MID$(S$,0,32768) is 5, MID$(S$,70000,-1) is 6). Truncation comes before the overflow test: -32768.5 and 32767.9 are 5, as are -32768 and 32767; -32769 is 6. Position 0 is an error; position 255 is not, at any length. | 438 | ✓ | ✓ |
| **R-MID-COUNT** With a valid position, the count is checked as LEFT$'s: truncated first, error 6 below -32768 or above 32767, else error 5 outside 0 to 255 (-32768.5 and -32768 are 5, -32769 is 6; 32767 and 32767.9 are 5, 32768 is 6). Nothing is assigned on an error. | 117 | ✓ | ✓ |
| **R-MID-SRC** The source string is left as it was, in every case, error or not (unless the result is assigned to the source itself: R-MID-ALIAS). | 1019 | ✓ | ✓ |
| **R-MID-TYPE** A number as the string, or a string as the position or the count, is error 13 -- the string's type is checked before the position is even evaluated (MID$(5,0) and MID$(5,1/0) are 13). | 5 | ✓ | ✓ |
| **R-MID-ORDER** The position is checked before the count is even evaluated: a bad position wins over a count of the wrong type and over a count that fails to compute (MID$(S$,0,"A") and MID$(S$,0,1/0) are 5; MID$(S$,70000,"A"), MID$(S$,-32769,"A") and MID$(S$,-32769,1/0) are 6). | 5 | ✓ | ✓ |
| **R-MID-OWNERR** A position or count that fails to compute raises its own error (1/0: error 11). | 2 | ✓ | ✓ |
| **R-MID-SYNTAX** No position, an empty position or count (MID$(S$,,1), MID$(S$,1,)), no argument at all, or a fourth argument is error 2 (Syntax error) -- an empty argument is not 24 (Missing operand). | 5 | ✓ | ✓ |
| **R-MID-EARLY** Each number is range-checked as soon as it is read, before the rest of the call is parsed: MID$(S$,0,1,1) and MID$(S$,2,256,1) are error 5, not 2. | 2 | ✓ | ✓ |
| **R-MID-FORMS** Spaces before the parenthesis, around the arguments and after the commas are allowed (MID$ (S$,2,2) and MID$(S$, 2, 2) are characters 2-3), and the string may be an expression (MID$(S$+S$,4,4) is characters 4-7 of the ten). | 4 | ✓ | ✓ |
| **R-MID-EXPR** MID$ works on its string argument's value: a literal (MID$("ABCDEF",2,3) is "BCD"), an array element, and MID$ nested in itself, the inner result being the outer source (MID$(MID$(S$,2),2,2) is characters 3-4). | 3 | ✓ | ✓ |
| **R-MID-USE** The result is an ordinary string value, used without being assigned -- concatenated (MID$(S$,2,2)+"X"), compared (MID$(S$,2,2)=CHR$(2)+CHR$(3) is true), the argument of another function (STRING$(2,MID$(S$,3,1)) is two CHR$(3)) -- or assigned to an array element, it is the same characters. | 4 | ✓ | ✓ |
| **R-MID-ALIAS** Assigned to its own source (S$=MID$(S$,2), S$=MID$(S$,2,2)), the result is taken from the OLD value, and S$ then holds exactly the result. | 2 | ✓ | ✓ |

<!-- RULES END -->

### The runs

One probe, [`probes/basic/spec/kslice.py`](../../probes/basic/spec/kslice.py), typed on both
machines; run file [`evidence/KSL_run1.out`](../../evidence/KSL_run1.out) (2026-11-23; zerobas's side on that
day's build). Each case's result is read through `VARPTR` and `PEEK`, never through a string function: its length,
first and last byte, the sum of its bytes and the sum of (position x byte), plus the source string after the call.
Before every case the result variable holds `CHR$(250)`, so an error, which assigns nothing, cannot read as a
result.
- **[KS MID L*l* P*p* M*m*]**: `R$=MID$(S$,P,M)`, or `R$=MID$(S$,P)` where *m* is `-`, with `S$` = `CHR$(1)` ...
  `CHR$(`*l*`)` (every byte its own position), *l* in 0, 1, 5, 255; `P` and `M` double variables, *p* in -1, 0,
  .9, 1, 1.9, 2, 3, 5, 6, 254, 255, 255.9, 256, 32768, 70000 and *m* in -1, -.9, 0, .9, 1, 2, 3, 4, 5, 254, 255,
  255.9, 256, 32768.
- **[KS FX *i*]**: a fixed expression, `S$` = `CHR$(1)` ... `CHR$(5)`; the list, with what each one separates, is
  `FX` in the probe.
- **[KS MX L5 P*p* M*m*]** (goldfish pass 1, 2026-11-24): as KS MID at *l* = 5, at the 16-bit edges: *p* in
  -70000, -32769, -32768.5, -32768, -32767, 32767, 32767.9, 2 and *m* in `-`, 2, -1E10, -70000, -32769, -32768.5,
  -32768, -32767, 32767, 32767.9, 70000 (the position's edges with every count, the count's edges with P = 2).
- **[KS FY *i*]** (goldfish pass 1): a fixed statement, `S$` rebuilt as `CHR$(1)` ... `CHR$(5)` before each, the
  list `FY` in the probe: a space after each comma, empty operands, a bad number before an extra argument,
  `MID$(5,1/0)`, `MID$(S$,-32769,"A")` and `MID$(S$,-32769,1/0)`, nesting, a literal source, the result as a
  temporary, in an array element and assigned to its own source.
- The MX and FY records also hold `S$`'s position-weighted sum, so a source changed without changing its length
  and sum is seen in the case itself. The rival rules these cases separate are run by
  [`kslice_controls.py`](../../probes/basic/spec/kslice_controls.py): each is FALSE on some reference case.
