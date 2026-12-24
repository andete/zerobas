<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no verify=no reason="needs a printer" -->

# `LPRINT` — print to the printer

> **Status (2026-11-05):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error not yet proven. No known
> divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`LPRINT` is [`PRINT`](PRINT.md) with the output going to the printer instead
of the screen: the same items, the same separators, the same number format.
[`LPOS`](LPOS.md) tells you where the printer head is. zerobas sends the same
bytes as the Philips VG-8020 for every case we have measured, on the VG-8020
and the National CF-3300 alike.

## Syntax

```
LPRINT [<item>] [<separator> <item>]... [<separator>]
LPRINT USING <format>; <value> [; <value>]...
```

Items and separators are `PRINT`'s: `;`, `,`, `TAB(n)`, `SPC(n)`.

## Details

All measured with a printer attached, on both reference machines:

- **Each `LPRINT` ends its line with a carriage return and line feed**, unless
  it ends with `;` or `,`. A bare `LPRINT` prints an empty line.
- **Numbers are printed as on the screen**: a leading space or `-` for the
  sign and a trailing space. `LPRINT 5` sends ` 5 `, `LPRINT -5` sends `-5 `.
- **`;` joins, `,` moves to the next 14-column zone**, counted from the
  printer head's own column: `LPRINT "A","B"` sends `A`, 13 spaces, `B`.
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
- **There is no `#channel` form.** `LPRINT #1,"A"` is `Syntax error` and
  prints nothing. To print to a numbered channel, open `"LPT:"` with
  [`OPEN`](OPEN.md) and use `PRINT #`.
- **It needs a printer.** With nothing on the printer port, a program that
  uses `LPRINT` produced no output at all on either machine, so the example
  below needs a printer attached.

### Errors

| you write | you get |
|---|---|
| `LPRINT "A"+1` | error 13, `Type mismatch` |
| `LPRINT #1,"A"` | error 2, `Syntax error`, nothing printed |

The full set of errors `LPRINT` can raise has not been enumerated on the
reference yet, which is why "every error" is not ticked.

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

The rungs not yet proven are **RAM usage**, which has not been compared for
`LPRINT` yet, and **every error**, whose set has not been measured.

## What we found, and how

- **A trapped error left the printer line open** (fixed 2026-11-05,
  D-LPTERRNL, found 2026-10-30). On the VG-8020 an error ends a partial
  printer line before anything else happens, whether it comes inside the
  `LPRINT` or in a later statement, and whether `ON ERROR` traps it or not.
  zerobas ended the line only on the way back to the prompt, so a handler's
  `LPRINT "E";ERR` was glued on: `A[E 11` instead of `A[`, then `E 11`
  ([`lpterrnl_run.out`](../../evidence/lpterrnl_run.out),
  [`lpterrnl_gate.out`](../../evidence/lpterrnl_gate.out)).

- **`TAB` in an `LPRINT` counted from the screen cursor** (fixed 2026-11-01,
  D-LPRTAB). `LPRINT "CP 2 ADA";TAB(12);T` sent 12 spaces where both
  reference machines send 4, because the screen cursor was still at
  column 0. D-LPTVERB had fixed the same mistake for `,` and left `TAB`
  behind; they now share one routine. Found by a whole program, the class
  marks rung of the program ladder
  ([`progladder_marks.out`](../../evidence/progladder_marks.out)). The
  existing `TAB` row could not see it: the printer and the screen both
  started at column 0.
- **`LPRINT` arrived on 2026-08-06** (D-LPTVERB), after 38 rows were measured
  on both reference machines
  ([lptverb-msx1-characterization.md](../lptverb-msx1-characterization.md)).
  Until then it was not a keyword at all (`Syntax error`), and the keyword
  sweep had skipped it on the belief that the printer would hang the tests;
  a printer logger plugged into the emulated machine never blocks, which
  removed that reason.
- **`LPRINT #1,"A"` printed several hundred zeros** in the first build. The
  design had assumed the expression parser would reject the `#`; it did not,
  and a row written to check that assumption caught it. It is now a
  `Syntax error` before anything is printed.
- **Comma zones were counted from the screen cursor** in the first build, so
  `LPRINT "A","B"` sent 14 spaces where both references send 13: the screen
  cursor was at column 0 while the printer head was at 1.
- **The first prompt sent a stray carriage return to the printer** in the
  first build, because the head counter was never set at power-on.

## Where it lives

`ex_lprint` in [basic/print.asm](../../basic/print.asm) sets `PRTFLG` and then
runs `PRINT`'s own item loop. The bytes go out through `bios_outdlp` in
[basic/biosfnk.asm](../../basic/biosfnk.asm), the BIOS's `OUTDLP`, which also
keeps the head column for `LPOS` and prints a TAB (`CHR$(9)`) as spaces up to
the next multiple of 8.
`LPRINT USING` goes to `ex_print_using` in
[basic/printusing.asm](../../basic/printusing.asm).

## Tests that cover it

- `make lptverb-acceptance` — the `lpr-` rows read the printer log byte for
  byte (numbers, separators, zones, `TAB`, `SPC`, `USING`, line endings,
  `#1`), and the `scr-` rows check what reaches the screen.
- `make kwsweep` — the everyday row and the `Type mismatch` row, both with a
  printer plugged in.
- `make lpterrnl-acceptance` — the printer log after an error inside and after
  an `LPRINT`, trapped and not.
