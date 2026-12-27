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
