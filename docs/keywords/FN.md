<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `FN` and `DEF FN` — one-line functions of your own

> **Status (2026-11-04):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. One recorded difference:
> an argument that reads the caller's own parameter after it was rebound
> (below). An array-element parameter agrees since 2026-11-04. Since 2026-10-27 a parameter list that is
> not a list of names is `Syntax error` at the `DEF`, as on the VG-8020.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`DEF FNA(X)=X*X+1` defines a function named `FNA` with a parameter `X`;
`FNA(3)` then calls it. The result's type comes from the name, like a
variable's: `FNA$` returns a string, `FNA%` an integer. zerobas follows the
Philips VG-8020 (and the National CF-3300, which agrees on every case) in when
the definition is checked, how parameters are bound, and which error wins.

## Syntax

```
DEF FN<name>[(<parameter>[,<parameter>…])]=<expression>
FN<name>[(<argument>[,<argument>…])]
```

Up to nine parameters. A function with none is called without parentheses.

## Details

- **A parameter is private to the function's own body.** `X=5:DEF FNA(X)=…`
  leaves the program's `X` at 5 during and after the call, even if the call
  fails. Other variables are read normally: with `Y=3`, `DEF FNA(X)=X+Y`
  sees 3.
- **`DEF FN` creates its parameters as ordinary variables**, at 0, when the
  statement runs, unless they already exist: after `DEF FNA(X,Y)=X+Y` the
  program has an `X` and a `Y`, typed by their suffix or `DEFINT` and friends,
  even if `FNA` is never called. The call itself still never touches them.
- **Arguments are worked out in the caller's scope**, before the body runs:
  `X=5:FNA(X+1)` passes 6.
- **`DEF FN` does not look at the body** until the function is called, so
  `DEF FNA(X)=X+*2` is accepted until the first call. What it does check:
  the name must start with a letter (`DEF FN1(X)` is a syntax error at the
  `DEF`), and each parameter must be a name, or `Syntax error` at the `DEF`.
  A parameter written as an array element (`C(1)`) is looked up there like
  any other element — dimensioning the array, with its subscript errors —
  and the function then cannot be called (`Syntax error`).
- **The definition is made when the `DEF FN` statement runs**, not when the
  line is typed. `CLEAR` erases it, like a variable.
- **`FNA` and the variable `A` are different things** and can both exist.
- **`DEF FN` only works inside a program.** Typed at the prompt it is
  `Illegal direct` (error 12). `DEF USR` is not restricted.
- **Calls nest:** a body may call another function, and an argument may
  itself be a call; `FNA(FNA(…FNA(1)…))` answers the VG-8020's values at
  depths up to 24, the deepest measured here.
- **Errors, in the order they are checked** — an unknown name wins over
  everything else:

| situation | error |
|---|---|
| no such function (`FNZ(1)`), or it was erased by `CLEAR` | 18 `Undefined user function` |
| wrong number of arguments (`FNA(1,2)`, `FNA` with no list) | 2 `Syntax error` |
| more than nine parameters | 5 `Illegal function call`, at the call |
| a string for a numeric parameter (`FNA("A")`) | 13 `Type mismatch` |
| a string function used as a number (`A=FNA$(1)`) | 13 `Type mismatch` |
| `DEF FN1(X)`, `DEF FN(X` — no letter after `FN` | 2 `Syntax error`, at the `DEF` |
| `DEF FN…` typed at the prompt | 12 `Illegal direct` |

The error sets for the call are {2, 13, 18} for a numeric function and
{13, 18} for a string one, the same on both machines.

## Example

