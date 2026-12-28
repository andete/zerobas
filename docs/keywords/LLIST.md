<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no verify=no reason="the listing goes to the printer, not the screen" -->

# `LLIST` — print the program on the printer

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`LLIST` is [`LIST`](LIST.md) with the printer as its destination: the same line selection, the same text, sent to the
printer instead of the screen.

## Syntax

```
LLIST
LLIST <line>
LLIST <from>-<to>
LLIST <from>-
LLIST -<to>
```

## Details

- **Everything about choosing lines is `LIST`'s**: `LLIST 20` prints one line,
  `LLIST 20-` prints to the end, neither end of a range has to exist, and a
  reversed range or a missing line prints nothing with no error.
- **Each line goes to the printer as its number, a space, the text, then
  carriage return and line feed.**
- **Nothing of the listing appears on the screen.**
- **A comma is not a separator**: `LLIST 10,20` is `Syntax error` and prints
  nothing.
- **`LLIST` ends the line and the program**: in `LLIST:B=9`, `B=9` never runs.
- **The screen is the destination again afterwards**: a `PRINT` after `LLIST`
  appears on the screen and sends nothing to the printer.

## Example

```
10 REM P
20 REM Q
30 REM R
LLIST 20-
```

The screen shows nothing more than the typed lines. The printer receives:

```
20 REM Q
30 REM R
```

This example is not run by the example checker, because what matters is what
reaches the printer. The same shapes are measured
and on zerobas by `make editverb-acceptance` (the `llt-` rows), which plugs a
printer into the emulator and compares the exact bytes it received.

## Differences from the reference

None known.

## Related concepts

- [Program text](../concepts/program-text.md) — how a typed line becomes a program line

## In zerobas

`ex_llist` in [basic/list.asm](../../basic/list.asm) — it shares `ex_list`'s
range (`prg_range` in [basic/linerange.asm](../../basic/linerange.asm)) and walk
(`list_walk`), and only selects the printer as the destination, after the parse
so that a refused `LLIST` never leaves the printer selected.

The tests are `make editverb-acceptance kwsweep kwram`.
