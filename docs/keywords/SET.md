<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `SET` — always refused on an MSX1; settings on MSX2 and up

> **Compared with the real machines:** no difference known.

## Summary

On an MSX1, BASIC has no `SET` of its own. A cartridge or a program can add one through the hook H.SETS
([how](../concepts/extension-hooks.md)). Without that, every statement that starts with `SET` is `Illegal function call`
(error 5), whatever follows. Because it is reserved, `SET` cannot be used as a variable name either. [`IPL`](IPL.md) and
[`CMD`](CMD.md) are the same kind of word.

## Syntax

```
SET [<anything>]
```

There is no form that does something on an MSX1. The forms of later machines are [below](#on-msx2-and-up).

## Details

- **Refused on sight**: `SET`, `SET 1`, `SET "A"` and `SET ZZZ QQQ` are all
  error 5. The rest of the statement is never read, so even text that would
  be a syntax error elsewhere gives error 5, not error 2.
- **Not a variable**: `SET=1` is error 5 too.
- **The same with and without a disk drive.**
- **Trappable**: `ON ERROR GOTO` catches it like any other error 5.

## Example

```
10 ON ERROR GOTO 60
20 SET
30 SET 1
40 SET=1
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
Error 5
Error 5
Error 5
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_set.out)).

## Differences from the reference

None known.

## On MSX2 and up

`SET` has a job there. It moves the picture or changes a setting; most settings go to the clock chip's memory, which a battery
keeps, and count again after a reset.

| statement | what it does |
|---|---|
| `SET ADJUST(x,y)` | moves the picture, -7 to 8 each way: `x` above 0 to the right, `y` above 0 down |
| `SET BEEP tone,volume` | the sound of `BEEP`, 1 to 4 each; one of the two may be left out |
| `SET DATE d$[,A]` | the date, or with `,A` the alarm's day; 8 characters, in the machine's order ([`GET`](GET.md)) |
| `SET TIME t$[,A]` | the time, or the alarm's hour and minute; `"12:34:50"` |
| `SET SCROLL x,y,mask,pages` | MSX2+ and turbo R: moves the picture `x` dots to the left (0 to 511) and `y` up (0 to 255). `mask` 1 hides the first 8 dots, `pages` 1 scrolls over two pages; each may be left out and then stays |
| `SET PAGE shown,active` | the page on the screen and the page drawn in, from `SCREEN 5` on; one of the two may be left out. It waits until the VDP has finished the picture, so each one takes a picture ([measured](../../evidence/modeframe_probe.py)). A `SCREEN` with a mode sets both back to 0 ([measured](../../probes/basic/answers/screens5.msx2.bas)) |
| `SET SCREEN` | keeps the mode (0 or 1; in a graphics mode the text mode that was there before ([measured](../../probes/basic/answers/setscrkeep.msx2.bas))), the width in `LINLEN` (`&HF3B0`), the colours and `SCREEN`'s other settings |
| `SET TITLE t$[,colour]` | six characters for the start-up screen, colour 1 to 4. `SET TITLE ,2` sets only the colour |
| `SET PROMPT p$` | six characters instead of `Ok` |
| `SET PASSWORD p$` | a password; only a check number of it is kept (CRC-16, polynomial `$8005`) |
| `SET VIDEO mode,...` | up to seven numbers for superimposing; [see below](#set-video) |

- `SET TITLE`, `SET PROMPT` and `SET PASSWORD` share one place, so only the last one counts.
- A date is checked for a month up to 12 and a day up to 31, not for the length of the month, and 0 passes.
- **Errors** ([measured](../../probes/basic/answers/setforms.msx2.bas)): a number out of range, a date like `"13/40/90"`, a time like `"25:00:00"` or a page that the mode doesn't have is error 5, and nothing changes. A shorter text (`"1/2"`, `"12:30"`) is error 2, letters are 5, a wrong type is 13. `SET ADJUST` wants both numbers; `SET BEEP 1`, `SET BEEP ,2`, `SET PAGE 0` and `SET PAGE ,0` are fine.
- Anything else behind `SET` is error 2, `Syntax error`; `SET SCROLL` too on an MSX2.
- `SET SCROLL` works in every screen mode. The picture moves when all numbers are read, so an error leaves it where it was. A new
  screen mode ends the scroll (`SCREEN 10` to `12` keep `mask` and `pages`, [measured](../../probes/basic/answers/scrollmode.msx2p.bas)), and `CLS` and a `WIDTH` that keeps the mode do not
  ([`yjkstmt2_probe.out`](../../evidence/yjkstmt2_probe.out), three machines; `make yjkstmt2-acceptance`).
- `SET PROMPT` works at once. Without one, the prompt is `Ok`.

### `SET VIDEO`

For a machine that can mix its picture with another one. Each number may be left out, and works as soon as it is read. What it does to the hardware was measured
([results](../../evidence/setstmt2_probe.out)); the names are those of the MSX2 Technical Handbook, and no machine that mixes pictures was tried.

| number | name | values | what changes |
|---|---|---|---|
| 1 | mode | 0 computer, 1 computer with outside sync, 2 mixed, 3 television only | port `&HF7` bits 7 and 6, VDP register 9 bits 5 and 4, register 8 bit 5 |
| 2 | Ym | 1: the other picture at half brightness | port `&HF7` bit 5 |
| 3 | CB | 1: the VDP's colour bus is an input | VDP register 8 bit 4 |
| 4 | sync | 0 or 1 | port `&HF7` bit 3 |
| 5 | voice | 0 or 1 | port `&HF7` bit 0, the other way round |
| 6 | video input | 0 the RGB connector, 1 the other one | port `&HF7` bit 2 |
| 7 | AV control | 0 or 1 | port `&HF7` bit 4 |

Another value is error 5, an eighth number error 2.

### At the next start

The machine then uses what was kept ([`bootset_probe.out`](../../evidence/bootset_probe.out), three machines;
`make bootset-acceptance`):

- the title is shown on the logo screen, in the colour chosen: 1 blue, 2 green, 3 red, 4 orange. The colour also counts without a title.
  A title of six characters waits for a key; `SHIFT` and `STOP` are not enough. Add spaces to a shorter one to make it wait too;
- `Password:` waits for the password and `RETURN`. Nothing is shown while you type, every key counts, `BS` too, and after a wrong
  one you can try again at once. Hold `GRAPH` and `STOP` while the machine starts and it does not ask;
- the screen comes up as `SET SCREEN` kept it: mode, width, colours, key line and key click.

Measured on the NMS 8250, the HB-F900, the FS-A1WSX
and the FS-A1GT; zerobas gives the same answers ([results](../../evidence/setstmt2_probe.out)).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## In zerobas

- The word is in the keyword table, [basic/kwtable.inc](../../basic/kwtable.inc).
- On an MSX1 its row in the statement table ([basic/field.asm](../../basic/field.asm))
  is the hook H.SETS itself; from the MSX2 on `ex_set`
  ([basic/graphics.asm](../../basic/graphics.asm)) calls the hook, then the sub-ROM.

The tests are `make cartentry-acceptance kwsweep statesweep-acceptance`.

## Not measured

- `SET TITLE`, `SET PROMPT` and `SET PASSWORD` with a text that is too long.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/set_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/set_rules.py --write` -->

**2 rules; 2 hold on the reference. Of the 21 recorded outputs (what the screen shows after each command): 21 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. What it does

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-SET-REFUSED** SET as a statement is error 5 (Illegal function call), whatever stands behind it: that is not read. ON ERROR gets it like any other error. | 14 | ✓ | ✓ |
| **R-SET-WORD** SET is a word of BASIC, also inside a name, so no variable can have these letters in its name. In an expression it is error 2 (Syntax error). | 7 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kwrd.py`](../../probes/basic/spec/kwrd.py) types the lines of each case at the first prompt of a Philips VG-8020 and of zerobas, both without a disk; `⏎` stands for the Return key, and a line that starts with `~` is keys typed while the program runs. What is kept: what the screen shows after each command up to the next `Ok`.
[Its results](../../evidence/KWD_run1.out) are compared with what the model in [`kwrd_model.py`](../../probes/basic/spec/kwrd_model.py) says must come out.
The cases, `[KWD SET 0]` and on:

- 0: `['SET']`, 1: `['SET 1']`, 2: `['SET"A"']`, 3: `['SET ZZZ QQQ']`, 4: `['SET=1']`, 5: `['SET,1']`, 6: `['SET)']`, 7: `['SETON']`, 8: `['SET1/0']`, 9: `['PRINT 1:SET:PRINT 2']`, 10: `['IF 1 THEN SET']`, 11: `['set 1']`, 12: `['PRINT 1:SETX:PRINT 2']`, 13: `['10 ON ERROR GOTO 30', '20 SET 1:PRINT 2', '25 END', '30 PRINT ERR;ERL:RESUME NEXT', 'RUN']`
- 14: `['PRINT SET']`, 15: `['A=SET']`, 16: `['PRINT 1+SET(1)']`, 17: `['XSET=1']`, 18: `['ASET=1:PRINT 2']`, 19: `['10 set zz 1', 'LIST']`, 20: `['10 PRINTSET', 'LIST']`
