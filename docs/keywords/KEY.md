<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `KEY` — function-key texts and the function-key line

> **Compared with the real machines:** no difference known.

## Summary

Each of the ten function keys types a text when it is pressed: F1 types `color `, F5 types `run` and Enter, and so on.
`KEY n,text` changes the text of key n, `KEY LIST` prints all ten, and `KEY ON` / `KEY OFF` show or hide the line at the
bottom of the screen that labels F1 to F5.

## Syntax

```
KEY <n>, <string>
KEY LIST
KEY ON
KEY OFF
```

`n` is 1 to 10. `KEY(n) ON`, `KEY(n) OFF` and `KEY(n) STOP` are a different
statement: they control the function-key interrupt used by `ON KEY GOSUB`
([interrupts and traps](../concepts/interrupts-and-traps.md)).

## Details

- **The ten texts at power-on**:

  | key | text | key | text |
  |---|---|---|---|
  | F1 | `color ` | F6 | `color 15,4,4` + Enter |
  | F2 | `auto ` | F7 | `cload"` |
  | F3 | `goto ` | F8 | `cont` + Enter |
  | F4 | `list ` | F9 | `list.` + Enter + two cursor-ups |
  | F5 | `run` + Enter | F10 | form feed (`CHR$(12)`) + `run` + Enter |

  A Japanese machine, such as the CF-3300, has `color 15,4,7` on F6.
- **`KEY n,text` keeps at most 15 characters**; a longer text is cut. An empty
  text is allowed. The new text is what the key types from then on, and when
  the function-key line is on in a text screen it is redrawn at once.
- **`KEY LIST` prints the ten texts, one per line**, all 16 cells of each, with control characters shown as blanks: F10's form feed shows as a leading space.
- **The function-key line** shows the first characters of F1 to F5 on the
  bottom row. It is on at power-on. While it is on, that row is not part of
  the text screen: scrolling stops at row 22 and `LOCATE 0,23` lands on row 22.
  After `KEY OFF` the row is free again and both reach row 23.
- **Holding SHIFT shows F6 to F10 instead**, whenever BASIC is waiting for a
  key or checking for one: at the prompt, in `INPUT`, `LINE INPUT` and
  `INPUT$`, and in an `INKEY$` loop. A program busy with something else does
  not switch it; letting go of SHIFT switches back. Under `KEY OFF` nothing
  is drawn. `PEEK(&HFBCD)` reads 0 while F6 to F10 are shown, 1 otherwise.
- **The line stays put** across [`CLS`](CLS.md), `SCREEN 0` and a
  [`WIDTH`](WIDTH.md) change, appears in `SCREEN 1` too, and follows the width:
  at `WIDTH 40` each label is 7 characters on an 8-column pitch, and narrower
  widths shrink them.

### Errors

| you write | you get |
|---|---|
| `KEY 0,"A"`, `KEY 11,"A"`, `KEY -1,"X"` | error 5, `Illegal function call` |
| `KEY 1,"AB"+CHR$(0)+"CD"` | error 5, `Illegal function call`; the `AB` is written over the old text, whose rest stays |
| `KEY 1,5`, `KEY "A","B"` | error 13, `Type mismatch` |
| `KEY 1` (no text) | error 2, `Syntax error` |
| `KEY LIST 1`, `KEY ON 1`, `KEY OFF 1`, `KEY 1,"A",1` | error 2, `Syntax error`, after the statement is done |
| `KEY` on its own, `KEY 1,` | error 24, `Missing operand` |

## Example

```
10 KEY 1,"HELLO"
20 KEY LIST
30 ON ERROR GOTO 50
40 KEY 11,"X":END
50 PRINT "Error";ERR:RESUME NEXT
RUN
HELLO
auto
goto
list
run
color 15,4,4
cload"
cont
list.
 run
Error 5
```

The last `run` is F10's, whose first character is a form feed that
`KEY LIST` shows as a blank. Line 10 also changes the F1 label on the
function-key line, which is not part of the output shown here.
The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_key.out)).

## Differences from the reference

None known.

## On MSX2 and up

The same statement ([measured](../../evidence/keystmt2_probe.out)):

