<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PRINT` — write text and numbers to the screen

> **Compared with the real machines:** no difference known. The list of errors on this page may not be complete.

## Summary

`PRINT` writes a list of strings and numbers to the screen at the cursor. A `;` between items joins them, a `,` moves to
the next 14-column zone, and `TAB(` and `SPC(` position the next item. `PRINT USING` formats numbers and strings through
a template.

## Syntax

```
PRINT [<item>] [<separator> <item>]... [<separator>]
PRINT USING <format>; <value> [; <value>]... [;]
```

An item is a string or numeric expression, `TAB(<column>)` or
`SPC(<count>)`; a separator is `;` or `,`. `?` is typed as a shorthand for
`PRINT` and stored as the same keyword. `PRINT #n,...` writes to a file or
device channel instead — see [`OPEN`](OPEN.md). [`LPRINT`](LPRINT.md) is the
same statement for the printer.

## Details

- **Numbers** are printed with a leading space (or `-`) and a trailing space:
  `PRINT 1;2` shows ` 1  2 `, `PRINT -5` shows `-5 `.
- **`;` joins** items with nothing in between. **A trailing `;` or `,`** keeps
  the cursor on the line, so the next `PRINT` continues it, and so does a `TAB(` or `SPC(` at the end. A bare `PRINT`
  ends the line (an empty line if nothing was printed on it).
- **`,` moves to the next zone**, zones being 14 columns apart. If the whole
  next zone does not fit on the line, `,` starts a new line instead: at
  `WIDTH 40`, `PRINT "A","B","C"` puts `C` at the start of the next line,
  because the third zone would run from column 28 to 41.
- **`TAB`, `,` and the place for a number count from `POS(0)`**, BASIC's own column. `CLS` does not reset it: after
  `PRINT "ABCDE";:CLS`, `TAB(3)` prints nothing.
- **In a file (`PRINT#`) the column is always 0**: a `,` writes 14 blanks and `TAB(n)` n blanks, and neither starts a new line.
- **A number that does not fit moves whole to the next line.** If the sign
  and digits would run past the end of the line, the line is ended first, even
  when nothing is on it yet: in `WIDTH 5`, `PRINT 12345` leaves an empty line. A
  string, by contrast, wraps character by character.
- **`TAB(n)`** pads to column n (0-based). If the cursor is already at or past
  column n it does nothing — no new line either. **`SPC(n)`** prints n spaces.
  Both take 0 to 255 and truncate fractions (`TAB(10.7)` is `TAB(10)`), and
  both exist only inside `PRINT`: `X=TAB(5)` is a `Syntax error`.
- **`USING` may follow other items**: `PRINT "TOTAL:";USING"###";T` works, and what follows it
  are the format's values up to the end of the statement (a second `USING` is a Syntax error).
- **`PRINT#n` needs its comma**: `PRINT#1` alone, `PRINT#1;A` and `PRINT#1 A` are Syntax errors, before
  the channel is looked at. `PRINT#1,` writes an empty line.
- **`PRINT USING`** fields (value `42` unless shown):

  | format | prints | format | prints |
  |---|---|---|---|
  | `###` | ` 42` | `###` with 12345 | `%12345` (too wide) |
  | `##.##` with 3.14159 | ` 3.14` | `##.#` with 2.35 | ` 2.4` |
  | `+###` | ` +42` | `###-` with -42 | ` 42-` |
  | `**###` | `***42` | `$$###` | `  $42` |
  | `**` with 5 | `*5` | `$$` with 5 | `$5` |
  | `#####,` with 12345 | `12,345` | `##.##^^^^` with 123.456 | ` 1.23E+02` |
  | `!` with "ABC" | `A` | `&` with "ABC" | `ABC` |
  | `\   \` with "ABCDE" | `ABCDE` | `X#Y` with 5 | `X5Y` |
  | `[!]` with "" | `[ ]` | `**#^^^^` with 0 | `**0E+00` |
  | `#^^^^` with 5 | `0E+02` | `.##^^^^` with 5 | `.05E+02` |

  In a `^^^^` field one column before the point is kept for the sign (unless the format has a `+` or `-`), and the
  other columns are digits. With no column left the mantissa is `0`, and rounding up only raises the exponent.

### Errors

| you write | you get |
|---|---|
| `PRINT "A"+1` | error 13, `Type mismatch` |
| `TAB(256)`, `TAB(-1)`, `SPC(256)`, `SPC(-1)` | error 5, `Illegal function call` |
| `TAB(99999)`, `SPC(99999)` | error 6, `Overflow` |
| `TAB("A")`, `SPC("A")` | error 13 |
| `TAB()`, `SPC()`, and `TAB(` or `SPC(` outside a `PRINT` | error 2, `Syntax error` |
| `PRINT USING` with no format | error 24, `Missing operand` |
| `PRINT USING` with a format that is not a string | error 13 |
| `PRINT USING "##",5` (`,` instead of `;`) | error 2 |
| `PRINT USING` with `;` and a field, but no value | error 24 |
| `PRINT USING "abc";5` (no field in the format) | error 5 |
| a string field (`!`, `&`, `\  \`) given a number | error 13; the value is worked out first, so `PRINT USING "!";1/0` is error 11 |
| a number field given a string (`PRINT USING "##";"AB"`) | error 13, at once |
| a number field more than 24 columns wide, e.g. 25 `#` | error 5, after the value is worked out |

The text in front of the first field is printed before the errors about a
missing value, a missing field and a value: `PRINT USING "AB##";` prints `AB`,
then error 24, and `PRINT USING "abc";5` prints `abc`, then error 5. Text that
does not belong behind a value (`PRINT USING "##";1X`) is error 2, on the same
line as the ` 1`.

The 24 columns count every `#`, the point, commas, a leading `+`, `**` and
`$$`, but not `^^^^` and not a trailing `+` or `-`. A format itself can be up
to 255 characters long.

## On a Japanese machine

`PRINT USING` and `LPRINT USING` use three other characters there ([measured](../../evidence/usingregion.out)). The yen sign has
the character code of `\`, 92.

| Field | International | Japanese |
|---|---|---|
| Characters of a string, as many as the field is long | `\  \` | `&  &` |
| The whole string | `&` | `@` |
| Currency sign in front of a number | `$$###`, `**$###` | `¥¥###`, `**¥###` |

The other characters are ordinary text on each: `PRINT USING "@";"ABC"` prints
`@` and stops with an error on an MSX from Europe. zerobas's MSX2+ and turbo R
ROMs are Japanese and follow the right-hand column; the MSX1 and MSX2 ROMs are
international. See [Generations and countries](../concepts/generations.md).

## Example

```
10 PRINT "A";"B";1;-2
20 PRINT "A","B","C"
30 PRINT "X";TAB(8);"Y";SPC(3);"Z"
40 PRINT USING "##.##";3.14159
50 PRINT "Same";:PRINT " line"
60 ON ERROR GOTO 90
70 PRINT "A"+1
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
AB 1 -2
A             B
C
X       Y   Z
 3.14
Same line
Error 13
```

Line 20 shows the zone rule: `B` goes to column 14, but the next zone would
not fit in 40 columns, so `C` starts a new line.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_print.out)).

## Differences from the reference

None known.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer
- [Numbers](../concepts/numbers.md) — integers, single and double precision

## In zerobas

- [basic/print.asm](../../basic/print.asm): `ex_print` and the item loop
  `exp_loop`; `print_comma_zone` (zones and the fit test), `exp_tab` ([basic/input.asm](../../basic/input.asm)) and
  `exp_spc`, and `pnum_fit` ([basic/files.asm](../../basic/files.asm)) (moving a number to the next line).
- A number's text, for `PRINT`, `STR$` and `PRINT USING`: `num_text` and
  `num_fmt` in [basic/numtext.asm](../../basic/numtext.asm), written from right
  to left by [basic/numwrite.asm](../../basic/numwrite.asm).
- `PRINT USING`: `ex_print_using` in
  [basic/printusing.asm](../../basic/printusing.asm) reads the format and makes
  the format byte, the columns and the places that `num_fmt` takes.

The tests are `make pustardol-acceptance putiny-acceptance puneglead-acceptance cursor-acceptance prnumwrap-acceptance pusing-acceptance pulong-acceptance kwsweep prstrfn-acceptance prstr2x-acceptance kwram`.
