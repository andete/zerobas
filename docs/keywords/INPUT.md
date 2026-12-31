<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no answers=JOOST|ABC|42|3,4|5,9|A,B -->

# `INPUT` — read a typed line into variables

> **Compared with the real machines:** no difference known.

## Summary

`INPUT` prints a prompt, waits for the user to type a line and press Enter, and puts what was typed into one or more
variables. `LINE INPUT` takes the whole line, commas and all, into one string. `INPUT$(n)` reads exactly `n` characters. This
page covers the keyboard forms; reading from a file, `INPUT #`, is part of file handling (see [`OPEN`](OPEN.md)).

## Syntax

```
INPUT ["<prompt>";] <variable>[,<variable>...]
LINE INPUT ["<prompt>";] <string variable>
INPUT$(<count>)
```

A variable may be an array element: `INPUT A(3)`.

## Details

### `INPUT`

- **The prompt is `? `.** With a prompt string and `;`, the string is printed
  first: `INPUT "Name";N$` shows `Name? `. A `,` in place of the `;` is
  `Syntax error`, for `INPUT` and `LINE INPUT` alike, and nothing is printed
  before the error.
- **One typed line feeds the whole list**, split at commas: `INPUT X,Y`
  answered `3,4` gives `X=3`, `Y=4`.
- **Numbers are read the way `VAL` reads them**: `1.5`, `40000`, `1E3`,
  `-.025`, `&H10` (16) and `1D2` (100) all work. Blanks inside a number are
  ignored (`1 2` is 12). Only blanks may follow the number; `1-2` or `ABC` gets
  `?Redo from start`, and the whole statement starts again: its prompt is
  shown again (`Name? `, or `? ` when it has none) and every variable is read
  again. The values in front of the mistake have been stored by then, and the wrong one as the digits it starts with, or 0.
  An empty field is 0. A number too large for its variable is `Overflow` (6) instead.
- **Too few values**: when the line ends before the list does, the next value
  is asked for with `?? ` on a line of its own, again for as long as values are missing:
  `INPUT X,Y,Z` answered `1`, `2`, `3` on three lines gives 1, 2 and 3. A bad
  value on a `??` line is `?Redo from start` for the whole statement.
- **Too many values**: the extra ones are dropped with `?Extra ignored`, and
  the program carries on with what fitted.
- **Strings**: leading blanks are dropped, blanks inside and at the end are
  kept up to the next comma. Blanks at the end of the typed line are lost. A field in quotes is taken exactly as written,
  commas and blanks included: `"A,B"` gives `A,B`.
- **The names of the variables are read after the answer.** `INPUT` without a name, or `INPUT 5`, first asks and then gives its `Syntax error`; after
  RETURN alone there is no error at all.
- **It works at the prompt too**, not only in a program.
- **Editing the answer** with the cursor keys, even across two screen rows,
  works as at the prompt.
- **RETURN alone**, or only blanks, ends the statement, and the variables that are left keep their values.
- **Ctrl-STOP** or Ctrl-C stops the program with `Break in <line>`, and the variable keeps its value; `CONT` asks the question again. With a `STOP` trap set
  ([`ON STOP GOSUB`](../concepts/interrupts-and-traps.md)) it doesn't stop: the answer counts as empty, so the variables keep their values, and the handler runs. ([results](../../evidence/brkcont_probe.out))

### `LINE INPUT`

- **The whole line goes into one string**, with its commas and its leading
  blanks: typed ` A,B C`, the variable holds ` A,B C`. The blanks at the end are lost.
- **RETURN alone** makes the string empty.
- **No `? ` is printed** — the example shows it.
- **The variable must be a string**: `LINE INPUT A` is `Type mismatch`
  (error 13).

### `INPUT$(n)`

- **Reads exactly `n` characters** (a function key gives all those of its text) and returns them as a string. The keys are not
  shown on the screen.
- `n` is 1 to 255. `INPUT$(0)`, `INPUT$(256)` and `INPUT$(-1)` are
  `Illegal function call` (error 5), a string count is `Type mismatch` (13)
  and a count outside the integer range is `Overflow` (6).
- **Ctrl-STOP** stops the program, and `CONT` then answers `Can't CONTINUE`. With a `STOP` trap it is a key as any other, `CHR$(3)`, as CTRL+C always
  is, and the handler runs after the statement.
