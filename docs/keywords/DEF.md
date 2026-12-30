<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `DEF` — the start of `DEF FN` and `DEF USR`

> `DEF` has no form of its own: it only ever starts `DEF FN` or `DEF USR`, and each is described as that statement.

## Summary

`DEF` defines something for later use: a one-line function (`DEF FN`) or the
address of a machine-code routine (`DEF USR`). Typed alone it is
`Syntax error` on both machines (the example below).

| statement | what it does | page |
|---|---|---|
| `DEF FNA(X)=X*X+1` | define a function, called later as `FNA(3)` | [`FN`](FN.md) |
| `DEF USR3=&HD000` | store a routine's address, called later as `USR3(n)` | [`USR`](USR.md) |

`DEFINT`, `DEFSNG`, `DEFDBL` and `DEFSTR` look related but are keywords of
their own, each a single word, which give variables a type by their first
letter: [`DEFINT`](DEFINT.md), [`DEFSNG`](DEFSNG.md), [`DEFDBL`](DEFDBL.md),
[`DEFSTR`](DEFSTR.md).

## Example

```
10 ON ERROR GOTO 50
20 DEF FNA(X)=X*X+1:PRINT FNA(3)
30 DEF
40 END
50 PRINT "Error";ERR:RESUME NEXT
RUN
 10
Error 2
```

The VG-8020 and zerobas print the same ([`kwdoc_def.out`](../../evidence/kwdoc_def.out)). More on each
statement: [`FN`](FN.md), [`USR`](USR.md).

## Differences from the reference

None known. `DEF FN` is described on [`FN`](FN.md)'s page.
`DEF USR` and its address range match the VG-8020
([`USR`](USR.md)).

## Related concepts

- [ROM layout](../concepts/rom-layout.md) — how zerobas is put together

## Not measured

- What `DEF FN` and `DEF USR` do: [`FN`](FN.md) and [`USR`](USR.md) have that.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- RULES END -->

### The runs

[`kwrd.py`](../../probes/basic/spec/kwrd.py) types the lines of each case at the first prompt of a Philips VG-8020 and of zerobas, both without a disk; `⏎` stands for the Return key, and a line that starts with `~` is keys typed while the program runs. What is kept: what the screen shows after each command up to the next `Ok`.
[Its results](../../evidence/KWD_run1.out) are compared with what the model in [`kwrd_model.py`](../../probes/basic/spec/kwrd_model.py) says must come out.
The cases, `[KWD DEF 0]` and on:

- 0: `['DEF']`, 1: `['DEF:']`, 2: `['DEF 1']`, 3: `['DEF A']`, 4: `['DEF A=1']`, 5: `['DEF A$']`, 6: `['DEF=1']`, 7: `['DEF"A"']`, 8: `['DEF,']`, 9: `['DEF(1)']`, 10: `['DEF PRINT']`, 11: `['DEF A(X)=X']`, 12: `['PRINT DEF']`, 13: `['A=DEF']`, 14: `['DEF:PRINT 1']`
- 15: `['10 DEF FNA(X)=X*X+1', '20 PRINT FNA(3)', 'RUN']`, 16: `['10 DEFFNA(X)=X*X+1:PRINTFNA(3)', 'RUN']`, 17: `['DEF USR=1:PRINT 2']`, 18: `['DEFUSR3=1:PRINT 2']`, 19: `['DEF USR 3=1:PRINT 2']`, 20: `['DEF INT A:A=1.5:PRINT A']`, 21: `['DEFINT A:A=1.5:PRINT A']`, 22: `['DEF STR A:A="x":PRINT A']`, 23: `['DEF SNG A:A=1/3:PRINT A']`, 24: `['DEF DBL A:A=1/3:PRINT A']`, 25: `['10 def fna(x)=1', 'LIST']`, 26: `['10 def int a', 'LIST']`, 27: `['10 defint a', 'LIST']`, 28: `['10 def usr1=2', 'LIST']`
