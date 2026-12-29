<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `LPOS` — the printer head's column

> **Compared with the real machines:** no difference known.

## Summary

`LPOS(0)` is the column the printer head is at: how many characters have been sent to the printer since the last
carriage return. It is to [`LPRINT`](LPRINT.md) what [`POS`](POS.md) is to `PRINT`, with the same dummy argument.

## Syntax

```
LPOS(<dummy>)
```

The parentheses and one argument are required; the value is ignored.

## Details

- **0 on a fresh machine**, before anything has been printed.
- **It counts the characters actually sent.** `LPRINT "ABC";:PRINT LPOS(0)`
  gives 3; fourteen characters give 14. Padding counts too:
  `LPRINT TAB(10);:PRINT LPOS(0)` gives 10.
- **A completed line puts it back to 0.** `LPRINT "ABC":PRINT LPOS(0)` gives 0,
  because the `LPRINT` ended with a carriage return.
- **A control character takes no place**: after `LPRINT CHR$(27);"E";` it is 1. A TAB counts as the blanks it prints.
- **It goes on with 0 after 255**, when a line of more than 255 characters is printed.
- **A half-finished printer line is ended when BASIC returns to the prompt.**
  Typed as two separate commands, `LPRINT "A";` and then `PRINT LPOS(0)` gives
  0, not 1: the line was finished in between. Read `LPOS` in the same line or
  program as the `LPRINT` it is about.
- **The argument is ignored, with no range check**: `LPOS(1)`, `LPOS(255)`,
  `LPOS(-1)`, `LPOS(300)` and `LPOS("A")` all give the same answer.
- **Errors**: `LPOS` without parentheses, `LPOS()` and `LPOS(1,2)` are `Syntax error` (error 2).
- Not measured: what it does when a line reaches the printer's right margin.

## Example

This example sends nothing to the printer, so it runs without one; it shows
the resting value and the ignored argument. A program that prints first is
on the [`LPRINT`](LPRINT.md) page.

```
10 PRINT LPOS(0);LPOS(-1);LPOS(300)
20 ON ERROR GOTO 50
30 PRINT LPOS()
40 END
50 PRINT "Error";ERR:RESUME NEXT
RUN
 0  0  0
Error 2
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_lpos.out)).

## Differences from the reference

None known.

## In zerobas

`fn_lpos` in [basic/expr.asm](../../basic/expr.asm) reads the counter
`LPTPOS`. The counter is kept by the printer routine `odl_put` in
[basic/biosfnk.asm](../../basic/biosfnk.asm), so every byte that reaches the
printer moves it, padding included. The return-to-prompt flush is in
[basic/repl.asm](../../basic/repl.asm).

The tests are `make posdummy-acceptance lptverb-acceptance kwsweep`.