- `INPUT$(n,#f)` (the `#` is optional) reads from an open file instead. The file is looked at before the closing bracket.

## Example

```
10 INPUT "Name";N$
20 INPUT A
30 INPUT X,Y
40 INPUT B
50 LINE INPUT L$
60 PRINT N$;A;X+Y;B;L$
RUN
Name? JOOST
? ABC
?Redo from start
? 42
? 3,4
? 5,9
?Extra ignored
A,B
JOOST 42  7  5 A,B
```

The replies typed were `JOOST`, `ABC`, `42`, `3,4`, `5,9` and `A,B`, each
followed by Enter. `ABC` is not a number, so line 20 asks again; `5,9` is one
value too many for line 40.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_input.out)).

## Differences from the reference

None known. From the keyboard 226 cases give the same screens as on the VG-8020 (below). From a file 141 files with blanks, line ends, commas and quotes in every place give the same items as on the CF-3300 and
the NMS 8250 ([measured](../../evidence/inplf_probe.out)).

A line feed inside a number stays, and `VAL` decides: `12<LF>3` is read as 123, but `&H1F<LF>A` as 31 ([inputlf.bas](../../probes/basic/answers/inputlf.bas)).

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer
- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines
- [Variables](../concepts/variables.md) — names, types, arrays, and where they live

## In zerobas

- `inp_console` and `lin_console` in [basic/input.asm](../../basic/input.asm): the prompt, the question,
  `?Redo from start` / `?Extra ignored`, and `LINE INPUT`.
- `rdi_start` in [basic/read.asm](../../basic/read.asm) is the loop over the variables, shared with [`READ`](READ.md);
  `data_item` in [basic/data.asm](../../basic/data.asm) finds the next item in the typed line.
- The BIOS reads the line: `QINLIN` for `INPUT`, which prints the `? `, and `INLIN` for `LINE INPUT`
  ([evidence/linein_probe.out](../../evidence/linein_probe.out)).
- `ex_input` / `ex_line` in [basic/files.asm](../../basic/files.asm) pick the
  keyboard or the file form; `file_item` in [basic/fileitem.asm](../../basic/fileitem.asm) reads one number, string or
  line from any device into the line buffer.
- From a disk file, each byte comes from the disk ROM through the hook `H.INDS` (`$FE8A`).

The tests are `make prstrfn-acceptance inpredo-acceptance inputcont-acceptance casrbrk-acceptance input-acceptance inputary-acceptance inputdn-acceptance iscntc-acceptance wszero-acceptance screditor-acceptance kwsweep`.

## Not measured

