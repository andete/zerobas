<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Arabic MSX machines

← [Concept pages](README.md) · [Generations and countries](generations.md)

An Arabic MSX is an ordinary European MSX with one more ROM. That ROM adds Arabic letters, a keyboard with two alphabets, text from right to left and
about twenty `CALL` statements. zerobas has four such machines, with the letters, both directions, the typing and most of the statements:
`zerobas_MSX1_AR` and `zerobas_MSX2_AR`, and the same with `_DISK` for a disk drive. They need no other ROM.

```basic
10 CALL ARB1
20 PRINT CHR$(229);CHR$(234);CHR$(210);CHR$(199);CHR$(230)
30 INPUT A$
40 CALL LATIN
```

Line 20 shows the word ميزان at the right edge, its letters joined. Line 30 takes Arabic letters right away; the CODE key switches to Latin ones and back.

What is said about the original machines is of one of three kinds: **measured** on them, **published** (with the source), or a **guess**.

## The machines

From the [openMSX](https://openmsx.org) machine files. All are MSX1 or MSX2. The brand name of Al Alamiah's machines is Sakhr; the Bawareth is a Daewoo.

| Machine | Generation | Slot of the Arabic ROM | Text |
|---|---|---|---|
| Al Alamiah AX170 | MSX1 | 1-0 | A |
| Al Alamiah AX230 | MSX1, with games | 1-0 | not compared |
| Bawareth Perfect MSX1 | MSX1 | 0-1 | its own |
| Al Alamiah AX370 | MSX2, with the MSX2+ video chip | 0-1; a second Arabic BASIC in 0-3 | A |
| Yamaha AX150 | MSX1 | 0-1 | B |
| Yamaha AX200 | MSX1, with an FM sound module | 0-3 | not compared |
| Yamaha AX350II, AX350IIF (French keyboard) | MSX2 | 0-1 | A |
| Yamaha AX500 | MSX2 | 0-1 | B |

A and B are the same but for three small things: what `PRINT` shows for the codes `$80` to `$8D`, the lower halves of some letters in `ARB2`, and
`CHR$(1)` in text from right to left. **zerobas follows A.** The AX200 and the AX230 start in a menu of their own.

The measurements are in two records: the statements, the character codes, the keys and the printer on the AX170, the Bawareth and the AX370
([program](../../probes/bios/arabicmsx_probe.py), [answers](../../evidence/arabicmsx_probe.out)), and `PRINT` and the editor on the AX170 and the AX500
([program](../../probes/bios/arabictext_probe.py), [answers](../../evidence/arabictext_probe.out)).

## Measured

- **The character set is in the Arabic ROM.** `CGPNT` (`$F91F`) names slot 1-0 on the AX170 and 0-1 on the other two. On an ordinary MSX it names slot 0.
- **Free memory** is that of a Philips VG-8020 with the same disk drive: 23278 bytes on the AX170 and the Bawareth.
- **A string has one code per letter.** `CHR$(229)` is meem wherever it stands in a word. The letters are at `$C1`-`$DA` and `$E1`-`$EA`, in the order of the published standard ECMA-114.
  Arabic digits are `$B0`-`$B9`.
- **The screen has other codes.** The ROM picks the shape that fits the neighbours and puts the code of that shape on the screen: 67 shapes for the letters. A program that reads the
  screen with `VPEEK` gets the shape, not the letter. The codes 33 to 126 are the same in both.
- **Direction.** At the start text goes from left to right. After `CALL ARB0`, `ARB1` or `ARB2` `PRINT` starts at the right edge and goes left, Latin letters and digits included,
  so `PRINT 34` shows its digits mirrored. After `ARB2` a line of text takes two rows.
- **Letters join on the screen.** When a letter is put next to another one on the same row, both change to the shapes that fit. It does not matter how they got there: with
  `PRINT`, after `LOCATE`, or typed. `CALL NOCON` stops this for what is printed after it.
- **The prompt.** Before `Ok` these machines go down one line more than other MSX machines, but not after an error message or a stopped program. At `Ok` typing is
  Latin, and text goes from left to right.
- **`CALL LATIN` and `ENGL`** also switch the keyboard back to Latin letters.
- **The cursor** is character 127 on the screen, not 255 as on other MSX machines.
- **The CODE key** switches the keyboard between Latin and Arabic. Each key then gives an Arabic letter, with SHIFT a second one. The AX170 and the AX370 give the same code for every key;
  the Bawareth differs only in the dead key. `INPUT` starts with the Arabic keyboard after `CALL ARB0`, `ARB1` or `ARB2`.
- **Typing Arabic in a line from left to right.** The cursor stays where it is and the letters move to the right, so a word grows to the left as it is written. SELECT and INS change how:

  | `CSTYLE`, `INSFLG` | Where a letter goes |
  |---|---|
  | 2 | at the cursor; what is there moves on. CODE starts with this |
  | 3 | over the letter at the cursor (SELECT) |
  | 4 | behind the letter at the cursor (INS) |

- **What BASIC gets from a line.** Each run of Arabic letters on a row is read from right to left, so the string has the letters in the order they are spoken. `LIST` turns them back.
- **The statements** in the table below work on all three machines, except the three that print or paint a picture, which were not tried.
- **The printer.** `LPRINT` of an Arabic letter sends a small picture on the AX170 and AX370, and a code between `ESC 4` and `ESC 5` on the Bawareth.
- **Entries for programs.** The Arabic ROM has six entries that two cartridges call, in the slot that `CGPNT` names, with a value in A. All six come back. The meanings are our reading of the answers:

  | Entry | A after the return |
  |---|---|
  | `$4010` | how a code joins: 0 on both sides, 1 only to the letter before it, 2 not at all |
  | `$4013` | not clear: the value plus 1 on the Bawareth, something else on the AX170 and AX370 |
  | `$4016` | from the code in a string to the code of one of its shapes on the screen |
  | `$4019` | the way back, from that shape to the code in a string |
  | `$401F` | 0 for each value tried. On the Bawareth it prints the text screen, 24 lines, as codes and not as a picture; in `SCREEN 2` it prints nothing |
  | `$401C` | 0 for each value tried; it sends nothing to the printer |

  The AX170 and AX370 give the same answers in A. The Bawareth differs in `$4013`, for `$E9`, and for three vowel signs in `$4010`.
- **Differences.** The two Al Alamiah machines agree in all of this but the slot and 17 bytes of free memory. The Bawareth joins two letters differently (`$C6`, `$E9`), has one other
  code in the lower halves of `ARB2`, and also knows `CALL ARB3`.

## Published

The main source is the [Sakhr AX-170 User Manual](https://archive.org/details/SakhrAX170UserManual) (Sakhr, 1987), pages 35 to 42. It describes:

| Statement | What it does |
|---|---|
| `CALL ARB0`, `ARB1`, `ARB2` | right to left, with letters of 6×8, 8×8 or 8×16 dots |
| `CALL ENGL`, `LATIN` | back to left to right |
| `CALL NOCON`, `RECON` | joining of letters off and on |
| `CALL INDVAL`, `ARBVAL`, `INDNUM`, `ARBNUM` | which digits show for `$30`-`$39` and for `$B0`-`$B9` |
| `CALL ASTR`, `ESTR` | a number as text into Arabic digits and back, reversed |
| `CALL PRESORT`, `PRESEND`, `COMPRESS` | strings with or without vowel signs and joined lam-alef |
| `CALL GPRINT` | Arabic text on `SCREEN 2` and 3, for which `OPEN "GRP:"` cannot be used |
| `CALL DCOLOR`, `FNKEY` | the standard colours and function keys |
| `CALL HCOPY`, `CHCOPY`, `SPAINT` | print the screen, print it in colour, fill an area |
| `CALL MENU` | the start menu with the built-in programs |

It also gives five cursor shapes with their flag `CSTYLE`, the direction flag `ARBFLG` (`$FCAD`), four kinds of printer chosen with the last number of `SCREEN`, the keys of
the Arabic editor, and tables of the characters. It calls the letter codes "ASMO shifted by 80H", after the Arab standards body.

- The [AX-500 Service Manual](https://archive.org/details/ax500servicemanual) (Yamaha, 1986) has the memory map, 50 Hz, and the sizes: 32 KB for the Arabic BASIC beside the normal MSX2 BASIC 2.1.
- Al Alamiah's [BASIC course](https://archive.org/details/20200306_20200306_1808) (in Arabic) explains typing and correcting Arabic text, with the differences between versions 1.01 and 1.02.
- [ECMA-114](https://ecma-international.org/publications-and-standards/standards/ecma-114/) has the letters and their codes. It has no lam-alef and no Arabic digits; the machines add those.

The published lists of character sets and keyboards in the ID bytes (`$002B`, `$002C`) have no number for Arabic.

## Guesses

- The main ROM of an original is the ordinary international one, and its Arabic ROM does its work through the hooks for the screen, the keyboard and the printer.
- Most Arabic programs use only the statements and the character codes. A few cartridges go further, see below.

## Not found out

- **The entries `$4013` and `$401C` of the Arabic ROM, and `$401F` on the AX170 and AX370**, where it sends nothing to the printer. No published description of any of the six was found.
- What the ID bytes of these machines are: they are in the ROM, which we do not read.
- Which memory the Arabic ROM uses besides the five cells in the table below.
- What the hook for the keyboard, `H.KEYC`, gives a program on an Arabic machine. zerobas follows its published description.
- What the second Arabic BASIC of the AX370 does. Al Alamiah's book [Learn Sakhr BASIC](https://archive.org/details/20200306_20200306_1841) describes a BASIC with Arabic statement names.

## zerobas's Arabic machines

They are the European MSX1 and MSX2 with [a ROM of 16 KB](../../cbios/src/arabic.asm) in slot 0-1. It has the letters, the statements and the second
keyboard, and works through the hooks. The letters are [our own drawings](../../cbios/tools/arabic_font.py). It takes no memory from BASIC. What it has to
remember is where the originals keep it:

| Cell | What |
|---|---|
| `$FCA8` `INSFLG` | how the editor puts in a letter |
| `$FCAA` `CSTYLE` | the shape of the cursor |
| `$FCAC` `KANAST` | 255: the keyboard types Arabic |
| `$FCAD` `ARBFLG` | the direction: 0 to the right, 1 to the left, 2 to the left in letters of two rows |
| `$FD0A` | 1: letters are not joined |

These work: `CALL ARB0`, `ARB1`, `ARB2`, `ENGL`, `LATIN`, `NOCON`, `RECON`, `INDVAL`, `ARBVAL`, `INDNUM`, `ARBNUM`, `DCOLOR` and `FNKEY`; `PRINT`, `INPUT`, `LIST`
and the line editor, in every width of `SCREEN 0` and `SCREEN 1`.

These do not, and the statements give a `Syntax error`:

- `CALL GPRINT`, `ASTR`, `ESTR`, `PRESORT`, `PRESEND`, `COMPRESS`, `HCOPY`, `CHCOPY` and `SPAINT`.
- `CALL MENU`: there are no built-in programs to show.
- Arabic letters on a printer: `LPRINT` sends their codes as they are.
- The entries `$4010` to `$401F`. They return at once with A unchanged, so the few cartridges that call them do not work as they should.

Where zerobas differs on purpose:

- A letter typed in front of a full row can push the row's last letter out. If another line stands below, the originals move that letter into that line, and the text loses it.
  zerobas makes a new row and keeps the letter.
- The AX170 repeats the last letters of a typed line that takes two rows. zerobas reads it right, as the AX500 does.
- After `LOCATE` the originals A and B count columns from where the cursor was before, so `LOCATE 5,3:PRINT TAB(5);"X"` puts the X in column 10. `LOCATE ,,1` also leaves a cursor
  behind on the screen. zerobas does neither, like an ordinary MSX; for the columns that is also what the Bawareth does.
- In `ARB2`, the codes `$8E` to `$9F`, `$F7` to `$FA` and `$FF`, which are not letters, leave another code in the row below. It shows as nothing.
