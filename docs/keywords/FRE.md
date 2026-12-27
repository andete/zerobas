<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `FRE` — how much memory is free

> **Status (2026-10-17):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. Since 2026-10-17
> `FRE(0)` also counts what the expression around it holds open, as the
> VG-8020 does (built; not yet confirmed on the machines). The amount of memory
> there is to count differs (below).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`FRE` reports free memory, and there are two kinds. `FRE(0)` — any number in
the parentheses — is the space left for program lines, variables and arrays.
`FRE("")` — any string — is the space left in the string pool, whose size
`CLEAR` sets. zerobas keeps the two pools apart as the Philips VG-8020 does and
charges each the same amounts for the same work.

## Syntax

```
FRE(<numeric expression>)
FRE(<string expression>)
```

Only the *type* of the argument matters.

## Details

- **The answer is a single-precision number** in both forms
  ([evidence/frestack_probe.out](../../evidence/frestack_probe.out)), so `A%=FRE(0)` rounds nothing but can be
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
- **What things cost, as `FRE(0)` sees it** (the same on both machines):
  a numeric variable 11 bytes; `DIM A(n)` 8 bytes per element plus 8.
- **Read both values at the same point.** `FRE(0)` counts down to the stack,
  so `FRE(0)-FRE(0)` is not 0: what the expression still has open when `FRE`
  runs costs memory — 6 bytes for each open parenthesis, 10 for an enclosing
  function, 8 plus the left operand's size for a pending `+` or `*`, and so on
  — and the statement matters too (`PRINT FRE(0)` reads 4 more than
  `A=FRE(0)`). To measure what something costs, create the variables you will
  store the readings in first, and read both readings with the same statement
  shape, as the example does.
- **Errors:** `FRE`, `FRE()`, `FRE(0,1)` and `FRE("","")` are `Syntax error`
  (error 2) — the only error either form raises, on both machines.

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

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_fre.out`](../../evidence/kwdoc_fre.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known in how `FRE` counts, in the expression shapes that were measured
(below). Not measured yet, so zerobas follows the same rule as a best guess: a
`FRE(0)` in the second or third argument of `MID$`, `INSTR` or `STRING$`, in a
string comparison or in the `TO` / `STEP` part of `FOR`, and in any statement
other than `LET`, `PRINT`, `IF` and `FOR`. A `FRE(0)` inside a `DEF FN`
definition reads the calling statement's own amount and the call's, without
what else the call site holds open. In an `FN` call's arguments it was
measured (D-FNRAM): 27 bytes for the call, and 12 for each argument already
read, on both references and here.

**A freshly started machine** reports what the references do: `FRE(0)` is 28815 without a disk, as on the VG-8020, and 23430 with one, as on
the CF-3300 ([`freemem_probe.out`](../../evidence/freemem_probe.out)). On MSX2 and up the references with a drive differ by a few bytes among themselves
(NMS 8250 23432, FS-A1WSX 23414); zerobas has 23430 on each.

## What we found, and how

- **`FRE` did not exist** (added 2026-07-27). `FRE(0)` was read as an element
  of an array named `FRE` and answered 0; `FRE("")` was `Type mismatch`. The
  measurement that preceded it found the two pools, the dummy argument, and
  that a naive `FRE(0)=FRE(1)` test answers "false" for a reason that has
  nothing to do with the argument
  ([binfre-vg8020-characterization.md](../binfre-vg8020-characterization.md)).
- **There was only one pool** (fixed 2026-07-29, D-CLP). `CLEAR`'s
  string-space argument was accepted and thrown away; `FRE("")` reported all
  free memory and a string's characters were charged to `FRE(0)` as well.
  Since then `CLEAR n` sets the string pool to exactly n
  ([spec-basic-clearpool.md](../spec-basic-clearpool.md)).
- **8 KB of memory was reserved for nothing** (found and fixed 2026-09-01,
  D-FREGAP / D-RECLAIM). Asked what a start-up `Bytes free` line would say,
  the accounting showed an 8192-byte area kept free by convention, holding two
  bytes. Joost ruled *"BASIC and DOS never co-exist"*, which made that area
  free for BASIC; `FRE(0)` rose by 8192 at no ROM cost
  ([spec-fre-gap.md](../spec-fre-gap.md), [spec-reclaim.md](../spec-reclaim.md)).

- **`FRE(0)` read the same in every expression** (built 2026-10-17,
  D-FREPLUS14). The VG-8020's `FRE(0)` counts down to its live stack, so it
  reads less inside parentheses, under a pending operator or inside a
  function; zerobas's read the same everywhere, and 18 bytes more than the
  VG-8020's at the top of an assignment. Measured shape by shape on the
  VG-8020 (44 shapes: [`freshape_run3.out`](../../evidence/freshape_run3.out),
  from [`freshape_probe.py`](../../evidence/freshape_probe.py)), the costs
  add up over what is still open; a pending operator keeps its left operand
  at its own size (integer 2, single 4, double 8 bytes). Joost ruled that
  `FRE(0)` must match the reference in every shape. Since 2026-12-25 the
  evaluator keeps on the stack exactly what the references' keeps, and
  `FRE(0)` reads the stack pointer
  ([spec-basic-frelive.md](../spec-basic-frelive.md)).
- **An assignment to a new variable read the variable's size too much**
  (fixed 2026-10-19, D-LETNEWFIRST). With D-FREPLUS14 in place, `X=FRE(0)`
  still read 11 bytes more than the VG-8020 when `X` did not exist yet, and
  exactly the same when it did
  ([`freabs_run.out`](../../evidence/freabs_run.out)): the reference creates
  the target of `LET` and `FOR` before it evaluates the right-hand side, and
  zerobas created it afterwards. Measured per type (double 11, `%` 5, `!` 7,
  `$` 6, a `FOR` variable 11; an array element 0:
  [`letnew_run.out`](../../evidence/letnew_run.out)); zerobas now creates
  first, as [`LET`](LET.md) records.

## Where it lives

`fn_fre` in [basic/expr.asm](../../basic/expr.asm) picks the form from the argument's type. For
`FRE(0)` it takes the end of the variables (`STREND`) from the stack pointer: the evaluator and
the statements hold on the stack what the references' do. For `FRE("")` `str_gc` in
[basic/strspace.asm](../../basic/strspace.asm) collects garbage first.

## Related concepts

- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM
- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live
- [Variables](../concepts/variables.md) — names, types, arrays, and where they live

## Tests that cover it

- `make binfre-acceptance` — the two forms, the dummy argument, the allocation
  costs read at equal depth, and the errors.
- `make clearpool-acceptance` — `CLEAR`'s string pool and `FRE("")`.
- `make kwsweep` — the everyday row, a `DIM` cost row, a string cost row and
  the error rows for both forms.
- `make kwram` — the RAM-usage comparison.
- `make frestack-acceptance` — the stack in use at `FRE(0)` in 138
  expressions and statements, against the VG-8020's.