- `INPUT #` and `LINE INPUT #`: [`OPEN`](OPEN.md) has them.
- Ctrl-STOP during an answer: above.
- `INPUT$(n,#f)` with a file that is open: [`OPEN`](OPEN.md) has it, and [`inputd_order.bas`](../../probes/basic/answers/inputd_order.bas) the order of its errors.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/input_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/input_rules.py --write` -->

**15 rules; 15 hold on the reference. Of the 481 recorded outputs (what the screen shows from RUN on, in rows): 481 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. INPUT

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-INPUT-PROMPT** INPUT writes the text between quotes, when there is one, and then a question mark and a blank, where the cursor is. After the answer the cursor is on the next row. | 13 | ✓ | ✓ |
| **R-INPUT-LIST** The variables get the parts of the answer between its commas, from left to right, so INPUT I,A(I) works. An empty part is 0 or an empty string. When the answer is too short, ?? asks for the rest, and the parts that are too many are dropped with ?Extra ignored. A comma at the end has an empty part behind it. | 17 | ✓ | ✓ |
| **R-INPUT-EMPTY** RETURN alone, or only blanks, ends the statement: the variables that had no answer yet keep their values. | 7 | ✓ | ✓ |
| **R-INPUT-DIRECT** Both statements work at the prompt too. | 9 | ✓ | ✓ |

#### 2. The answer

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-INPUT-NUMBER** A number is written as in a program, with a sign, E or D, or with &H, &O or &B and no sign, and %, ! or # behind it; blanks do not count. It is stored as an assignment does it: a variable with % gets it cut to a whole number. | 37 | ✓ | ✓ |
| **R-INPUT-OVERFLOW** A number too large for its variable is error 6 (Overflow), and the variable keeps its value. | 6 | ✓ | ✓ |
| **R-INPUT-REDO** Anything else in the place of a number gives ?Redo from start: the prompt comes again and all the variables have to be answered again. The parts before the mistake have been stored, and the wrong one as the digits it starts with, or 0. A & with nothing behind it is error 2 instead. | 22 | ✓ | ✓ |
| **R-INPUT-STRING** A string is what stands between the commas, without the blanks in front and those at the end of the line. Between quotes it can have commas and blanks. A quote farther on is a character like any other, and something other than blanks behind the second quote gives ?Redo from start. Without a second quote the text goes on to the end of the line. | 24 | ✓ | ✓ |
| **R-INPUT-EDIT** The keys of the screen editor work, and the answer may be longer than a row. It begins where the cursor was behind the prompt. | 7 | ✓ | ✓ |

#### 3. LINE INPUT

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-INPUT-LINE** LINE INPUT writes its text without a question mark and puts the whole line in the string, with its commas, quotes and blanks in front; the blanks at the end are lost. RETURN alone makes the string empty. | 16 | ✓ | ✓ |
| **R-INPUT-LINEFORM** It takes one string variable, looked at after the text is written and before the answer: a number variable is error 13 (Type mismatch), other wrong forms error 2 (Syntax error). What stands behind the variable is an error after the answer. | 12 | ✓ | ✓ |

#### 4. INPUT$(n)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-INPUT-KEYS** INPUT$ waits for n keys and gives them as they are, RETURN and ESC too. The screen does not show them. The keys behind them stay for the next one who reads. | 10 | ✓ | ✓ |
| **R-INPUT-KEYSFORM** The number is cut to a whole one, 1 to 255; others are error 5 (Illegal function call), above 32767 error 6 (Overflow), a string is error 13 (Type mismatch). With a file behind it, the file is looked at before the closing bracket: error 52 (Bad file number) above MAXFILES, error 59 (File not OPEN) when it is not open. | 17 | ✓ | ✓ |

#### 5. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-INPUT-FORM** The names are only read when the answer is there, so a wrong statement asks first. A text between quotes without a ; behind it is error 2 (Syntax error) at once. | 17 | ✓ | ✓ |
| **R-INPUT-LATE** The variables in front of a mistake have been stored. The mistake is an error as in an assignment: a wrong name is error 2 (Syntax error), an element that is not there error 9 (Subscript out of range). | 12 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kinp.py`](../../probes/basic/spec/kinp.py) types a short program at the first prompt of a Philips VG-8020 and of zerobas, both without a disk, starts it and types the answers. `⏎` stands for the Return key, `>` marks an answer with Return behind it, and `~` keys without one. What is kept: the rows of the screen from `RUN` on.
[Its results](../../evidence/KIN_run1.out) are compared with what the model in [`kinp_model.py`](../../probes/basic/spec/kinp_model.py) says must come out.
The cases, `[KIN INPUT 0]` and on:

