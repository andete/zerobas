<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PRINT` — write text and numbers to the screen

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference). The list of errors on this page may not be complete.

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
- **In a file (`PRINT#`) the column is always 0**: a `,` writes 14 blanks and `TAB(n)` n blanks, and neither starts a new line. The original
  machines count from a column that is left over in the file's block, and that differs per machine ([the known differences](../known-differences.md)).
- **A number that does not fit moves whole to the next line.** If the sign
  and digits would run past the end of the line, the line is ended first, even
  when nothing is on it yet: in `WIDTH 5`, `PRINT 12345` leaves an empty line. A
  string, by contrast, wraps character by character.
  On a graphics screen, where `PRINT` draws nothing, the blank behind the number counts too: that shows in `POS(0)` only
  ([measured](../../probes/basic/answers/numfit.out)).
- **A full line is ended at once.** After exactly as many characters as the `WIDTH` the cursor is on the next row and `POS(0)` is 0, so the end
  of the `PRINT` leaves an empty row ([measured](../../probes/basic/answers/text_columns.out)).
- **On a drawing screen `PRINT` shows nothing** and is no error; [`OPEN "GRP:"`](OPEN.md) is the way to write there.
- **`TAB(n)`** pads to column n (0-based). If the cursor is already at or past
  column n it does nothing — no new line either. **`SPC(n)`** prints n spaces.
  Both take 0 to 255 and truncate fractions (`TAB(10.7)` is `TAB(10)`), and
  both exist only inside `PRINT`: `X=TAB(5)` is a `Syntax error`. The bracket belongs to the word: `TAB (5)` is an element of the array `TAB`.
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
  | `#.##^^^^` with -5 | `-.50E+01` | `##^^^^` with 9.6 | ` 1E+01` |
  | `**###` with -42 | `**-42` | `$$###` with -42 | ` -$42` |

  In a `^^^^` field one column before the point is kept for the sign (unless the format has a `+` or `-`), and the
  other columns are digits. With no column left the first digit comes behind the point (`#.##^^^^`), and without a column before the point there is a 0 in front of it (`.##^^^^`).
  With no column at all (`#^^^^`) the mantissa is `0`, and rounding up only raises the exponent.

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
| a number field more than 24 columns wide, e.g. 25 `#` | error 5, after the value is worked out: `1/0` there is error 11 ([measured](../../probes/basic/answers/usingwide.bas)) |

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

- **The column of `PRINT#`.** On the originals `,` and `TAB(` in a `PRINT#`, to `CRT:` and `GRP:` too, count from what the file's block in memory happened to
  hold: 0 on the VG-8020 with a Sony HBD-F1, other values on the VG-8020 alone, the CF-3300 and the NMS 8250. zerobas counts from 0 ([more](../known-differences.md)).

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

The tests are `make pustardol-acceptance putiny-acceptance puneglead-acceptance cursor-acceptance prnumwrap-acceptance pusing-acceptance pulong-acceptance kwsweep prstrfn-acceptance prstr2x-acceptance statesweep-acceptance`.

## Not measured

