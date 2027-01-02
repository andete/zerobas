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

Up to nine parameters. A function with none is called without parentheses: `PRINT FNC(1)` writes two numbers ([measured](../../probes/basic/answers/small_words.bas)).
Blanks may stand between `FN` and the name.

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
- **`DEF FN` does not look at the body** until the function is called (something extra behind it is an error then too), so
  `DEF FNA(X)=X+*2` is accepted until the first call, and so is a definition without
  its `=`. What it does check:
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
| a definition without `=` (`DEF FNA(X)X`) | 2 `Syntax error`, at the call |
| more than nine parameters | 5 `Illegal function call`, at a call with ten arguments |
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

A function takes as much memory as on the original machine: 22 bytes to define and call a numeric one, 12 for a string one. While a call runs it uses 14 bytes of the stack,
and each further level of one function calling another 25 more ([measured](../../probes/basic/answers/datafn.bas)).

## Related concepts

- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live

## In zerobas

- [basic/deffn.asm](../../basic/deffn.asm): `ex_deffn` records a definition
  (reached from `ex_def` in [basic/usr.asm](../../basic/usr.asm)); `ev_fn`
  is the call: the arguments, the body and the result.
- Every search for a variable looks at the running call's parameters first
  ([basic/varfind.asm](../../basic/varfind.asm)).

The tests are `make deffn-acceptance deffn-selftest kwsweep missing-acceptance statesweep-acceptance`.

## Not measured

- `DEF FN` typed at the prompt, which these programs cannot do: [other measurements](../archive/deffn-design-2026-08-22.md) have it.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/fn_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/fn_rules.py --write` -->

**7 rules; 7 hold on the reference. Of the 200 recorded outputs (each case's error and V): 200 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The value

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-FN-VALUE** The body is worked out with the arguments as its parameters. Parameters and result are converted to the type of their names. A name counts to its second character and with its type; a variable or an array may have the same one. The last DEF FN of a name counts. | 22 | ✓ | ✓ |

#### 2. The parameters

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-FN-PRIVATE** DEF FN makes its parameters as ordinary variables, 0 or empty, unless they are there. A call does not touch them. The arguments are worked out outside the function; other variables are read as they are at the call. | 13 | ✓ | ✓ |

#### 3. Functions in functions

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-FN-NESTED** An argument and a body may call functions. A body sees its own parameters only, not those of the function that called it. A function that calls itself is error 7. | 6 | ✓ | ✓ |

#### 4. A function that is not there

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-FN-MISSING** Error 18, before the arguments are read; its name takes the memory of a variable. CLEAR forgets all functions. | 9 | ✓ | ✓ |

#### 5. The arguments

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-FN-ARGUMENTS** Too few, too many or empty brackets are error 2; a function of ten parameters is error 5 at its tenth argument; a string for a number or a number for a string error 13. An error in an argument is that error. | 14 | ✓ | ✓ |

#### 6. What DEF FN checks

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-FN-DEFINE** A name that starts with a letter, and between the brackets names; anything else there is error 2. What follows is looked at when the function is called: no `=` is error 2, nothing behind it error 24. A parameter with a subscript is looked up as an element, and the function is error 2 when it is called. | 25 | ✓ | ✓ |

#### 7. Memory

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-FN-MEMORY** A definition takes 11 bytes, 6 for a string function and 5 for an integer one, and its parameters as variables; defining it again takes nothing. | 11 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kfre.py`](../../probes/basic/spec/kfre.py) runs all cases in BASIC programs with `ON ERROR`, each one after a `CLEAR 500`. The variables are then `E`, `B`, `C` (0) and `V` (-1). Afterwards it prints the error and `V`. `GOSUB60` in case 43 sets `ON ERROR` and the variables again.
[Its results](../../evidence/KFE_run1.out) are compared with what the model in [`kfre_model.py`](../../probes/basic/spec/kfre_model.py) says must come out.
The cases, `[KFE FN 0]` and on:

