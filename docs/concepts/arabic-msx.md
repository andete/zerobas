<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Arabic MSX machines

← [Concept pages](README.md) · [Generations and countries](generations.md)

An Arabic MSX is an ordinary European MSX with one more ROM. That ROM adds Arabic letters, a keyboard with two alphabets, text from right to left and
about twenty `CALL` statements. zerobas has none of this. This page says what is known and what a build of ours would need.

Every statement here is one of three kinds: **measured** on the machines, **published** (with the source), or a **guess**.

## The machines

From the [openMSX](https://openmsx.org) machine files. All are MSX1 or MSX2. The brand name of Al Alamiah's machines is Sakhr; the Bawareth is a Daewoo.

| Machine | Generation | Slot of the Arabic ROM | Starts here |
|---|---|---|---|
| Al Alamiah AX170 | MSX1 | 1-0 | yes |
| Al Alamiah AX230 | MSX1, with games | 1-0 | yes |
| Bawareth Perfect MSX1 | MSX1 | 0-1 | yes |
| Al Alamiah AX370 | MSX2, with the MSX2+ video chip | 0-1; a second Arabic BASIC in 0-3 | yes, with another version of its disk ROM |
| Yamaha AX150 | MSX1 | 0-1 | no |
| Yamaha AX200 | MSX1, with an FM sound module | 0-3 | no |
| Yamaha AX350II, AX350IIF (French) | MSX2 | 0-1 | no |
| Yamaha AX500 | MSX2 | 0-1 | no |

The measurements below are from the AX170, the Bawareth and the AX370 ([program](../../evidence/arabicmsx_probe.py), [answers](../../evidence/arabicmsx_probe.out)).
The AX230 was only tried briefly.

## Measured

- **The character set is in the Arabic ROM.** `CGPNT` (`$F91F`) names slot 1-0 on the AX170 and 0-1 on the other two. On an ordinary MSX it names slot 0.
- **Free memory** is that of a Philips VG-8020 with the same disk drive: 23278 bytes on the AX170 and the Bawareth.
- **A string has one code per letter.** `CHR$(229)` is meem wherever it stands in a word. The letters are at `$C1`-`$DA` and `$E1`-`$EA`, in the order of the published standard ECMA-114.
  Arabic digits are `$B0`-`$B9`.
- **The screen has other codes.** The ROM picks the shape that fits the neighbours and puts the code of that shape on the screen: 67 shapes for the letters. A program that reads the
  screen with `VPEEK` gets the shape, not the letter. The codes 33 to 126 are the same in both.
- **Direction.** At the start text goes from left to right. After `CALL ARB0`, `ARB1` or `ARB2` `PRINT` starts at the right edge and goes left, Latin letters and digits included,
  so `PRINT 34` shows its digits mirrored. After `ARB2` a line of text takes two rows.
- **The CODE key** switches the keyboard between Latin and Arabic. Each key then gives an Arabic letter, with SHIFT a second one. The AX170 and the AX370 give the same code for every key;
  the Bawareth differs only in the dead key.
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

It also gives five cursor shapes with their flag `CSTYLE` (`$FACC`), the direction flag `ARBFLG` (`$FCAD`), four kinds of printer chosen with the last number of `SCREEN`, the keys of
the Arabic editor, and tables of the characters. It calls the letter codes "ASMO shifted by 80H", after the Arab standards body.

- The [AX-500 Service Manual](https://archive.org/details/ax500servicemanual) (Yamaha, 1986) has the memory map, 50 Hz, and the sizes: 32 KB for the Arabic BASIC beside the normal MSX2 BASIC 2.1.
- Al Alamiah's [BASIC course](https://archive.org/details/20200306_20200306_1808) (in Arabic) explains typing and correcting Arabic text, with the differences between versions 1.01 and 1.02.
- [ECMA-114](https://ecma-international.org/publications-and-standards/standards/ecma-114/) has the letters and their codes. It has no lam-alef and no Arabic digits; the machines add those.

The published lists of character sets and keyboards in the ID bytes (`$002B`, `$002C`) have no number for Arabic.

## Guesses

- The main ROM is the ordinary international one, and the Arabic ROM does its work through the hooks for the screen, the keyboard and the printer.
- Most Arabic programs use only the statements and the character codes. A few cartridges go further, see below.

## Not found out

- **The entries `$4013` and `$401C` of the Arabic ROM, and `$401F` on the AX170 and AX370**, where it sends nothing to the printer. No published description of any of the six was found.
- What the ID bytes of these machines are: they are in the ROM, which we do not read.
- Which memory the Arabic ROM uses besides the published flags.
- Whether other versions of the Arabic ROM behave as those of the AX170 (1.01) and the AX370 (2.03).
- What the second Arabic BASIC of the AX370 does. Al Alamiah's book [Learn Sakhr BASIC](https://archive.org/details/20200306_20200306_1841) describes a BASIC with Arabic statement names.

## What we have, and what a build needs

C-BIOS has a character set, a keyboard and 50 or 60 Hz for each country as a build choice. None of them is Arabic, and that choice knows no second
alphabet, no joining and no right to left. What helps: our BIOS already takes the font from the slot in `CGPNT`.

| Need | State |
|---|---|
| ROM | A ROM of its own, as on the originals. The main ROM has almost no room left. The originals use 32 KB with programs; ours should fit in 16 KB (a guess) |
| Letter shapes | To draw: 67 for the letters, and more for vowel signs, digits, signs and the lower halves of the tall letters, 150 to 200 in all (a guess). A short search found no font of 8 dots with joined shapes and a licence that surely fits |
| Memory | None from BASIC. Where the Arabic ROM keeps its state has to be decided |
| Keyboard | A table of 96 codes, measured |
| Machine files | One for MSX1 and one for MSX2, each with and without a drive: the European ones with the Arabic ROM and openMSX's Arabic keyboard |

The work is about that of the [kanji text screen](kanji.md) (a guess): smaller letters and no new screen mode, but an editor that works in two directions.

## A proposal in steps

1. **The base:** the ROM with the letters, joining, `PRINT` in both directions and the statements for text. Most BASIC programs then run.
2. **Typing:** the CODE key, `INPUT` and the line editor with its cursor shapes.
3. **The rest:** `GPRINT`, the printer, the statements for strings.
4. **The cartridges:** the entries at `$4010` to `$401F`. `$4010`, `$4016` and `$4019` are clear enough to build, and `$401F` as the Bawareth has it; `$4013` and `$401C` are not.

The built-in programs (calendar, drawing, editors) are not part of it. `CALL MENU` then has nothing to show.
