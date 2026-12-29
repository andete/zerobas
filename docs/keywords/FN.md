<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `FN` and `DEF FN` — one-line functions of your own

> **Compared with the real machines:** no difference known.

## Summary

`DEF FNA(X)=X*X+1` defines a function named `FNA` with a parameter `X`; `FNA(3)` then calls it. The result's type comes
from the name, like a variable's: `FNA$` returns a string, `FNA%` an integer.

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
  itself be a call; `FNA(FNA(…FNA(1)…))` works at depths up to 24, the deepest measured.
- **Calling a function that is not defined** still makes its name, which takes
  as much memory as a variable of that type.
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

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_fn.out)).

## Differences from the reference

None known.

A function takes as much memory as on the original machine: 22 bytes to define and call a numeric one, 12 for a string one. While a
call runs it uses 25 bytes more, and each further level of one function calling another 36.

## Related concepts

- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live

## In zerobas

- [basic/deffn.asm](../../basic/deffn.asm): `ex_deffn` records a definition
  (reached from `ex_def` in [basic/usr.asm](../../basic/usr.asm)); `ev_fn`
  is the call: the arguments, the body and the result.
- Every search for a variable looks at the running call's parameters first
  ([basic/varfind.asm](../../basic/varfind.asm)).

The tests are `make deffn-acceptance deffn-selftest kwsweep missing-acceptance kwram`.
