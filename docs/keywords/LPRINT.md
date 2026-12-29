<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no verify=no reason="needs a printer" -->

# `LPRINT` — print to the printer

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`LPRINT` is [`PRINT`](PRINT.md) with the output going to the printer instead of the screen: the same items, the same
separators, the same number format. [`LPOS`](LPOS.md) tells you where the printer head is.

## Syntax

```
LPRINT [<item>] [<separator> <item>]... [<separator>]
LPRINT USING <format>; <value> [; <value>]...
```

Items and separators are `PRINT`'s: `;`, `,`, `TAB(n)`, `SPC(n)`.

## Details

- **Each `LPRINT` ends its line with a carriage return and line feed**, unless
  it ends with `;`, `,`, `TAB(n)` or `SPC(n)`. A bare `LPRINT` prints an empty line.
- **Numbers are printed as on the screen**: a leading space or `-` for the
  sign and a trailing space. `LPRINT 5` sends ` 5 `, `LPRINT -5` sends `-5 `.
- **`;` joins, `,` moves to the next 14-column zone**, counted from the
  printer head's own column: `LPRINT "A","B"` sends `A`, 13 spaces, `B`.
  The width of the screen does not matter: a new line starts only from
  column 238 on.
- **`TAB(n)` pads to column n and `SPC(n)` sends n spaces.** `TAB` counts
  from the printer head's column too, as `,` does.
- **`LPRINT USING` formats exactly like `PRINT USING`**: `LPRINT USING"##";5`
  sends ` 5`.
- **It does not end the program line.** `LPRINT "A":B=9` runs the `B=9`, and
  the statement after an `LPRINT` prints to the screen again.
- **A line left open with `;` is finished when BASIC returns to the prompt**,
  so the printer does get its carriage return (see [`LPOS`](LPOS.md)). **An
  error finishes it too**, trapped or not: after `LPRINT "A[";1/0` the printer
  gets `A[`, a new line, and then whatever the `ON ERROR` handler prints.
- **`CLEAR`, `MAXFILES=`, `NEW` and `RUN` finish an open line too.**
- **There is no `#channel` form.** `LPRINT #1,"A"` is `Syntax error` and
  prints nothing. To print to a numbered channel, open `"LPT:"` with
  [`OPEN`](OPEN.md) and use `PRINT #`.
- **It needs a printer.** Without one the machine waits.

### Errors

| you write | you get |
|---|---|
| `LPRINT "A"+1` | error 13, `Type mismatch` |
| `LPRINT #1,"A"` | error 2, `Syntax error`, nothing printed |

## Example

With a printer attached:

```
10 LPRINT "ABC";:PRINT LPOS(0)
20 LPRINT "DEF":PRINT LPOS(0)
30 ON ERROR GOTO 60
40 LPRINT "A"+1
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
 3
 0
Error 13
```

The screen shows the head column after `ABC` and after the completed line;
the paper shows `ABCDEF`. The example needs a printer, so it is not run by the
example checker; the behaviour it shows is covered by
`make lptverb-acceptance` (the head column, the line endings) and by
`make kwsweep` (the type error).

## Differences from the reference

None known.

## In zerobas

`ex_lprint` in [basic/print.asm](../../basic/print.asm) sets `PRTFLG` and then
runs `PRINT`'s own item loop. The bytes go out through `bios_outdlp` in
[basic/biosfnk.asm](../../basic/biosfnk.asm), the BIOS's `OUTDLP`, which also
keeps the head column for `LPOS` and prints a TAB (`CHR$(9)`) as spaces up to
the next multiple of 8.
`LPRINT USING` goes to `ex_print_using` in
[basic/printusing.asm](../../basic/printusing.asm).

The tests are `make lptverb-acceptance kwsweep lpterrnl-acceptance`.
