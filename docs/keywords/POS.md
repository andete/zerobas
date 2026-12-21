<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `POS` — the column the cursor is in

> **Status (2026-10-09):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. One recorded
> difference: a string as the dummy argument (below).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`POS(0)` is the column BASIC will print at next, counted from 0 at the left
edge of the text area. The argument is a dummy: it must be there, and its value is
ignored. [`CSRLIN`](CSRLIN.md) gives the row; [`LPOS`](LPOS.md) is the same
thing for the printer. zerobas behaves like the Philips VG-8020 in every case
we have measured except one: a string as the dummy argument.

## Syntax

```
POS(<dummy>)
```

The parentheses and one argument are required.

## Details

- **0-based.** At the start of a line `POS(0)` is 0; after `PRINT "ABC";` it
  is 3.
- **The argument is ignored.** `POS(1)`, `POS(99)`, `POS(-1)` and `POS(1+1)`
  all give the same answer as `POS(0)`. There is no range check, so a
  negative or large value is not an error.
- **Inside a `PRINT` it is read when it is reached.** In
  `PRINT "AB";"[";POS(0)` it is 3, because `AB[` has already been printed by
  then.
- **It follows `LOCATE`.** After `LOCATE 9,3` it is 9.
- **`CLS` and `SCREEN` do not reset it.** They put the cursor in the top left
  corner, but `POS(0)` still gives the column the last `PRINT` left: after
  `LOCATE 10,5:PRINT "AB";:CLS`, `POS(0)` is 12 and `CSRLIN` 0. `WIDTH` does
  reset it to 0. It is also why the `Ok` that follows such a program comes on
  the second row, after an empty one.
- **Errors**, the same on both machines:

| you write | you get |
|---|---|
| `POS` without parentheses | error 2, `Syntax error` |
| `POS()`, `POS(1,2)` | error 2, `Syntax error` |
| `POS("A")` | **VG-8020: accepted.** zerobas: error 13 — see *Differences* |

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
Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_pos.out`](../../evidence/kwdoc_pos.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

The other rung not yet proven is **RAM usage**: `POS` moves free memory the
same way on both machines, but the set of documented work-area cells each one
writes is not the same.

## What we found, and how

- **The dummy may be a string** (fixed 2026-11-04, D-POSDUMMY). The argument is
  evaluated -- an error inside it still raises, so `POS(1/0)` is `Division by
  zero` and `POS(CHR$(300))` is `Illegal function call` -- but its type is not
  checked: on the VG-8020 `POS("A")`, `POS(A$)` and `POS(""+"")` print the
  column like `POS(0)`. zerobas said `Type mismatch` for every string form,
  because the argument went through the numeric parse the other functions of
  its group use. It now reads a string first and falls back to a number, the
  way `FRE` does.

- **`POS(0)` read the screen cursor, so `CLS` and `SCREEN` reset it** (fixed
  2026-10-30, D-POSTTY). The VG-8020 reads BASIC's print column instead, which
  they leave alone; so after a game drew in `SCREEN 1` and switched back to
  `SCREEN 0`, its `Ok` came one row lower than zerobas's. Found by a
  game-contest-style program written for the program ladder
  ([measured](../../evidence/screencsr_measure.out)).
- **`POS` used to be silently wrong** (fixed 2026-07-27, the cursor slice
  [spec-basic-cursor-cluster.md](../spec-basic-cursor-cluster.md)). Without its
  own keyword, `POS(0)` was read as element 0 of an array called `POS`, which
  is 0, with no error. The rules above were measured on the VG-8020 first
  ([cursor-vg8020-characterization.md](../cursor-vg8020-characterization.md)),
  including the four argument values that showed the argument is ignored
  rather than a selector.
- **The test does not use `POS` to check its neighbours.** The cursor
  measurements find where a marker landed on the screen grid instead of asking
  `POS`, so a wrong `TAB(` and a wrong `POS` cannot cancel out and look right.
- **A string dummy argument is checked here and not there** (found
  2026-09-27, D-POSDUMMY, still open).

## Where it lives

`ev_ff_pos` in [basic/expr.asm](../../basic/expr.asm). It reads BASIC's own
print column, the published `TTYPOS` cell (`&HF661`), which the screen output
keeps up to date and `LOCATE` and `WIDTH` set. `POS` is in the
one-argument function table in [basic/island-0160.asm](../../basic/island-0160.asm)
and deliberately left out of the range-check chain.

## Tests that cover it

- `make posdummy-acceptance` — a string dummy (`POS("A")`, `POS(A$)`,
  `LPOS("A")`), an error inside the argument, and `POS(-1)`, against the VG-8020.
- `make postty-acceptance` — `POS(0)` after `CLS`, `SCREEN` and `WIDTH`
  (D-POSTTY).
- `make cursor-acceptance` — the column at line start, after text, with the
  four dummy values, and without parentheses.
- `make kwsweep` — the everyday row (text first, so the answer is a known
  column other than 0) and the error rows for {2}.
- `make kwram` — the RAM-usage comparison.