- Above `WIDTH 40` the line is laid out over the whole width: at `WIDTH 80`
  the labels are 15 characters on a 16-column pitch.
- Two texts differ at the start: F6 is `color 15,4,7` on a Japanese machine,
  whose border starts white, and F7 is `load"` on the MSX2+ and the turbo R.
- `KEY(1),"HELLO"` is error 2: a bracket behind `KEY` belongs to the trap, `KEY(1) ON` ([measured](../../probes/basic/answers/keys_and_ports.bas)).
- In `SCREEN 2` and up nothing is drawn, but `KEY ON` and `KEY OFF` still
  count: the line appears, or stays away, at the next text screen.
- `KEY ON` draws the line through the sub-ROM's own entry (`$011D`).

## Related concepts

- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements
- [How the ROMs fit together](../concepts/rom-layout.md)
- [The screen editor](../concepts/screen-editor.md) — typing, fixing and re-entering lines
- [Screen modes](../concepts/screen-modes.md) — what each `SCREEN` mode is

## In zerobas

`ex_key` in [basic/key.asm](../../basic/key.asm) reads the statement, and `key_text` there stores the text; `key_list` in [basic/screen.asm](../../basic/screen.asm) prints `KEY LIST`. The ten default texts and
the line itself are the BIOS's: [`INIFNK`](../bios/INIFNK.md), [`DSPFNK`](../bios/DSPFNK.md), [`ERAFNK`](../bios/ERAFNK.md) and
[`FNKSB`](../bios/FNKSB.md). SHIFT is followed by [`CHSNS`](../bios/CHSNS.md).

The tests are `make keystr-acceptance kwsweep keylist-acceptance keystmt2-acceptance keyshift-acceptance keyrepaint-acceptance statesweep-acceptance`.

## Not measured

- The texts at power-on and the second five with SHIFT: [`keylist_probe`](../../evidence/keylist_probe.py) has those.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/key_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/key_rules.py --write` -->

**6 rules; 6 hold on the reference. Of the 637 recorded outputs (each case's error, V, the columns and the row, the paper, and the screen): 637 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The text

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-KEY-TEXT** KEY n,text keeps the first 15 characters as the text of function key n, and shows it at once when the line with the keys is on. A CHR$(0) in those 15 is error 5: what stands before it is written over the old text, whose rest stays. | 20 | ✓ | ✓ |
| **R-KEY-NUMBER** n is cut to a whole number and is 1 to 10; other numbers from -32768 to 32767 are error 5, those outside error 6, a string error 13. | 17 | ✓ | ✓ |

#### 2. The line with the keys

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-KEY-LINE** KEY ON shows the texts of keys 1 to 5 in the last row and KEY OFF empties it, also when the line is off already. Each text gets (WIDTH + 1) \ 5 columns, one of them a blank; codes below 32 and 127 are blanks. The cursor goes up with the rest when it is in that row. In SCREEN 2 the setting counts from the next text screen on. | 25 | ✓ | ✓ |

#### 3. KEY LIST

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-KEY-LIST** It writes the ten texts, each as 16 characters and a new line, with a blank for codes below 32 and for 127. | 8 | ✓ | ✓ |

#### 4. What is missing or too much

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-KEY-FORM** Nothing behind KEY or behind the comma is error 24, no comma or no number error 2. Anything behind the text, ON, OFF or LIST is error 2, after the statement is done. | 16 | ✓ | ✓ |

#### 5. Which error

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-KEY-ORDER** n is checked before the text is worked out: KEY 11,1/0 is error 5. | 5 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kprt.py`](../../probes/basic/spec/kprt.py) runs all cases in BASIC programs with `ON ERROR`. Each one starts on an empty screen in `SCREEN 0` at `WIDTH 40` without the function keys, whose texts are `a1` to `a10`; `A$` is `AB`, `A` 5, `A%` 3 and `V` -1. Afterwards it prints the error, `V`, `POS(0)`, `CSRLIN` and `LPOS(0)`, and a routine of our own copies the rows of the screen from video memory to the printer.
[Its results](../../evidence/KPR_run1.out) are compared with what the model in [`kprt_model.py`](../../probes/basic/spec/kprt_model.py) says must come out.
The cases, `[KPR KEY 0]` and on:

