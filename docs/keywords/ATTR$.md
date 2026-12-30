<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `ATTR$` — a word for an extension

← [Keyword pages](README.md)

> **Compared with the real machines:** no difference known.

## Summary

BASIC has no `ATTR$` of its own, on any generation. A cartridge or a program can give it a value through the hook H.ATTR
([how](../concepts/extension-hooks.md)). Without that, an expression with `ATTR$` in it is `Illegal function call` (error 5).
[`CMD`](CMD.md), [`IPL`](IPL.md) and [`SET`](SET.md) are the same kind of word, for statements.

## Syntax

```
ATTR$[<anything>]
```

Without an extension there is no form that does something.

## Errors

| When | Error |
|---|---|
| `ATTR$` in an expression, whatever follows it: `PRINT ATTR$`, `A$=ATTR$(1)` | 5 `Illegal function call` |
| `ATTR$` at the start of a statement: `ATTR$=5` | 2 `Syntax error` |

## Differences from the reference

None known. The VG-8020, the FS-A1WSX and zerobas's MSX1 and MSX2+ machines give the same answers
([`callattr_probe.out`](../../evidence/callattr_probe.out)).

## Tests that cover it

- `make cartentry-acceptance` — an extension that takes the hook, on all four generations.

## Not measured

- With an extension that takes the hook: `make cartentry-acceptance` has that.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- RULES END -->

### The runs

[`kwrd.py`](../../probes/basic/spec/kwrd.py) types the lines of each case at the first prompt of a Philips VG-8020 and of zerobas, both without a disk; `⏎` stands for the Return key, and a line that starts with `~` is keys typed while the program runs. What is kept: what the screen shows after each command up to the next `Ok`.
[Its results](../../evidence/KWD_run1.out) are compared with what the model in [`kwrd_model.py`](../../probes/basic/spec/kwrd_model.py) says must come out.
The cases, `[KWD ATTR$ 0]` and on:

- 0: `['PRINT ATTR$']`, 1: `['A$=ATTR$']`, 2: `['A$=ATTR$(1)']`, 3: `['A$=ATTR$("A")']`, 4: `['PRINT 1;ATTR$']`, 5: `['PRINT LEN(ATTR$)']`, 6: `['A=ATTR$']`, 7: `['PRINT ATTR$ 5']`, 8: `['PRINT attr$']`, 9: `['A$="x"+ATTR$']`, 10: `['IF ATTR$="" THEN PRINT 1']`, 11: `['PRINT 5+ATTR$']`, 12: `['PRINT ATTR$)']`, 13: `['10 ON ERROR GOTO 30', '20 PRINT ATTR$', '25 END', '30 PRINT ERR;ERL:RESUME NEXT', 'RUN']`
- 14: `['ATTR$']`, 15: `['ATTR$=5']`, 16: `['ATTR$="A"']`, 17: `['PRINT ATTR']`, 18: `['ATTR=3:PRINT ATTR']`, 19: `['10 print attr$', 'LIST']`