- 0: `['10 INPUT A', '20 PRINT A', 'RUN', '>5']`, 1: `['10 INPUT "N";A', '20 PRINT A', 'RUN', '>5']`, 2: `['10 INPUT "";A', '20 PRINT A', 'RUN', '>5']`, 3: `['10 INPUT "N?";A', '20 PRINT A', 'RUN', '>5']`, 4: `['10 INPUT "N" ; A', '20 PRINT A', 'RUN', '>5']`, 5: `['10 INPUT"N";A', '20 PRINT A', 'RUN', '>5']`, 6: `['10 PRINT "x";:INPUT A', '20 PRINT A', 'RUN', '>5']`, 7: `['10 PRINT "x":INPUT "N";A', '20 PRINT A', 'RUN', '>5']`, 8: `['10 PRINT "x";:INPUT "N";A', '20 PRINT A', 'RUN', '>5']`, 9: `['10 IF 1 THEN INPUT A', '20 PRINT A', 'RUN', '>5']`, 10: `['10 INPUT A:PRINT 1', '20 PRINT A', 'RUN', '>5']`, 11: `['10 INPUT "a prompt that is longer than one row of the screen";A', '20 PRINT A', 'RUN', '>5']`, 12: `['10 INPUT A:PRINT POS(0)', 'RUN', '>5']`
- 13: `['10 INPUT A,B', '20 PRINT A;B', 'RUN', '>3,4']`, 14: `['10 INPUT A,B', '20 PRINT A;B', 'RUN', '>3', '>4']`, 15: `['10 INPUT A,B,C', '20 PRINT A;B;C', 'RUN', '>1', '>2', '>3']`, 16: `['10 INPUT A,B,C', '20 PRINT A;B;C', 'RUN', '>1', '>2,3']`, 17: `['10 INPUT A,B', '20 PRINT A;B', 'RUN', '>3,4,5']`, 18: `['10 INPUT A,B', '20 PRINT A;B', 'RUN', '>3,4,']`, 19: `['10 INPUT A', '20 PRINT A', 'RUN', '>3,4']`, 20: `['10 INPUT A$,B', '20 PRINT A$;B', 'RUN', '>x,4']`, 21: `['10 INPUT A$,B$', '20 PRINT A$;B$', 'RUN', '>x', '>y,z']`, 22: `['10 INPUT "N";A,B', '20 PRINT A;B', 'RUN', '>3', '>4']`, 23: `['10 INPUT A,B', '20 PRINT A;B', 'RUN', '>3,']`, 24: `['10 INPUT A,B', '20 PRINT A;B', 'RUN', '>,4']`, 25: `['10 INPUT A,B,C', '20 PRINT A;B;C', 'RUN', '>1,,3']`, 26: `['10 INPUT A$,B$', '20 PRINT "<";A$;B$;">"', 'RUN', '>,']`, 27: `['10 INPUT I,A(I)', '20 PRINT A(2)', 'RUN', '>2,7']`, 28: `['10 INPUT A,A', '20 PRINT A', 'RUN', '>2,7']`, 29: `['10 INPUT A(3)', '20 PRINT A(3)', 'RUN', '>7']`
- 30: `['5 A=7', '10 INPUT A', '20 PRINT A', 'RUN', '>']`, 31: `['5 A$="x"', '10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>']`, 32: `['5 A=7:B=8', '10 INPUT A,B', '20 PRINT A;B', 'RUN', '>1', '>']`, 33: `['5 A=7:B=8', '10 INPUT A,B', '20 PRINT A;B', 'RUN', '>']`, 34: `['5 A=7', '10 INPUT A', '20 PRINT A', 'RUN', '> ']`, 35: `['5 A$="x"', '10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>   ']`, 36: `['5 A=7:B=8', '10 INPUT A,B', '20 PRINT A;B', 'RUN', '>,']`
- 37: `['10 INPUT A', '20 PRINT A', 'RUN', '>-5']`, 38: `['10 INPUT A', '20 PRINT A', 'RUN', '>+5']`, 39: `['10 INPUT A', '20 PRINT A', 'RUN', '>1.5']`, 40: `['10 INPUT A', '20 PRINT A', 'RUN', '>.5']`, 41: `['10 INPUT A', '20 PRINT A', 'RUN', '>5.']`, 42: `['10 INPUT A', '20 PRINT A', 'RUN', '>1E3']`, 43: `['10 INPUT A', '20 PRINT A', 'RUN', '>1e3']`, 44: `['10 INPUT A', '20 PRINT A', 'RUN', '>1D2']`, 45: `['10 INPUT A', '20 PRINT A', 'RUN', '>1E']`, 46: `['10 INPUT A', '20 PRINT A', 'RUN', '>1E+']`, 47: `['10 INPUT A', '20 PRINT A', 'RUN', '>1E-2']`, 48: `['10 INPUT A', '20 PRINT A', 'RUN', '>&H10']`, 49: `['10 INPUT A', '20 PRINT A', 'RUN', '>&hff']`, 50: `['10 INPUT A', '20 PRINT A', 'RUN', '>&HFFFF']`, 51: `['10 INPUT A', '20 PRINT A', 'RUN', '>&O17']`, 52: `['10 INPUT A', '20 PRINT A', 'RUN', '>&B101']`, 53: `['10 INPUT A', '20 PRINT A', 'RUN', '>&H']`, 54: `['10 INPUT A', '20 PRINT A', 'RUN', '>1 2']`, 55: `['10 INPUT A', '20 PRINT A', 'RUN', '> 5 ']`, 56: `['10 INPUT A', '20 PRINT A', 'RUN', '>- 5']`, 57: `['10 INPUT A', '20 PRINT A', 'RUN', '>--5']`, 58: `['10 INPUT A', '20 PRINT A', 'RUN', '>0']`, 59: `['10 INPUT A', '20 PRINT A', 'RUN', '>40000']`, 60: `['10 INPUT A', '20 PRINT A', 'RUN', '>123456789012345']`, 61: `['10 INPUT A', '20 PRINT A', 'RUN', '>1E62']`, 62: `['10 INPUT A', '20 PRINT A', 'RUN', '>1E-64']`, 63: `['10 INPUT A', '20 PRINT A', 'RUN', '>5%']`, 64: `['10 INPUT A', '20 PRINT A', 'RUN', '>5!']`, 65: `['10 INPUT A', '20 PRINT A', 'RUN', '>5#']`, 66: `['10 INPUT A', '20 PRINT A', 'RUN', '>&H1.5']`, 67: `['10 INPUT A%', '20 PRINT A%', 'RUN', '>5']`, 68: `['10 INPUT A%', '20 PRINT A%', 'RUN', '>1.9']`, 69: `['10 INPUT A%', '20 PRINT A%', 'RUN', '>-1.9']`, 70: `['10 INPUT A%', '20 PRINT A%', 'RUN', '>32767']`, 71: `['10 INPUT A%', '20 PRINT A%', 'RUN', '>&HFFFF']`, 72: `['10 INPUT A!', '20 PRINT A!', 'RUN', '>1.2345678']`, 73: `['10 INPUT A#', '20 PRINT A#', 'RUN', '>1.2345678901234567']`
- 74: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A%', '20 PRINT A%', 'RUN', '>32768']`, 75: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A%', '20 PRINT A%', 'RUN', '>-32769']`, 76: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A', '20 PRINT A', 'RUN', '>1E63']`, 77: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A', '20 PRINT A', 'RUN', '>1E99']`, 78: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A', '20 PRINT A', 'RUN', '>&H10000']`, 79: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A%', '20 PRINT A%', 'RUN', '>1E63']`
- 80: `['10 INPUT A', '20 PRINT A', 'RUN', '>ABC', '>5']`, 81: `['10 INPUT A', '20 PRINT A', 'RUN', '>5X', '>5']`, 82: `['10 INPUT A', '20 PRINT A', 'RUN', '>5-', '>5']`, 83: `['10 INPUT A', '20 PRINT A', 'RUN', '>1-2', '>5']`, 84: `['10 INPUT A', '20 PRINT A', 'RUN', '>1/3', '>5']`, 85: `['10 INPUT A', '20 PRINT A', 'RUN', '>5 X', '>5']`, 86: `['10 INPUT A', '20 PRINT A', 'RUN', '>"5"', '>5']`, 87: `['10 INPUT A', '20 PRINT A', 'RUN', '>&HG', '>5']`, 88: `['10 INPUT A', '20 PRINT A', 'RUN', '>5.5.5', '>5']`, 89: `['10 INPUT A', '20 PRINT A', 'RUN', '>5;6', '>5']`, 90: `['10 INPUT A', '20 PRINT A', 'RUN', '>=5', '>5']`, 91: `['10 INPUT A', '20 PRINT A', 'RUN', '>(5)', '>5']`, 92: `['10 INPUT A', '20 PRINT A', 'RUN', '>$', '>5']`, 93: `['10 INPUT A', '20 PRINT A', 'RUN', '>--', '>5']`, 94: `['10 INPUT "N";A', '20 PRINT A', 'RUN', '>x', '>5']`, 95: `['10 INPUT A,B', '20 PRINT A;B', 'RUN', '>1,x', '>3,4']`, 96: `['10 INPUT A,B', '20 PRINT A;B', 'RUN', '>1', '>x', '>3', '>4']`, 97: `['10 INPUT A', '20 PRINT A', 'RUN', '>x', '>y', '>5']`, 98: `['10 INPUT A,B', '20 PRINT A;B', 'RUN', '>x,1', '>3', '>4']`, 99: `['5 A=7:B=8', '10 INPUT A,B', '20 PRINT A;B', 'RUN', '>1,x', '>']`, 100: `['10 INPUT A', '20 PRINT A', 'RUN', '>5x,6', '>7']`, 101: `['10 INPUT A$,B', '20 PRINT A$;B', 'RUN', '>"a"b,5', '>c,6']`
- 102: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>AB']`, 103: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>ab']`, 104: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '> AB']`, 105: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>AB ']`, 106: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>A B']`, 107: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>"A,B"']`, 108: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>" A "']`, 109: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '> "A"']`, 110: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>"A" ']`, 111: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>A"B']`, 112: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>"AB']`, 113: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>""']`, 114: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>A,B']`, 115: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>A:B']`, 116: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>A;B']`, 117: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>5']`, 118: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', ">'x"]`, 119: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>REM']`, 120: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>A"B,C"']`, 121: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>"A,B']`, 122: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>?']`, 123: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>"A"B', '>C']`, 124: `['10 INPUT A$,B$', '20 PRINT "<";A$;">";B$', 'RUN', '>AB , C']`, 125: `['10 INPUT A$,B$', '20 PRINT "<";A$;">";B$', 'RUN', '>"AB " ,C']`
- 126: `['10 INPUT A', '20 PRINT A', 'RUN', '~12\x083\r']`, 127: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '~AB\x1dC\r']`, 128: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '~AB\x1d\x12C\r']`, 129: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '~AB\x7f\x1d\x1d\x7f\r']`, 130: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '~AB\x15CD\r']`, 131: `['10 INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>abcdefghijabcdefghijabcdefghijabcdefghijabcdefghij']`, 132: `['10 INPUT "N";A$', '20 PRINT "<";A$;">"', 'RUN', '~AB\x1d\x1d\x1d\x1dX\r']`
- 133: `['10 INPUT', 'RUN']`, 134: `['10 INPUT,A', 'RUN']`, 135: `['10 INPUT;A', 'RUN']`, 136: `['10 INPUT 5', 'RUN']`, 137: `['10 INPUT "N"', 'RUN']`, 138: `['10 INPUT "N",A', 'RUN']`, 139: `['10 INPUT "N"A', 'RUN']`, 140: `['10 INPUT ("N");A', 'RUN']`, 141: `['10 INPUT(A)', 'RUN']`, 142: `['10 INPUT A$;B', 'RUN']`, 143: `['10 INPUT=1', 'RUN']`, 144: `['10 INPUT ?', 'RUN']`, 145: `['10 INPUT PRINT', 'RUN']`, 146: `['10 INPUT -A', 'RUN']`, 147: `['10 INPUT A(11)', 'RUN']`, 148: `['10 INPUT A("x")', 'RUN']`, 149: `['10 INPUT A(1/0)', 'RUN']`
- 150: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT "N";', 'RUN']`, 151: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A,', '20 PRINT A', 'RUN', '>5']`, 152: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A B', '20 PRINT A', 'RUN', '>5']`, 153: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A;B', '20 PRINT A', 'RUN', '>5']`, 154: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A,5', '20 PRINT A', 'RUN', '>5,6']`, 155: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A,A(11)', '20 PRINT A', 'RUN', '>5,6']`, 156: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A,', '20 PRINT A', 'RUN', '>5,6']`, 157: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A X', '20 PRINT A', 'RUN', '>x', '>5']`, 158: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT 5', '20 PRINT 1', 'RUN', '>']`, 159: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT', '20 PRINT 1', 'RUN', '>']`, 160: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT 5', '20 PRINT 1', 'RUN', '>3']`, 161: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 INPUT A;B', '20 PRINT 1', 'RUN', '>']`
- 162: `['INPUT A']`, 163: `['INPUT']`, 164: `['INPUT "N";A']`, 165: `['LINE INPUT A$']`, 166: `['LINE INPUT']`, 167: `['PRINT 1:INPUT A']`, 168: `['INPUT 5']`, 169: `['INPUT A:PRINT A', '>5']`, 170: `['LINE INPUT "N";A$:PRINT A$', '>x']`
- 171: `['10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>AB']`, 172: `['10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '> A,B C ']`, 173: `['10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>"A"']`, 174: `['10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>']`, 175: `['10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '> ']`, 176: `['10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>a:b']`, 177: `['10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>5']`, 178: `['10 LINE INPUT "N";A$', '20 PRINT "<";A$;">"', 'RUN', '>x']`, 179: `['10 LINEINPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>x']`, 180: `['5 A$="x"', '10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>']`, 181: `['10 PRINT "x";:LINE INPUT "N";A$', '20 PRINT "<";A$;">"', 'RUN', '>y']`, 182: `['10 LINE INPUT A$(2)', '20 PRINT A$(2)', 'RUN', '>y']`, 183: `['10 LINE INPUT A$:PRINT POS(0)', 'RUN', '>y']`, 184: `['10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '~AB\x08C\r']`, 185: `['10 LINE INPUT A$', '20 PRINT "<";A$;">"', 'RUN', '>abcdefghijabcdefghijabcdefghijabcdefghijabcdefghij']`, 186: `['10 LINE INPUT "";A$', '20 PRINT "<";A$;">"', 'RUN', '>x']`
- 187: `['10 LINE INPUT', 'RUN']`, 188: `['10 LINE INPUT A', 'RUN']`, 189: `['10 LINE INPUT "N"', 'RUN']`, 190: `['10 LINE INPUT "N",A$', 'RUN']`, 191: `['10 LINE INPUT 5', 'RUN']`, 192: `['10 LINE INPUT;A$', 'RUN']`, 193: `['10 LINE INPUT(A$)', 'RUN']`, 194: `['10 LINE INPUT "N";A', 'RUN']`, 195: `['10 LINE INPUT A$(11)', 'RUN']`, 196: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 LINE INPUT A$,B$', '20 PRINT "<";A$;">"', 'RUN', '>x']`, 197: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 LINE INPUT A$ X', '20 PRINT "<";A$;">"', 'RUN', '>x']`, 198: `['1 ON ERROR GOTO 90', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', '10 LINE INPUT "N";', 'RUN']`
- 199: `['10 A$=INPUT$(1)', '20 PRINT A$', 'RUN', '~x']`, 200: `['10 A$=INPUT$(3)', '20 PRINT A$', 'RUN', '~xyz']`, 201: `['10 A$=INPUT$(3)', '20 PRINT ASC(A$);ASC(MID$(A$,2));ASC(MID$(A$,3))', 'RUN', '~\r\x1b\x08']`, 202: `['10 PRINT INPUT$(1);INPUT$(2)', 'RUN', '~abc']`, 203: `['10 PRINT LEN(INPUT$(2.9))', 'RUN', '~abc']`, 204: `['10 PRINT INPUT$(2)', 'RUN', '~abc']`, 205: `['10 PRINT "x";INPUT$(1)', 'RUN', '~a']`, 206: `['10 PRINT ASC(INPUT$(1))', 'RUN', '~,']`, 207: `['10 PRINT ASC(INPUT$(1))', 'RUN', '~\x82']`, 208: `['10 PRINT INPUT $(1)', 'RUN', '~a']`
- 209: `['10 PRINT INPUT$(0)', 'RUN']`, 210: `['10 PRINT INPUT$(256)', 'RUN']`, 211: `['10 PRINT INPUT$(-1)', 'RUN']`, 212: `['10 PRINT INPUT$(.9)', 'RUN']`, 213: `['10 PRINT INPUT$(32768)', 'RUN']`, 214: `['10 PRINT INPUT$("A")', 'RUN']`, 215: `['10 PRINT INPUT$(1/0)', 'RUN']`, 216: `['10 PRINT INPUT$()', 'RUN']`, 217: `['10 PRINT INPUT$(1,1)', 'RUN']`, 218: `['10 PRINT INPUT$(1,#1)', 'RUN']`, 219: `['10 PRINT INPUT$(1,)', 'RUN']`, 220: `['10 PRINT INPUT$(1,2,3)', 'RUN']`, 221: `['10 PRINT INPUT$', 'RUN']`, 222: `['10 INPUT$(1)', 'RUN']`, 223: `['10 PRINT INPUT$(1', 'RUN']`, 224: `['10 PRINT INPUT', 'RUN']`, 225: `['10 PRINT 1+INPUT$(0)', 'RUN']`