- 0: `DEFFNA(X)=X*X+1:V=FNA(3)`, 1: `DEFFNA=7:V=FNA`, 2: `DEFFNA%(X)=X+.7:V=FNA%(1)`, 3: `DEFFNA!(X)=X/3:V=FNA!(1)`, 4: `DEFFNA#(X)=X/3:V=FNA#(1)`, 5: `DEFFNA$(X)="AB":V=LEN(FNA$(1))`, 6: `DEFFNA(X%)=X%:V=FNA(1.7)`, 7: `DEFFNA(X!)=X!:V=FNA(1/3)`, 8: `DEFFNA$(X$)=X$+"!":V=LEN(FNA$("AB"))`, 9: `DEFFNA(X$)=LEN(X$):V=FNA("ABC")`, 10: `DEFFNAB(X)=X:V=FNABC(4)`, 11: `DEFFNA(XYZ)=XY:V=FNA(4)`, 12: `A=9:DEFFNA(X)=X:V=FNA(4)+A`, 13: `DIMA(3):A(1)=9:DEFFNA(X)=X:V=FNA(1)+A(1)`, 14: `DEF FN A(X)=X:V=FN A(4)`, 15: `DEFFNA(X)=X:V=-FNA(4)*2`, 16: `DEFFNA(X)=X:DEFFNA(X)=X+1:V=FNA(4)`, 17: `DEFFNA(X)=X:DEFFNA%(X)=X+1:V=FNA(4)*10+FNA%(4)`, 18: `DEFFNA$(X)="A:B":V=LEN(FNA$(1))`, 19: `DEFFNA(X,Y,Z)=X*100+Y*10+Z:V=FNA(1,2,3)`, 20: `DEFFNA(X)=TIME*0+X:V=FNA(4)`, 21: `DEFFNA%(X)=X:V=FNA%(40000)`
- 22: `X=5:DEFFNA(X)=X+1:V=FNA(2)*10+X`, 23: `X=5:DEFFNA(X)=X/0:V=FNA(2):V=X`, 24: `Y=3:DEFFNA(X)=X+Y:V=FNA(2)`, 25: `X%=5:DEFFNA(X)=X+X%:V=FNA(2)`, 26: `DEFFNA(X)=X:V=VARPTR(X)-VARPTR(C)`, 27: `DEFFNA(X,Y)=0:V=VARPTR(Y)-VARPTR(X)`, 28: `X=5:DEFFNA(X)=X:V=X`, 29: `DEFFNA(X)=X:V=X`, 30: `X=5:DEFFNA(X)=X:V=FNA(X+1)`, 31: `X=1:Y=2:DEFFNA(X,Y)=X*10+Y:V=FNA(Y,X)`, 32: `DEFFNA(X)=Y:Y=8:V=FNA(1)`, 33: `DEFFNA(X,X)=X:V=FNA(1,2)`, 34: `X$="Q":DEFFNA$(X$)=X$+X$:V=LEN(FNA$("AB"))*10+LEN(X$)`
- 35: `DEFFNA(X)=X+1:V=FNA(FNA(FNA(1)))`, 36: `DEFFNA(X)=X+1:DEFFNB(X)=FNA(X*2)+X:V=FNB(5)`, 37: `DEFFNA(X)=X+Y:DEFFNB(Y)=FNA(1):Y=7:V=FNB(5)`, 38: `DEFFNA(X)=FNA(X):V=FNA(1)`, 39: `DEFFNA=FNA:V=FNA`, 40: `DEFFNA$(X$)=X$+"A":V=LEN(FNA$(FNA$("B")))`
- 41: `V=FNZ(1)`, 42: `V=FNZ`, 43: `DEFFNA(X)=X:CLEAR500:GOSUB60:V=FNA(1)`, 44: `DEFFNA(X)=X:V=FNA%(1)`, 45: `V=FNZ(1/0)`, 46: `V=FNZ("A")`, 47: `V$=FNZ(1)`, 48: `B=FRE(0):V=FNZ(1):C=FRE(0):V=B-C`, 49: `Z=1:V=FNZ(1)`
- 50: `DEFFNA(X)=X:V=FNA(1,2)`, 51: `DEFFNA(X)=X:V=FNA`, 52: `DEFFNA(X)=X:V=FNA()`, 53: `DEFFNA=7:V=FNA(1)`, 54: `DEFFNA(X,Y)=X:V=FNA(1)`, 55: `DEFFNA(X)=X:V=FNA("A")`, 56: `DEFFNA(X$)=1:V=FNA(1)`, 57: `DEFFNA(X)=X:V=FNA(1/0)`, 58: `DEFFNA$(X)="A":V=FNA$(1)`, 59: `DEFFNA(X)="A":V=FNA(1)`, 60: `DEFFNA$(X)=X:V$=FNA$(1)`, 61: `DEFFNA(X%)=X%:V=FNA(40000)`, 62: `DEFFNA(A,B,C,D,F,G,H,I,J)=J:V=FNA(1,2,3,4,5,6,7,8,9)`, 63: `DEFFNA(A,B,C,D,F,G,H,I,J,K)=J:V=E:V=FNA(1,2,3,4,5,6,7,8,9,10)`
- 64: `DEFFNA(X)=X+*2:V=E:V=FNA(1)`, 65: `DEFFNA(X)=1/0:V=E:V=FNA(1)`, 66: `DEFFN1(X)=X:V=E`, 67: `DEFFN=1:V=E`, 68: `DEFFN:V=E`, 69: `DEFFNA(X:V=E`, 70: `DEFFNA(X)X:V=E`, 71: `DEFFNA(X)=:V=E:V=FNA(1)`, 72: `DEFFNA()=1:V=E:V=FNA`, 73: `DEFFNA(1)=1:V=E`, 74: `DEFFNA(X,)=1:V=E`, 75: `DEFFNA(X)=X)+1:V=E:V=FNA(1)`, 76: `DEFFNA(X)=X,5:V=E:V=FNA(1)`, 77: `DEFFNA:V=E:V=FNA`, 78: `DEFFNA(X)X:V=E:V=FNA(1)`, 79: `DEFFNA 5:V=E:V=FNA`, 80: `DEFFNA(C(1))=1:V=E:V=FNA(1)`, 81: `DEFFNA(Z(1))=1:V=VARPTR(Z(1))-VARPTR(Z(0))`, 82: `DEFFNA(Z(11))=1:V=E`, 83: `FNA(1)=5:V=E`, 84: `LETFNA=5:V=E`, 85: `DEFA=5:V=E`, 86: `V=FN`, 87: `V=FN1(1)`, 88: `DEFFNA(X)=X:V=FNA(1`
- 89: `B=FRE(0):DEFFNA(X)=X:V=FNA(1):C=FRE(0):V=B-C`, 90: `B=FRE(0):DEFFNA=1:V=FNA:C=FRE(0):V=B-C`, 91: `B=FRE(0):DEFFNA$(X$)=X$:C=LEN(FNA$("A")):C=FRE(0):V=B-C`, 92: `B=FRE(0):DEFFNA%(X%)=1:C=FRE(0):V=B-C`, 93: `X=1:DEFFNA(X)=X:B=FRE(0):DEFFNA(X)=X+1:C=FRE(0):V=B-C`, 94: `DEFFNA(X)=FRE(0):B=FRE(0):C=FNA(1):V=B-C`, 95: `DEFFNA=FRE(0):B=FRE(0):C=FNA:V=B-C`, 96: `DEFFNA(X,Y)=FRE(0):B=FRE(0):C=FNA(1,2):V=B-C`, 97: `DEFFNA(X)=FRE(0):DEFFNB(X)=FNA(X):B=FRE(0):C=FNB(1):V=B-C`, 98: `DEFFNA(X%)=FRE(0):B=FRE(0):C=FNA(1):V=B-C`, 99: `DEFFNA(X$)=FRE(0):B=FRE(0):C=FNA("A"):V=B-C`