- 0: `KEY1,"HELLO"`, 1: `KEY10,"HELLO"`, 2: `KEY5,""`, 3: `KEY1,"1234567890ABCDE"`, 4: `KEY1,"1234567890ABCDEFG"`, 5: `KEY10,"1234567890ABCDEFG"`, 6: `KEY1,STRING$(200,88)`, 7: `KEY2,"A"+CHR$(13)`, 8: `KEY2,CHR$(1)+"A"`, 9: `KEY1,"AB"+CHR$(0)+"CD"`, 10: `KEY3,CHR$(0)`, 11: `KEY1,"HELLO":KEY1,"AB"+CHR$(0)+"CD"`, 12: `KEY1,"HELLO":KEY1,"AB"`, 13: `KEY1.9,"X"`, 14: `KEYA%,A$`, 15: `KEY1,"X":KEY1,"Y"`, 16: `KEYON:KEY1,"HELLO"`, 17: `KEYON:KEY6,"HELLO"`, 18: `KEY1,"A"+"B"`, 19: `KEY1,"X":KEYLIST`
- 20: `KEY0,"X"`, 21: `KEY10.9,"X"`, 22: `KEY11,"X"`, 23: `KEY.9,"X"`, 24: `KEY255,"X"`, 25: `KEY255.9,"X"`, 26: `KEY256,"X"`, 27: `KEY-1,"X"`, 28: `KEY-.9,"X"`, 29: `KEY32767,"X"`, 30: `KEY32768,"X"`, 31: `KEY-32768,"X"`, 32: `KEY-32769,"X"`, 33: `KEY"A","X"`, 34: `KEYA$,"X"`, 35: `KEY1/0,"X"`, 36: `KEYA%,"X"`
- 37: `KEYON`, 38: `KEYON:KEYOFF`, 39: `KEYON:CLS`, 40: `KEYON:KEYON`, 41: `KEYOFF`, 42: `KEYON:WIDTH39`, 43: `KEYON:WIDTH32`, 44: `KEYON:WIDTH29`, 45: `KEYON:WIDTH20`, 46: `KEYON:WIDTH14`, 47: `KEYON:WIDTH13`, 48: `KEYON:WIDTH10`, 49: `KEYON:WIDTH9`, 50: `KEYON:WIDTH5`, 51: `KEYON:WIDTH1`, 52: `KEYON:SCREEN1:SCREEN0`, 53: `KEY1,"ABCDEFGHIJ":KEYON`, 54: `KEY5,"ABCDEFGHIJ":KEYON`, 55: `KEY1,"A"+CHR$(13)+"B":KEYON`, 56: `KEY1,CHR$(1)+"AB":KEYON`, 57: `KEY1,"":KEYON`, 58: `SCREEN2:KEYON:SCREEN0`, 59: `SCREEN2:KEYOFF:SCREEN0`, 60: `KEYON:LOCATE0,22:PRINT5`, 61: `LOCATE0,23:KEYON:PRINT5`
- 62: `KEYLIST`, 63: `KEY1,"A"+CHR$(13)+"B":KEYLIST`, 64: `KEY1,"1234567890ABCDE":KEYLIST`, 65: `WIDTH10:KEYLIST`, 66: `PRINT"A";:KEYLIST`, 67: `KEYON:KEYLIST`, 68: `KEY1,"":KEYLIST`, 69: `KEY1,CHR$(127)+CHR$(200)+CHR$(31):KEYLIST`
- 70: `KEY`, 71: `KEY1`, 72: `KEY1,`, 73: `KEY1,5`, 74: `KEY,"A"`, 75: `KEYLIST1`, 76: `KEYON1`, 77: `KEYOFF1`, 78: `KEY"A","B"`, 79: `KEY1,"A","B"`, 80: `KEY1"A"`, 81: `KEY=1`, 82: `KEY(1)`, 83: `KEYSTOP`, 84: `KEY(1),"A"`, 85: `KEYLIST,1`
- 86: `KEY11,1/0`, 87: `KEY0,5`, 88: `KEY300,"A"+1`, 89: `KEY1,1/0`, 90: `KEY1/0,1/0`
