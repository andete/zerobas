<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `SET` — always refused on an MSX1; settings on MSX2 and up

> **Status (2026-10-09):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

On an MSX1, BASIC has no `SET` of its own. A cartridge or a program can add one
through the hook H.SETS ([how](../concepts/extension-hooks.md)). Without that, every statement that starts with `SET` is `Illegal function
call` (error 5), whatever follows. Because it is reserved, `SET` cannot be
used as a variable name either. The Philips VG-8020 does this, and so does the
National CF-3300 with its disk system; zerobas does the same on both its
builds. [`IPL`](IPL.md) and [`CMD`](CMD.md) are the same kind of word.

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
- **The same on every machine measured**: the VG-8020 (no disk), the CF-3300
  (with disk), and zerobas with and without its disk ROM.
- **Trappable**: `ON ERROR GOTO` catches it like any other error 5.

The whole set of errors `SET` raises is {5}, on both reference machines and
on zerobas.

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

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_set.out`](../../evidence/kwdoc_set.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## On MSX2 and up

`SET` has a job there. It moves the picture or changes a setting; most settings go to the clock chip's memory, which a battery
keeps, and count again after a reset.

| statement | what it does |
|---|---|
| `SET ADJUST(x,y)` | moves the picture, -7 to 8 each way |
| `SET BEEP tone,volume` | the sound of `BEEP`, 1 to 4 each; one of the two may be left out |
| `SET DATE d$[,A]` | the date, or with `,A` the alarm's day; 8 characters, in the machine's order ([`GET`](GET.md)) |
| `SET TIME t$[,A]` | the time, or the alarm's hour and minute; `"12:34:50"` |
| `SET SCROLL x,y,mask,pages` | MSX2+ and turbo R: moves the picture `x` dots to the left (0 to 511) and `y` up (0 to 255). `mask` 1 hides the first 8 dots, `pages` 1 scrolls over two pages; each may be left out and then stays |
| `SET PAGE shown,active` | the page on the screen and the page drawn in, from `SCREEN 5` on; one of the two may be left out |
| `SET SCREEN` | keeps the mode (0 or 1), the width, the colours and `SCREEN`'s other settings |
| `SET TITLE t$,colour` | six characters for the start-up screen, colour 1 to 4 |
| `SET PROMPT p$` | six characters instead of `Ok` |
| `SET PASSWORD p$` | a password; only a check number of it is kept (CRC-16, polynomial `$8005`) |
| `SET VIDEO mode,...` | up to seven numbers for superimposing; each works as soon as it is read |

- `SET TITLE`, `SET PROMPT` and `SET PASSWORD` share one place, so only the last one counts.
- A date is checked for a month up to 12 and a day up to 31, not for the length of the month, and 0 passes.
- Anything else behind `SET` is error 2, `Syntax error`; `SET SCROLL` too on an MSX2.
- `SET SCROLL` works in every screen mode. The picture moves when all numbers are read, so an error leaves it where it was. A new
  screen mode ends the scroll, and `CLS` and a `WIDTH` that keeps the mode do not
  ([`yjkstmt2_probe.out`](../../evidence/yjkstmt2_probe.out), three machines; `make yjkstmt2-acceptance`).
- `SET PROMPT` works at once. Without one, zerobas's prompt is `ZB` where the references have `Ok`.

At the next start the machine uses what was kept ([`bootset_probe.out`](../../evidence/bootset_probe.out), three machines;
`make bootset-acceptance`):

- the title is shown on the logo screen, in the colour chosen: 1 blue, 2 green, 3 red, 4 orange. The colour also counts without a title.
  A title of six characters waits for a key; `SHIFT` and `STOP` are not enough. Add spaces to a shorter one to make it wait too;
- `Password:` waits for the password and `RETURN`. Nothing is shown while you type, every key counts, `BS` too, and after a wrong
  one you can try again at once. Hold `GRAPH` and `STOP` while the machine starts and it does not ask;
- the screen comes up as `SET SCREEN` kept it: mode, width, colours, key line and key click.

Measured line by line on the NMS 8250, the HB-F900, the FS-A1WSX
and the FS-A1GT; zerobas's MSX2 test machine gives
the same answers ([`setstmt2_probe.py`](../../evidence/setstmt2_probe.py), [`setstmt2_probe.out`](../../evidence/setstmt2_probe.out); `make setstmt2-acceptance`).
The statement runs in the sub-ROM there ([basic_sub.asm](../../cbios/src/basic_sub.asm)).
The rest of this page is about the MSX1.

## Differences from the reference

None known.

The one rung not yet proven is **RAM usage**.

## What we found, and how

- **zerobas did not know the word** (fixed 2026-09-08, D-DONOTHING3). A
  statement like `SET PASSWORD` was read as a variable named `SET` followed by
  junk, a `Syntax error`, where the references say `Illegal function call`.
  The word had been filed as a Disk BASIC keyword; measuring the diskless
  VG-8020 showed it is reserved in plain MSX BASIC, so the diskless build owes
  it too ([`donothing_run.out`](../../evidence/donothing_run.out)). The
  word's code in a stored program was read off the reference, so a program
  containing `SET` is stored byte for byte as there.
- **Does a word with no job count?** On 2026-09-14 these words were dropped
  from the statement count as having nothing to get right. Joost refined the
  rule on 2026-09-17: a keyword *"works correctly in the happy path, unless
  there is no happy path in which case it works correctly in the normal
  failing path"*. For `SET` the refusal is that path, so it counts, and
  matching the reference's error is getting its whole behaviour right.

## Where it lives

- The word is in the keyword table, [basic/kwtable.inc](../../basic/kwtable.inc).
- On an MSX1 its row in the statement table ([basic/field.asm](../../basic/field.asm))
  is the hook H.SETS itself; from the MSX2 on `ex_set`
  ([basic/graphics.asm](../../basic/graphics.asm)) calls the hook, then the sub-ROM.

## Tests that cover it

- `make cartentry-acceptance` — an extension that takes the hook, on all four
  generations.
- `make kwsweep` — `SET PASSWORD` and the error rows, against the
  references, and the check that the stored program's bytes match the
  reference's.
- `make kwram` — the RAM-usage comparison.
