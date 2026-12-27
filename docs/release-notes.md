<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: verify=no reason="no example" -->

# C-BIOS BASIC: release notes (draft)

> **Draft.** The first release is not out yet; [the plan](basic-release-plan.md) says what is still open. This page describes the release
> as it will be, and the points marked *(coming)* are not in the current build.

C-BIOS is the free BIOS for MSX. Until now there was no BASIC in it: it ran cartridges, and stopped with a message when there was none.
With this release every C-BIOS machine has BASIC, so that you can type a program, load one from tape or disk, and run games that need the BASIC ROM.

## What you get

| Machine | BASIC | What it adds |
|---|---|---|
| MSX1 | 1.0 | MSX BASIC as on a Philips VG-8020 |
| MSX2 | 2.0 | `SCREEN 4` to `8`, 80 columns, pictures with `COPY`, the palette, the clock, the RAM disk |
| MSX2+ | 3.0 | `SCREEN 10` to `12`, smooth scrolling, kanji on the screen, FM music |
| MSX turbo R | 4.0 | the fast processor, recorded sound with `CALL PCMREC` and `PCMPLAY`; MSX-DOS 2 and Disk BASIC 2 *(coming)* |

- **Every statement and function of MSX BASIC** of that generation, each with [its own page](keywords/README.md).
- **Disk BASIC and MSX-DOS 1** on every machine with a drive ([disk](concepts/disk.md), [MSX-DOS](concepts/msx-dos.md)). MSX-DOS itself is
  Microsoft's and not included: you need a disk that has it.
- **Tape**: `CLOAD`, `CSAVE`, `BLOAD` and the rest.
- **Four countries** for each generation: Europe, Japan, Brazil and an international one ([variants](variants.md)).
- **A start-up logo that slides in** on the MSX2+ and the turbo R, as it does on the originals; the picture is C-BIOS's own.
- **Speed**: the aim is that no statement is slower than on the original. Every one that was timed without a disk is faster, on all four
  generations. With a disk most are too, but `DSKF`, and on an MSX2 `SAVE`, `BLOAD` and a new file, still take longer *(coming)*.

## How it was tested

In the openMSX emulator, side by side with real machines' own ROMs: about a thousand small checks and a set of test programs on each
generation. On top of that came tapes (MSX1), disks (MSX1 and MSX2) and 843 cartridge images (each generation). About fifty of the
cartridges run with BASIC and not without it.

## What to know before you start

- **It is not the original.** The first line says `C-BIOS BASIC`, and the letters on the screen are C-BIOS's own.
- **Known differences** are on [one page](known-differences.md), with the reason for each. Anything else is a fault:
  please [report it](https://github.com/andete/zerobas/issues), with the machine you used and the program.
- **Programs that jump into the middle of the original BASIC ROM** may not work. [This list](game-internal-addresses.md) has the ones we know.
- **One disk drive.** `B:` works as on a real machine with one drive: it asks you to change the disk.

## How it was made

The code is written from published documentation and from what real machines answer from the outside. None of it comes from the original
ROMs or from a disassembly of them ([how we worked](clean-room-audit.md)). The licence is BSD, the same as C-BIOS's: you may use, change and pass it on.
