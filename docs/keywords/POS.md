<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `POS` — the column the cursor is in

> **Compared with the real machines:** no difference known.

## Summary

`POS(0)` is the column BASIC will print at next, counted from 0 at the left edge of the text area. The argument is a
dummy: it must be there, and its value is ignored. [`CSRLIN`](CSRLIN.md) gives the row; [`LPOS`](LPOS.md) is the same
thing for the printer.

## Syntax

```
POS(<dummy>)
```

The parentheses and one argument are required.

## Details

- **0-based.** At the start of a line `POS(0)` is 0; after `PRINT "ABC";` it
  is 3.
- **The argument is ignored.** `POS(1)`, `POS(99)`, `POS(-1)` and `POS(1+1)`
  all give the same answer as `POS(0)`, and so does `POS("A")`. Only an error inside it counts: `POS(1/0)` is `Division by zero`.
- **Inside a `PRINT` it is read when it is reached.** In
  `PRINT "AB";"[";POS(0)` it is 3, because `AB[` has already been printed by
  then.
- **It follows `LOCATE`.** After `LOCATE 9,3` it is 9.
- **`CLS` and `SCREEN` do not reset it.** They put the cursor in the top left
  corner, but `POS(0)` still gives the column the last `PRINT` left: after
  `LOCATE 10,5:PRINT "AB";:CLS`, `POS(0)` is 12 and `CSRLIN` 0. `WIDTH` does
  reset it to 0. It is also why the `Ok` that follows such a program comes on
  the second row, after an empty one.
- **Errors:**

| you write | you get |
|---|---|
| `POS` without parentheses | error 2, `Syntax error` |
| `POS()`, `POS(1,2)` | error 2, `Syntax error` |

## Example

```
10 PRINT "ABC";:P=POS(0):PRINT
20 PRINT "Column after ABC:";P
30 PRINT TAB(10);:PRINT POS(0)
40 PRINT POS(-1);POS(99)
50 ON ERROR GOTO 80
60 PRINT POS()
70 END
80 PRINT "Error";ERR:RESUME NEXT
RUN
ABC
Column after ABC: 3
           10
 0  3
Error 2
```

In line 30 the number is printed from column 10, so it shows as ` 10` after
ten blanks. In line 40 the dummy arguments make no difference: the first
`POS` is read at column 0, the second after the first number (` 0 `) has been
printed, at column 3.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_pos.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## In zerobas

`fn_pos` in [basic/expr.asm](../../basic/expr.asm). It reads BASIC's own
print column, the published `TTYPOS` cell (`&HF661`), which the screen output
keeps up to date and `LOCATE` and `WIDTH` set. The argument may be of any type and value: only an error inside it counts.

The tests are `make posdummy-acceptance postty-acceptance cursor-acceptance kwsweep kwram`.
