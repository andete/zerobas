<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The BIOS calls of the MSX2 and MSX2+

An MSX2 has all calls of [the MSX1](../bios/index.md), 10 more in the main ROM, and 67 in a second BIOS ROM, the sub-ROM. The MSX2+ adds two to the main ROM. The [turbo R's calls](../turbor/index.md) have their
own list.

What they share is on these pages:

- [the screen modes](concepts/screen-modes.md)
- [the VDP, sprites and the palette](concepts/vdp-and-palette.md)
- [drawing on the bitmap screens](concepts/graphics-cursor.md)
- [copying rectangles](concepts/block-transfer.md)
- [the clock chip and the settings in it](concepts/clock-and-misc.md)
- [RAM across a soft reset](concepts/start-up-ram.md)

C-BIOS has all these calls.

## Main ROM

[How they address 128 KB of video memory](main/README.md).

| address | call | | |
|---|---|---|---|
| `$015C` | [SUBROM](main/SUBROM.md) | call a sub-ROM routine, with IX on the stack |  |
| `$015F` | [EXTROM](main/EXTROM.md) | call a sub-ROM routine |  |
| `$0162` | [CHKSLZ](main/CHKSLZ.md) | not for use | not in the handbook |
| `$0165` | [CHKNEW](main/CHKNEW.md) | is this SCREEN 5 or up? | not in the handbook |
| `$0168` | [EOL](main/EOL.md) | clear to the end of a line |  |
| `$016B` | [BIGFIL](main/BIGFIL.md) | fill a part of video memory (128 KB) |  |
| `$016E` | [NSETRD](main/NSETRD.md) | set the VDP to read VRAM at an address (128 KB) |  |
| `$0171` | [NSETWR](main/NSETWR.md) | set the VDP to write VRAM at an address (128 KB) | the handbook calls it NSTWRT |
| `$0174` | [NRDVRM](main/NRDVRM.md) | read a VRAM byte (128 KB) |  |
| `$0177` | [NWRVRM](main/NWRVRM.md) | write a VRAM byte (128 KB) |  |
| `$017A` | [RDRES](main/RDRES.md) | read the reset register (MSX2+) | not in the handbook |
| `$017D` | [WRRES](main/WRRES.md) | write the reset register (MSX2+) | not in the handbook |

## Sub-ROM

A program calls these through [EXTROM](main/EXTROM.md), with the address in IX.

| address | call | | |
|---|---|---|---|
| `$0085` | [DOGRPH](sub/DOGRPH.md) | draw a line | not in the handbook |
| `$0089` | [GRPPRT](sub/GRPPRT.md) | draw a character on a bitmap screen | the handbook calls it GRPRT |
| `$008D` | [SCALXY](sub/SCALXY.md) | bring a point back to the edge of the screen | not in the handbook |
| `$0091` | [MAPXYC](sub/MAPXYC.md) | set the graphics position | not in the handbook |
| `$0095` | [READC](sub/READC.md) | read the colour of the current pixel | not in the handbook |
| `$0099` | [SETATR](sub/SETATR.md) | set the graphics colour | not in the handbook |
| `$009D` | [SETC](sub/SETC.md) | set the current pixel | not in the handbook |
| `$00A1` | [TRIGHT](sub/TRIGHT.md) | move the graphics position one block of SCREEN 3 right, up to the edge | not in the handbook |
| `$00A5` | [RIGHTC](sub/RIGHTC.md) | move the graphics position one block of SCREEN 3 right | not in the handbook |
| `$00A9` | [TLEFTC](sub/TLEFTC.md) | move the graphics position one step left, up to the edge | not in the handbook |
| `$00AD` | [LEFTC](sub/LEFTC.md) | move the graphics position one block of SCREEN 3 left | not in the handbook |
| `$00B1` | [TDOWNC](sub/TDOWNC.md) | move the graphics position one line down, down to the edge | not in the handbook |
| `$00B5` | [DOWNC](sub/DOWNC.md) | move the graphics position one line down in a character screen | not in the handbook |
| `$00B9` | [TUPC](sub/TUPC.md) | move the graphics position one line up, up to the edge | not in the handbook |
| `$00BD` | [UPC](sub/UPC.md) | move the graphics position one line up in a character screen | not in the handbook |
| `$00C1` | [SCANR](sub/SCANR.md) | colour a line to the right, for PAINT | not in the handbook |
| `$00C5` | [SCANL](sub/SCANL.md) | colour a line to the left, for PAINT | not in the handbook |
| `$00C9` | [NVBXLN](sub/NVBXLN.md) | draw a box |  |
| `$00CD` | [NVBXFL](sub/NVBXFL.md) | draw a filled box |  |
| `$00D1` | [CHGMOD](sub/CHGMOD.md) | change the screen mode |  |
| `$00D5` | [INITXT](sub/INITXT.md) | set up the text screen (SCREEN 0) |  |
| `$00D9` | [INIT32](sub/INIT32.md) | set up the 32-column text screen (SCREEN 1) |  |
| `$00DD` | [INIGRP](sub/INIGRP.md) | set up the high-resolution graphics screen (SCREEN 2) |  |
| `$00E1` | [INIMLT](sub/INIMLT.md) | set up the multicolour screen (SCREEN 3) |  |
| `$00E5` | [SETTXT](sub/SETTXT.md) | set the VDP up for SCREEN 0 |  |
| `$00E9` | [SETT32](sub/SETT32.md) | set the VDP up for SCREEN 1 |  |
| `$00ED` | [SETGRP](sub/SETGRP.md) | set the VDP up for SCREEN 2 |  |
| `$00F1` | [SETMLT](sub/SETMLT.md) | set the VDP up for SCREEN 3 |  |
| `$00F5` | [CLRSPR](sub/CLRSPR.md) | clear all sprites |  |
| `$00F9` | [CALPAT](sub/CALPAT.md) | the address of a sprite pattern |  |
| `$00FD` | [CALATR](sub/CALATR.md) | the address of a sprite's attributes |  |
| `$0101` | [GSPSIZ](sub/GSPSIZ.md) | the current sprite size |  |
| `$0105` | [GETPAT](sub/GETPAT.md) | fetch a character's pattern |  |
| `$0109` | [NWRVRM](sub/NWRVRM.md) | write a VRAM byte, 64 KB address | the handbook calls it WRTVRM |
| `$010D` | [NRDVRM](sub/NRDVRM.md) | read a VRAM byte, 64 KB address | the handbook calls it RDVRM |
| `$0111` | [CHGCLR](sub/CHGCLR.md) | set the screen colours |  |
| `$0115` | [CLS](sub/CLS.md) | clear the screen | the handbook calls it CLSSUB |
| `$0119` | [CLRTXT](sub/CLRTXT.md) | clear the text screen | not in the handbook |
| `$011D` | [DSPFNK](sub/DSPFNK.md) | show the function-key line |  |
| `$0121` | [DELLNO](sub/DELLNO.md) | delete a screen row | not in the handbook |
| `$0125` | [INSLNO](sub/INSLNO.md) | insert a blank screen row | not in the handbook |
| `$0129` | [PUTVRM](sub/PUTVRM.md) | put a byte at a text position (column H, row L) in the name table | not in the handbook |
| `$012D` | [WRTVDP](sub/WRTVDP.md) | write a VDP register |  |
| `$0131` | [VDPSTA](sub/VDPSTA.md) | read a VDP status register |  |
| `$0135` | [KYKLOK](sub/KYKLOK.md) | switch the kana lock | not in the handbook |
| `$0139` | [PUTCHR](sub/PUTCHR.md) | put a character into the key buffer | not in the handbook |
| `$013D` | [SETPAG](sub/SETPAG.md) | show a page |  |
| `$0141` | [INIPLT](sub/INIPLT.md) | set the power-on palette |  |
| `$0145` | [RSTPLT](sub/RSTPLT.md) | load the palette from VRAM |  |
| `$0149` | [GETPLT](sub/GETPLT.md) | read a palette entry |  |
| `$014D` | [SETPLT](sub/SETPLT.md) | set a palette entry |  |
| `$017D` | [BEEP](sub/BEEP.md) | sound the beep set by SET BEEP |  |
| `$0181` | [PROMPT](sub/PROMPT.md) | display the prompt |  |
| `$0185` | [SDFSCR](sub/SDFSCR.md) | restore the screen settings from the clock chip | not in the handbook |
| `$0189` | [SETSCR](sub/SETSCR.md) | start-up screen from the clock chip | not in the handbook |
| `$0191` | [BLTVV](sub/BLTVV.md) | copy a VRAM rectangle within VRAM |  |
| `$0195` | [BLTVM](sub/BLTVM.md) | copy an array from RAM to VRAM |  |
| `$0199` | [BLTMV](sub/BLTMV.md) | copy a VRAM rectangle to an array in RAM |  |
| `$019D` | [BLTVD](sub/BLTVD.md) | draw an array from a disk file |  |
| `$01A1` | [BLTDV](sub/BLTDV.md) | save a VRAM rectangle to a disk file |  |
| `$01A5` | [BLTMD](sub/BLTMD.md) | load a disk file into RAM |  |
| `$01A9` | [BLTDM](sub/BLTDM.md) | save RAM to a disk file |  |
| `$01AD` | [NEWPAD](sub/NEWPAD.md) | read the light pen, mouse or track ball |  |
| `$01B5` | [CHGMDP](sub/CHGMDP.md) | change the screen mode and reset the palette |  |
| `$01BD` | [KNJPRT](sub/KNJPRT.md) | draw a kanji on a bitmap screen |  |
| `$01F5` | [REDCLK](sub/REDCLK.md) | read a clock-IC register |  |
| `$01F9` | [WRTCLK](sub/WRTCLK.md) | write a clock-IC register |  |

## BASIC's own entries in the sub-ROM

The sub-ROM also has parts of BASIC's statements. They take a pointer into the program text in HL and are of no use to other programs. C-BIOS has these in a build with BASIC: PAINT (`$0069`), PSET (`$006D`), GLINE (`$0075`), PUTSPRT (`$0151`), COLOR (`$0155`), SCREEN (`$0159`), WIDTHS (`$015D`), VDP (`$0161`), VDPF (`$0165`), BASE (`$0169`), BASEF (`$016D`), VPOKE (`$0171`), VPEEK (`$0175`), SETS (`$0179`), SCOPY (`$018D`), GETPUT (`$01B1`).

It doesn't have ATRSCN (`$0071`), DOBOXF (`$0079`), DOLINE (`$007D`), BOXLIN (`$0081`) and RESVI (`$01B9`), which is reserved.

## Where the list comes from

- The MSX2 Technical Handbook, in Konamiman's English translation: Appendix 1 for the BIOS and Appendix 3 for the block transfers.
- The lists of the MSX Assembly Page (`map.grauw.nl/resources/msxbios.php`, `subrom.php`), for the names and addresses of the calls that the handbook doesn't have. What those do was measured. How each source is used is in
  [allowed-sources.md](../allowed-sources.md).

The calls were measured on the Sony HB-F900, the Philips NMS 8250 and the Panasonic FS-A1WSX in openMSX, and C-BIOS was compared with them. [How a page is made](../spec-method.md).