- `PRINT USING` with `**`, `$$` or commas together with `^^^^`, beyond the three cases below.
- A number in `PRINT USING` that is wider than the rest of the line.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/print_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/print_rules.py --write` -->

**10 rules; 10 hold on the reference. Of the 2408 recorded outputs (each case's error, V, the columns and the row, the paper, and the screen): 2408 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The items

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PRINT-VALUE** A number is written with up to 14 digits, a blank or `-` in front and a blank behind; below .01 and from 1E+14 on with an exponent of two digits and its sign. A text is written as it is; its closing quote may be left out at the end of the line. | 31 | ✓ | ✓ |
| **R-PRINT-JOIN** Items follow each other with `;` or with nothing in between, and more than one `;` is allowed. PRINT ends the line, unless its last item is `;`, `,`, TAB( or SPC(. | 18 | ✓ | ✓ |

#### 2. Columns

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PRINT-ZONE** `,` goes to the next column that is a multiple of 14, or to a new line from the last such zone that fits in the WIDTH on. A line of less than 14 columns has no last zone: the blanks go on in the next lines. | 17 | ✓ | ✓ |
| **R-PRINT-PLACE** TAB(n) writes blanks up to column n, counted from POS(0), which CLS does not reset, and none when that is passed already. SPC(n) writes n blanks. Both numbers are cut to a whole number. | 19 | ✓ | ✓ |
| **R-PRINT-WRAP** A text goes on in the next line when the line is full. A number that does not fit, without its last blank, starts on a new line, also when the line is empty; past the last row everything moves up. | 13 | ✓ | ✓ |

#### 3. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PRINT-NUMBER** The number of TAB( and SPC( is 0 to 255; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13. | 22 | ✓ | ✓ |
| **R-PRINT-FORM** Nothing behind an operator is error 24. A wrong character is error 2, once the items before it are written. TAB( and SPC( stand only between the items: in an expression they are error 2. TAB without its bracket is a variable. PRINT# alone is error 24, a number behind it without a comma error 2, and one of no open file error 59. | 22 | ✓ | ✓ |

#### 4. USING: numbers

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PRINT-USING** A number is rounded to the field's decimals, a half away from 0, and stands at the right of the field, with a 0 in front of the point if there is room. A number that is too wide is written in full with `%` in front. `+` in front or behind and `-` behind the field give the sign its own place; `**` fills with stars, `$$` writes a `$`, a comma in front of the point groups by three. With `^^^^` the number has an exponent of two digits, and one column in front of the point is kept for the sign, unless the field has a `+` or `-`. | 144 | ✓ | ✓ |

#### 5. USING: texts

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PRINT-TEXT** `!` writes the first character, two `\` with n blanks in between n+2 characters, both filled up with blanks; `&` writes the whole text. Text of the format is written as it is, up to the first field that has no value left; with more values than fields the format starts again. Between values stands `;` or `,`, and one at the end keeps the line open. | 40 | ✓ | ✓ |

#### 6. USING: errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PRINT-BAD** No format or no value is error 24, no `;` behind the format error 2. A format without a field is error 5, after its text is written. A number for a text's field, the other way round, and a number as the format are error 13. A field of more than 24 columns is error 5. | 18 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kprt.py`](../../probes/basic/spec/kprt.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts on an empty screen in `SCREEN 0` at `WIDTH 40` without the function keys, whose texts are `a1` to `a10`; `A$` is `AB`, `A` 5, `A%` 3 and `V` -1. Afterwards it prints the error, `V`, `POS(0)`, `CSRLIN` and `LPOS(0)`, and a routine of our own copies the rows of the screen from video memory to the printer.
[Its results](../../evidence/KPR_run1.out) are compared with what the model in [`kprt_model.py`](../../probes/basic/spec/kprt_model.py) says must come out.
The cases, `[KPR PRINT 0]` and on:

- 0: `PRINT5`, 1: `PRINT-5`, 2: `PRINT0`, 3: `PRINT1.5`, 4: `PRINT-.5`, 5: `PRINT.001`, 6: `PRINT.01`, 7: `PRINT123456`, 8: `PRINT1E20`, 9: `PRINT1E-20`, 10: `PRINT123456789012345`, 11: `PRINT1234567.89`, 12: `PRINTA`, 13: `PRINTA%`, 14: `PRINT1/3`, 15: `PRINT1!/3`, 16: `PRINT&HFF`, 17: `PRINT-32768`, 18: `PRINT1E13`, 19: `PRINT1E14`, 20: `PRINT1E15`, 21: `PRINT&B101`, 22: `PRINT"ABC"`, 23: `PRINTA$`, 24: `PRINT""`, 25: `PRINT`, 26: `PRINT"A"+"B"`, 27: `PRINT1+2`, 28: `PRINT"A"="A"`, 29: `?5`, 30: `PRINT"UNCLOSED`
- 31: `PRINT1;2`, 32: `PRINT"A";"B"`, 33: `PRINT"A""B"`, 34: `PRINT1A$`, 35: `PRINTA$1`, 36: `PRINTA$A`, 37: `PRINT"A";`, 38: `PRINT"A";:PRINT"B"`, 39: `PRINT;`, 40: `PRINT;;5`, 41: `PRINT"A";;"B"`, 42: `PRINT5;`, 43: `PRINT"A"TAB(9)"B"`, 44: `PRINT"A"SPC(3)"B"`, 45: `PRINT(1)(2)`, 46: `PRINT1-2`, 47: `PRINT1;-2`, 48: `PRINT-1;-2`
- 49: `PRINT"A","B"`, 50: `PRINT"A","B","C"`, 51: `PRINT"A",`, 52: `PRINT"A",:PRINT"B"`, 53: `PRINT,"A"`, 54: `PRINT,,"A"`, 55: `PRINT,,,"A"`, 56: `PRINT"ABCDEFGHIJKLM","B"`, 57: `PRINT"ABCDEFGHIJKLMN","B"`, 58: `PRINT1,2,3`, 59: `WIDTH20:PRINT"A","B"`, 60: `WIDTH28:PRINT"A","B"`, 61: `WIDTH29:PRINT"A","B","C"`, 62: `WIDTH14:PRINT"A","B"`, 63: `WIDTH13:PRINT"A","B"`, 64: `WIDTH5:PRINT"A","B"`, 65: `PRINT"A",;"B"`
- 66: `PRINTTAB(5)"A"`, 67: `PRINTTAB(0)"A"`, 68: `PRINT"ABCDEF"TAB(3)"X"`, 69: `PRINT"ABC"TAB(3)"X"`, 70: `PRINTTAB(39)"A"`, 71: `PRINTTAB(40)"A"`, 72: `PRINTTAB(45)"A"`, 73: `PRINTTAB(90)"A"`, 74: `PRINTTAB(5)`, 75: `PRINTSPC(5)`, 76: `PRINTSPC(5);"A"`, 77: `PRINTSPC(45)"A"`, 78: `PRINTTAB(5.9)"A"`, 79: `PRINTSPC(2.9)"A"`, 80: `PRINTTAB(3)TAB(6)5`, 81: `PRINT"AB";:PRINTTAB(5)"X"`, 82: `WIDTH20:PRINTTAB(25)"A"`, 83: `WIDTH20:PRINTSPC(25)"A"`, 84: `PRINT"AB";:CLS:PRINTTAB(5)"X"`
- 85: `PRINTSTRING$(45,65)`, 86: `PRINTSTRING$(40,65)`, 87: `PRINTSTRING$(39,65);12`, 88: `PRINTSTRING$(37,65);12`, 89: `PRINTSTRING$(36,65);12`, 90: `PRINTSTRING$(38,65);5`, 91: `WIDTH5:PRINT12345`, 92: `WIDTH5:PRINT123`, 93: `WIDTH5:PRINT"ABCDEFG"`, 94: `WIDTH5:PRINT1234567`, 95: `PRINTSTRING$(40,65);:PRINT5`, 96: `PRINTSTRING$(38,65);-5`, 97: `LOCATE0,3:PRINT5;:LOCATE0,23:PRINT:PRINT`
- 98: `PRINTTAB(256)"A"`, 99: `PRINTTAB(-1)"A"`, 100: `PRINTTAB(-.9)"A"`, 101: `PRINTTAB(32767)"A"`, 102: `PRINTTAB(32768)"A"`, 103: `PRINTTAB(-32768)"A"`, 104: `PRINTTAB(-32769)"A"`, 105: `PRINTTAB("A")"A"`, 106: `PRINTTAB(A$)"A"`, 107: `PRINTTAB(1/0)"A"`, 108: `PRINTTAB(A%)"A"`, 109: `PRINTSPC(256)"A"`, 110: `PRINTSPC(-1)"A"`, 111: `PRINTSPC(-.9)"A"`, 112: `PRINTSPC(32767)"A"`, 113: `PRINTSPC(32768)"A"`, 114: `PRINTSPC(-32768)"A"`, 115: `PRINTSPC(-32769)"A"`, 116: `PRINTSPC("A")"A"`, 117: `PRINTSPC(A$)"A"`, 118: `PRINTSPC(1/0)"A"`, 119: `PRINTSPC(A%)"A"`
- 120: `PRINT)`, 121: `PRINT1)`, 122: `PRINT(1`, 123: `PRINT*2`, 124: `PRINT=1`, 125: `PRINT1+`, 126: `PRINTTAB()`, 127: `PRINTTAB`, 128: `PRINTTAB(1`, 129: `PRINTSPC()`, 130: `X=TAB(5)`, 131: `X=SPC(5)`, 132: `PRINT"A"+1`, 133: `PRINT1;*`, 134: `PRINT1,2)`, 135: `PRINT#`, 136: `PRINT"A":X`, 137: `PRINT1'5`, 138: `PRINT"A"+TAB(3)`, 139: `PRINT#1`, 140: `PRINT#0,5`, 141: `PRINT TO`
- 142: `PRINTUSING"###";42`, 143: `PRINTUSING"###";-42`, 144: `PRINTUSING"###";3.14159`, 145: `PRINTUSING"###";12345`, 146: `PRINTUSING"##.##";-42`, 147: `PRINTUSING"##.##";0`, 148: `PRINTUSING"##.##";.005`, 149: `PRINTUSING"##.##";-.5`, 150: `PRINTUSING"+###";0`, 151: `PRINTUSING"+###";3.14159`, 152: `PRINTUSING"+###";123.456`, 153: `PRINTUSING"+###";1E10`, 154: `PRINTUSING"###-";3.14159`, 155: `PRINTUSING"###-";.005`, 156: `PRINTUSING"###-";12345`, 157: `PRINTUSING"###-";99.995`, 158: `PRINTUSING"**###";.005`, 159: `PRINTUSING"**###";123.456`, 160: `PRINTUSING"**###";-.5`, 161: `PRINTUSING"**###";42`, 162: `PRINTUSING"$$###";123.456`, 163: `PRINTUSING"$$###";12345`, 164: `PRINTUSING"$$###";1E10`, 165: `PRINTUSING"$$###";-42`, 166: `PRINTUSING"**$###";12345`, 167: `PRINTUSING"**$###";-.5`, 168: `PRINTUSING"**$###";99.995`, 169: `PRINTUSING"**$###";0`, 170: `PRINTUSING"#####,";-.5`, 171: `PRINTUSING"#####,";1E10`, 172: `PRINTUSING"#####,";42`, 173: `PRINTUSING"#####,";3.14159`, 174: `PRINTUSING"##.##^^^^";1E10`, 175: `PRINTUSING"##.##^^^^";99.995`, 176: `PRINTUSING"##.##^^^^";-42`, 177: `PRINTUSING"##.##^^^^";.005`, 178: `PRINTUSING"#";99.995`, 179: `PRINTUSING"#";42`, 180: `PRINTUSING"#";0`, 181: `PRINTUSING"#";123.456`, 182: `PRINTUSING".##";42`, 183: `PRINTUSING".##";-42`, 184: `PRINTUSING".##";3.14159`, 185: `PRINTUSING".##";12345`, 186: `PRINTUSING"###.";-42`, 187: `PRINTUSING"###.";0`, 188: `PRINTUSING"###.";.005`, 189: `PRINTUSING"###.";-.5`, 190: `PRINTUSING"+.##";0`, 191: `PRINTUSING"+.##";3.14159`, 192: `PRINTUSING"+.##";123.456`, 193: `PRINTUSING"+.##";1E10`, 194: `PRINTUSING"-###";3.14159`, 195: `PRINTUSING"-###";.005`, 196: `PRINTUSING"-###";12345`, 197: `PRINTUSING"-###";99.995`, 198: `PRINTUSING"##,##";.005`, 199: `PRINTUSING"##,##";123.456`, 200: `PRINTUSING"##,##";-.5`, 201: `PRINTUSING"##,##";42`, 202: `PRINTUSING"X#Y";123.456`, 203: `PRINTUSING"X#Y";12345`, 204: `PRINTUSING"X#Y";1E10`, 205: `PRINTUSING"X#Y";-42`, 206: `PRINTUSING"##-+";12345`, 207: `PRINTUSING"##-+";-.5`, 208: `PRINTUSING"##-+";99.995`, 209: `PRINTUSING"##-+";0`, 210: `PRINTUSING"+##-";-.5`, 211: `PRINTUSING"+##-";1E10`, 212: `PRINTUSING"+##-";42`, 213: `PRINTUSING"+##-";3.14159`, 214: `PRINTUSING"**";1E10`, 215: `PRINTUSING"**";99.995`, 216: `PRINTUSING"**";-42`, 217: `PRINTUSING"**";.005`, 218: `PRINTUSING"$$";99.995`, 219: `PRINTUSING"$$";42`, 220: `PRINTUSING"$$";0`, 221: `PRINTUSING"$$";123.456`, 222: `PRINTUSING"**.#";42`, 223: `PRINTUSING"**.#";-42`, 224: `PRINTUSING"**.#";3.14159`, 225: `PRINTUSING"**.#";12345`, 226: `PRINTUSING"$$.##";-42`, 227: `PRINTUSING"$$.##";0`, 228: `PRINTUSING"$$.##";.005`, 229: `PRINTUSING"$$.##";-.5`, 230: `PRINTUSING"#.###^^^^";0`, 231: `PRINTUSING"#.###^^^^";3.14159`, 232: `PRINTUSING"#.###^^^^";123.456`, 233: `PRINTUSING"#.###^^^^";1E10`, 234: `PRINTUSING"##^^";3.14159`, 235: `PRINTUSING"##^^";.005`, 236: `PRINTUSING"##^^";12345`, 237: `PRINTUSING"##^^";99.995`, 238: `PRINTUSING"##^^^^^";.005`, 239: `PRINTUSING"##^^^^^";123.456`, 240: `PRINTUSING"##^^^^^";-.5`, 241: `PRINTUSING"##^^^^^";42`, 242: `PRINTUSING"+#.#^^^^";123.456`, 243: `PRINTUSING"+#.#^^^^";12345`, 244: `PRINTUSING"+#.#^^^^";1E10`, 245: `PRINTUSING"+#.#^^^^";-42`, 246: `PRINTUSING"#.#^^^^-";12345`, 247: `PRINTUSING"#.#^^^^-";-.5`, 248: `PRINTUSING"#.#^^^^-";99.995`, 249: `PRINTUSING"#.#^^^^-";0`, 250: `PRINTUSING"###%";-.5`, 251: `PRINTUSING"###%";1E10`, 252: `PRINTUSING"###%";42`, 253: `PRINTUSING"###%";3.14159`, 254: `PRINTUSING"#,###.##";1E10`, 255: `PRINTUSING"#,###.##";99.995`, 256: `PRINTUSING"#,###.##";-42`, 257: `PRINTUSING"#,###.##";.005`, 258: `PRINTUSING"**,";99.995`, 259: `PRINTUSING"**,";42`, 260: `PRINTUSING"**,";0`, 261: `PRINTUSING"**,";123.456`, 262: `PRINTUSING"**#,.#";42`, 263: `PRINTUSING"**#,.#";-42`, 264: `PRINTUSING"**#,.#";3.14159`, 265: `PRINTUSING"**#,.#";12345`, 266: `PRINTUSING"#^^^^";5`, 267: `PRINTUSING".##^^^^";5`, 268: `PRINTUSING"#^^^^";2`, 269: `PRINTUSING"**#^^^^";0`, 270: `PRINTUSING"**##^^^^";42`, 271: `PRINTUSING"$$#^^^^";42`, 272: `PRINTUSING"##.#^^^^";-.001`, 273: `PRINTUSING"#.##^^^^";-3`, 274: `PRINTUSING"#.##";-.001`, 275: `PRINTUSING"##";-.4`, 276: `PRINTUSING"$$#,###.##";1234.5`, 277: `PRINTUSING"**$#,###";-1234.5`, 278: `PRINTUSING".#";.95`, 279: `PRINTUSING".#";-.5`, 280: `PRINTUSING"#.#";-.5`, 281: `PRINTUSING"#,";1234`, 282: `PRINTUSING"+";5`, 283: `PRINTUSING"#+";-5`, 284: `PRINTUSING"+$$#";5`, 285: `PRINTUSING"+**#";5`
- 286: `PRINTUSING"!";"ABC"`, 287: `PRINTUSING"!";""`, 288: `PRINTUSING"!";"ABCDEF"`, 289: `PRINTUSING"&";"ABC"`, 290: `PRINTUSING"&";""`, 291: `PRINTUSING"&";"ABCDEF"`, 292: `PRINTUSING"\\";"ABC"`, 293: `PRINTUSING"\\";""`, 294: `PRINTUSING"\\";"ABCDEF"`, 295: `PRINTUSING"\ \";"ABC"`, 296: `PRINTUSING"\ \";""`, 297: `PRINTUSING"\ \";"ABCDEF"`, 298: `PRINTUSING"\   \";"ABC"`, 299: `PRINTUSING"\   \";""`, 300: `PRINTUSING"\   \";"ABCDEF"`, 301: `PRINTUSING"[!]";"ABC"`, 302: `PRINTUSING"[!]";""`, 303: `PRINTUSING"[!]";"ABCDEF"`, 304: `PRINTUSING"<&>";"ABC"`, 305: `PRINTUSING"<&>";""`, 306: `PRINTUSING"<&>";"ABCDEF"`, 307: `PRINTUSING"!!";"ABC"`, 308: `PRINTUSING"!!";""`, 309: `PRINTUSING"!!";"ABCDEF"`, 310: `PRINTUSING"!";"AB";"CD"`, 311: `PRINTUSING"!-&";"AB";"CD";"EF"`, 312: `PRINTUSING"#!";5;"AB"`, 313: `PRINTUSING"## ";1;2;3`, 314: `PRINTUSING"##";1,2`, 315: `PRINTUSING"##";1;`, 316: `PRINTUSING"##";1;:PRINT"X"`, 317: `PRINTUSING"_##";5`, 318: `PRINTUSING"_!!";"A"`, 319: `PRINTUSING"\ X";5`, 320: `PRINT"T:";USING"##";5`, 321: `PRINT1;USING"##";5`, 322: `PRINTUSINGA$;5`, 323: `PRINTUSING"#"+"#";5`, 324: `PRINTUSING"A#B#C";1`, 325: `PRINTUSING"A#B#C";1;2;3`
- 326: `PRINTUSING`, 327: `PRINTUSING"##"`, 328: `PRINTUSING"##";`, 329: `PRINTUSING"##",5`, 330: `PRINTUSING5;5`, 331: `PRINTUSING"";5`, 332: `PRINTUSING"abc";5`, 333: `PRINTUSING"AB##";`, 334: `PRINTUSING"!";5`, 335: `PRINTUSING"!";1/0`, 336: `PRINTUSING"##";"A"`, 337: `PRINTUSING"##";1X`, 338: `PRINTUSING"##";1/0`, 339: `PRINTUSINGSTRING$(24,35);5`, 340: `PRINTUSINGSTRING$(25,35);5`, 341: `PRINTUSING"##";1;"A"`, 342: `PRINTUSING"##"5`, 343: `PRINTUSING"##";1USING"#";2`