```
10 Y=3:DEF FNA(X)=X*X+Y
20 DEF FNB$(S$)=S$+"!"
30 X=5:PRINT FNA(2);X
40 PRINT FNB$("HI")
50 ON ERROR GOTO 90
60 PRINT FNA("A")
70 PRINT FNZ(1)
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 7  5
HI!
Error 13
Error 18
```

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_fn.out`](../../evidence/kwdoc_fn.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known in what a call returns.

The formals lie where the references have them, in the work area's `PARM1`
at `$F6E8`: `VARPTR` of a first formal gives the same address on both
([fncall_probe.out](../../evidence/fncall_probe.out)).

The rung not yet proven is **RAM usage**. The free memory now agrees: defining
and calling a numeric function in the sweep's row costs 22 bytes of `FRE(0)` on
both machines, a string function 12 (it was 11 and 6 here before D-DEFFNVAR,
[before](../../evidence/rdrndfix_kwram.out),
[after](../../evidence/deffnvar_kwram.out)); the work-area cells each side
writes still differ, as they do for every keyword. A call itself costs what it
costs on both references (D-FNRAM, 2026-11-07): `FRE(0)` read as the function's
body is 25 bytes below the free memory before the call, whatever the number and
type of the arguments, and each level of one function calling another 36 more;
read as the call's last argument it is 27 bytes below, plus 12 for every
argument already evaluated
([`fnram_run.out`](../../evidence/fnram_run.out),
[`fnram_peak.out`](../../evidence/fnram_peak.out),
[after](../../evidence/fnram_after2.out)).

## What we found, and how

- **A call cost a byte less, and its arguments nothing, in `FRE(0)`** (fixed
  2026-11-07, D-FNRAM). Joost asked whether zerobas matches the reference's RAM
  here, so it was measured on the VG-8020 and the CF-3300 (they agree): a call
  is 25 bytes below the free memory before it, zerobas's 24; and while the
  arguments are being evaluated each one already read costs 12 bytes there,
  nothing here. zerobas's call now keeps a 14-byte record, as the reference
  does, and its `FRE(0)` counts the arguments a call is holding
  ([`fnram_after2.out`](../../evidence/fnram_after2.out),
  [`fnram_gate.out`](../../evidence/fnram_gate.out)).
- **An argument that reads a parameter of the function making the call saw
  the wrong value** (fixed 2026-11-07, D-FNALIAS, measured 2026-08-27,
  [spec-deffn-alias.md](../spec-deffn-alias.md)). Both references evaluate
  every argument in the caller's scope:
  `DEF FNA(P,Q)=P*100+Q : P=3 : FNA(5,P)` is 503 there and was 505 here, and
  `DEF FNB(X)=FNA(9,X)` with `DEF FNA(X,Q)=X*100+Q` gives `FNB(3)` = 903 there
  and was 909 here -- zerobas bound the first parameter before reading the
  second argument. It now reads every argument before binding any.

- **A parameter written like an array element was left for the call**
  (fixed 2026-11-04, D-DEFFNARY). On both references `DEF FNA(C(1))=…` is an
  ordinary reference to an element of `C` at the `DEF`: it dimensions `C`, so a
  later `DIM C(5)` is `Redimensioned array`; `C(11)` is `Subscript out of
  range` and `C(1/0)` `Division by zero`, at the `DEF` line. Calling such a
  function is still `Syntax error`. zerobas skipped the parameter until the
  call; it now resolves it as `LET` does
  ([`deffnary_run.out`](../../evidence/deffnary_run.out),
  [`deffnary_gate.out`](../../evidence/deffnary_gate.out)).

- **A parameter list that was not a list of names was accepted** (fixed
  2026-10-27, D-DEFFNPARAM, found 2026-09-27 by the every-error sweep). On the
  VG-8020 `DEF FNA(5)=1`, `DEF FNA()=1`, `DEF FNA(X,5)=1`, `DEF FNA(,X)=1`,
  `DEF FNA(X,)=1`, `DEF FNA(X+1)=1` and `DEF FNA(X=1` are all `Syntax error`
  at the `DEF`. `DEF FNA(X Y)=1` is one parameter, `XY`, and nothing after the
  closing parenthesis is checked until the call (`DEF FNA(X))=1` and
  `DEF FNA(X)1` pass)
  ([`deffnparam_run.out`](../../evidence/deffnparam_run.out), from
  [`deffnparam_probe.py`](../../evidence/deffnparam_probe.py)). zerobas
  accepted all of them; it now checks the list and only the list.
- **The parameters were missing from the variable table** (fixed 2026-10-23,
  D-DEFFNVAR, found while chasing a tape game). Our own program printed the
  first bytes of the variable table after a `DEF FN`: the VG-8020 holds the
  function's entry, then one entry per new parameter, then the next variable;
  zerobas held only the function's entry, so every later variable sat 5 or more
  bytes lower and `FRE(0)` read more free memory
  ([`deffnvar_cases.out`](../../evidence/deffnvar_cases.out),
  [after](../../evidence/deffnvar_after.out)).
- **`DEF FN` was the last missing MSX1 keyword** (shipped 2026-08-23,
  D-DEFFNLAND). It was measured first — 82 cases on both references — and the
  measurement overturned the obvious design: the parameter is not saved in and
  restored from the program's variable; it lives in a separate shadow that
  only the function's body sees
  ([deffn-design-2026-08-22.md](../deffn-design-2026-08-22.md)).
- **A string parameter could be lost in a garbage collection** (fixed
  2026-08-27, D-FNGCROOT): the string tidier did not know the shadow existed.
  The test that proved it did not exist until this fix; it now reads `ABCD`
  where it read garbage ([spec-deffn-gcroot.md](../spec-deffn-gcroot.md)).
- **…and the same, one call deeper** (fixed 2026-09-11, D-FNPOOL). A string
  function calling another string function that triggered a collection
  returned `qLMNO` where both references return `qABCD`. The saved outer call
  is now linked, so the tidier can find it. Since 2026-12-23 it lies on the
  machine stack, as the reference's published `PRMSTK` describes
  ([control-stack.md](../control-stack.md)).
- **Nesting ran out at depth 11** (found 2026-09-10, fixed 2026-09-12 by
  D-SPMERGE, which merged two stacks). Both references nest at least 30
  deep; zerobas now gives the VG-8020's answers at every depth measured up to
  24 ([`spmerge_fndepth.out`](../../evidence/spmerge_fndepth.out)).

## Where it lives

- [basic/deffn.asm](../../basic/deffn.asm): `ex_deffn` records a definition
  (reached from `ex_def` in [basic/usr.asm](../../basic/usr.asm)); `ev_fn`
  is the call: the arguments, the body and the result.
- Every search for a variable looks at the running call's parameters first
  ([basic/varfind.asm](../../basic/varfind.asm)).

## Related concepts

- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live

## Tests that cover it

- `make deffn-acceptance` — the measured behaviour set,
  scope, types, errors and nesting, against both references.
- `make deffn-selftest` — deliberately broken versions the gate must catch.
- `make kwsweep` — numeric and string `DEF FN` / `FN` rows and the error rows.
- `make missing-acceptance`, row `df-formals` — the parameter-list forms above.
- `make kwram` — the RAM-usage comparison.
