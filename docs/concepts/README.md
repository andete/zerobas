<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Concept pages

← [zerobas](../../README.md) · [Keyword pages](../keywords/README.md)

How MSX BASIC works beyond single keywords: the editor, numbers, memory,
files, tape, disk and MSX-DOS. Each page also lists where zerobas differs from
the original machines. The examples were run on zerobas and on an original machine, both in openMSX: a Philips
VG-8020, or a National CF-3300 for disk.

([How these pages are made and checked](../keywords/about.md))


## The language

| page | about |
|---|---|
| [Numbers](numbers.md) | integers, single and double precision |
| [Variables](variables.md) | names, types, arrays, and where they live |
| [Strings and string space](strings-and-string-space.md) | where string values live |
| [Program text](program-text.md) | how a typed line becomes a program line |
| [Errors](errors.md) | codes, messages and `ON ERROR` |

## The machine

| page | about |
|---|---|
| [Known differences](../known-differences.md) | everything zerobas does differently from a real MSX, on one page |
| [Generations and countries](generations.md) | where the same program does something else on another MSX |
| [The RAM disk](ram-disk.md) | files in memory on MSX2 and up: `CALL MEMINI`, `MEM:` |
| [FM music](fm-music.md) | `CALL MUSIC`, `PLAY #2`, voices and drums |
| [FM music from machine code](fm-bios.md) | the music ROM's seven calls, the form of a tune, a player |
| [Japanese text](kanji.md) | the kanji text screen, `CALL KANJI`, and kanji in strings: `CALL KLEN`, `KMID`, `AKCNV` and seven more, on MSX2+ and turbo R |
| [Arabic MSX machines](arabic-msx.md) | Arabic letters, text from right to left and the second keyboard, on MSX1 and MSX2 |
| [MSX-JE](msx-je.md) | how a program reaches a kanji dictionary |
| [The turbo R's own statements](turbor-statements.md) | `CALL PAUSE`, `PCMPLAY`, `PCMREC`; no tape |
| [The screen editor](screen-editor.md) | typing, fixing and re-entering lines |
| [Screen modes](screen-modes.md) | what each `SCREEN` mode is, from `SCREEN 0` to `12` |
| [Interrupts and traps](interrupts-and-traps.md) | what runs between statements |
| [The memory map](memory-map.md) | where BASIC keeps things in RAM |
| [The BIOS](bios.md) | the machine's own routines: where they live, how to call them, one page per call |
| [Slots](slots.md) | how an MSX reaches more than 64 KB, and the BIOS's slot calls |
| [How a cartridge starts](cartridge-start.md) | the header of a ROM, the order at power-on, what INIT finds, memory for an extension |
| [The graphics calls](graphics-calls.md) | pixels, the graphics cursor and PAINT in the BIOS |
| [The sound calls](sound-calls.md) | the PSG, PLAY's queues and the 1-bit port in the BIOS |
| [The input calls](input-calls.md) | the key matrix, joysticks and CTRL+STOP in the BIOS |
| [Adding to BASIC through its hooks](extension-hooks.md) | a statement of your own for `CMD`, `IPL`, `SET` or `ATTR$`; the hooks of the screen |
| [The interpreter entries](interpreter-entries.md) | BASIC's text and value helpers in the BIOS table |
| [BASIC's fixed addresses](basic-entries.md) | the routines in the BASIC ROM that disk ROMs, cartridges and compiled programs call |

## Storage

| page | about |
|---|---|
| [Files and devices](files-and-devices.md) | numbered channels to the disk, the tape, the screen and the printer |
| [The cassette](cassette.md) | files on tape, and how BASIC finds them |
| [Disk BASIC](disk.md) | files on a 720 KB floppy |
| [MSX-DOS](msx-dos.md) | booting DOS, the BDOS, and the way back to BASIC |

## Inside zerobas

| page | about |
|---|---|
| [How the ROMs fit together](rom-layout.md) | the main ROM, the disk ROM and the sub-ROM, and what a start does |
| [What a disk ROM expects](disk-rom-host.md) | for writers of a BIOS or a BASIC |
