<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `KNJPRT` (sub-ROM $01BD) — draw a kanji on a bitmap screen

`KNJPRT` draws a kanji on a bitmap screen, as `PUT KANJI` in BASIC. It works in SCREEN 5 to 8, and in SCREEN 10 to 12 on an MSX2+.

| | |
|---|---|
| **In** | BC: the JIS code; A: 0 for the whole character, 1 for the even rows, 2 for the odd ones |
| **Out** | nothing. Interrupts are on, and the drawing is finished |
| **Changed** | F |
| **Kept** | A, BC, DE, HL, IX, IY |
| **Uses** | `GRPACX` (`$FCB7`) and `GRPACY` (`$FCB9`): where; `ATRBYT` (`$F3F2`) and `BAKCLR` (`$F3EA`): the colours; `LOGOPR` (`$FB02`): the logical operation; `ACPAGE` (`$FAF6`): the page |

A character is 16 by 16 dots, or 16 by 8 with only the even or odd rows. The position then moves 16 dots to the right, also past the edge: it doesn't go to a new line by itself, so set `GRPACX` and `GRPACY` for each row of text.
It is drawn in halves of 8 dots. A half that starts at or past the right edge appears at the left, 8 lines lower; one that the edge cuts is garbled. With `GRPACX` itself past the edge nothing is drawn, and lines below 211 aren't either.

It needs a kanji ROM. Without one, as in the NMS 8250, you get a solid block. A code that isn't in the character table draws nothing, and the position stays. Rows `$50` to `$74` are in
a second kanji ROM; of the three original machines only the FS-A1WSX has it. On the others these codes draw nothing, and the position stays. In SCREEN 0 to 4 only the position moves.

This is a call in the sub-ROM: put its address, `$01BD`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: with the same kanji ROM, C-BIOS gives the same results in all measured cases and for all codes.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models except VDP S#2, which the probe reads at a random moment (timing) ([AE_trall/xsubknj.out](../../../evidence/AE_trall/xsubknj.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[the concept page](../concepts/clock-and-misc.md); the bitmap screens:
[screen-modes concept page](../concepts/screen-modes.md); [the inventory](../index.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX, in every screen mode with a test font
([xknj2.asm](../../../probes/bios/spec/xknj2.asm), [xknj2.py](../../../probes/bios/xknj2.py),
[evidence/AE_xknj2_msx2.out](../../../evidence/AE_xknj2_msx2.out)), and in SCREEN 5 with the machines' own fonts ([xsubknj.asm](../../../probes/bios/spec/xsubknj.asm), [evidence/AE_xsubknj_msx2.out](../../../evidence/AE_xsubknj_msx2.out), decoded by [xsubknj_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubknj_decode.py)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Tags as on the [concept page](../concepts/clock-and-misc.md#references-subject-citation-tags).
**[M KJ n]**: case n of [xsubknj.asm](../../../probes/bios/spec/xsubknj.asm), run on all three references,
`--fresh`. Every case: CHGMOD 5; the window X 12-35, Y 12-35 (the cell at (16, 16) and a 4-dot margin) := colour 3
by hand; FORCLR ($F3E9) 15, BAKCLR ($F3EA) 4, $F3F2 5, $F3F3 10 (four different colours, so a dot's colour names
its source cell); GRPACX / GRPACY := 16 / 16, GXPOS / GYPOS := 40 / 40; DE $2468, HL $369C, IY $8765; the call; the
command engine waited for; then the registers, the four position cells and the window. Cases: 0 A 0 BC $3021;
1 A 1 $3021; 2 A 2 $3021; 3 A 0 $2422 (a kana); 4 A 0 $4F53; 5 A 0 $3021 with LOGOPR 3 (XOR); 6 A 0 BC $0000;
7 A 3 $3021. Added in the same run: 8 A 0 $3021 at **GRPACX / GRPACY 13 / 15** (an odd X:
the cell starts inside a SCREEN 5 byte) with **GXPOS / GYPOS 20 / 19** (inside the window); 9 A 4, 10 A 5,
16 A $FF, each $3021; 11 BC $0021, 12 $2100, 13 $2120, 15 $2220 (A 0); 14 A 0 $3021 with **$F3F2 $15 and BAKCLR
$24** (upper nibbles set). Cases other than 8 use 16 / 16 and 40 / 40, and 14 aside the colours 5 / 4. Right
after the call, before the wait, S#2 is read once (its CE bit). Which machine has a kanji ROM comes from openMSX's device list (`machine_info device`: "Kanji ROM" on
the HB-F900 and the FS-A1WSX, none on the NMS 8250 or the C-BIOS machines); the kanji ROM is never read.

**[M K2 n]**: case n of [xknj2.asm](../../../probes/bios/spec/xknj2.asm), run 2026-12-22. All machines hold the same
kanji ROM, our own test font: the dots of character n show n. Every case: CHGMOD, the VRAM filled with $33, the call,
then all VRAM compared with the fill. **[M K2 sweep]**: the character drawn for cells $20, $21, $22, $40, $5F, $60, $7E
and $7F of every row $20-$7F. The recording lists each case's inputs.

**Interface.**
- Called through EXTROM / SUBROM with IX = $01BD [P A1].
- In: BC = the JIS kanji code; A = the display mode [P A1]. Out: nothing listed [P A1].
- Registers on return [M KJ 0-16], all three references: A, BC, DE, HL kept; F = $00. IX and IY kept too ([msx2calls_probe.out](../../../evidence/msx2calls_probe.out)). Interrupts on (entered with DI).
- **The command engine is idle on return:** S#2's CE bit read at once after the call is 0 in every case on all
  three references [M KJ 0-16] -- the call has finished drawing (whatever it draws with) before it returns.
- Interrupts are on afterwards for a caller that had them on, too [M K2 71].

**Which character** [M K2 sweep], with row = B and cell = C, both in hexadecimal codes $21-$7E:

| row | number in the kanji ROM | on |
|---|---|---|
| $21-$27 | (row - $20) x 96 + cell - $20 | all three |
| $30-$4F | (row - $20) x 96 + cell - $20 - 512 | all three |
| $50-$74 | the same: 4096 and up, the second ROM (JIS level 2) | the FS-A1WSX only |
| $28-$2F, $75-$7F | refused | |

A cell of $20 or $7F is refused in every row; so are $2180, $8021 and $FFFF [M K2 61-63]. A character is 32 bytes: the
upper left, upper right, lower left and lower right 8 x 8 cells. The ports are $D8 (number, low 6 bits) and $D9
(number, high 6 bits; then reads give the bytes), $DA and $DB for the second ROM.

**Behaviour in every bitmap mode** [M K2 0-43]. SCREEN 6-8 and 10-12 draw as SCREEN 5: one character dot is one screen
dot, also in the 512-dot modes. In SCREEN 8, 11 and 12 the colours are whole bytes; SCREEN 10 has 16 palette colours, by
[the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10) [M K2 32-35, 96-100]. The page is ACPAGE [M K2 69, 70, 100].

- **Logical operations** 0-4 are the VDP's, on the colour [M K2 4, 64-66]. 8, 9 and 12 drew the same as 0, 1 and 4
  [M K2 5, 67, 68]: no case has a colour 0, the one they leave out.
- **Cells.** Mode 0 draws four cells of 8 x 8: upper left, upper right, lower left, lower right. Modes 1 and 2 draw two.
- **The right edge** [M K2 6, 14, 22, 30, 76-87, 94, 95]. A cell that starts at or past the screen's width goes to X = 0,
  Y + 8, or to line 0 if that is below line 211. So the right half of a character at X = 248 (504 in SCREEN 6
  and 7) appears at the left, 8 lines lower, and the lower left cell is drawn after the upper right one.
- **A cell cut by the right edge:** its dots run on. If n of its 8 columns fit, its 64 dots fill 8 lines of n dots in
  reading order, and the rest is lost.
- **The bottom edge:** a cell's lines below line 211 are not drawn. If the left cell of a pair is wholly off the screen, the right
  one is not drawn either [M K2 7, 74, 75, 78, 88].
- **GRPACY = $FFF8 or $FFFC** (-8, -4): the upper cells are not drawn, the lower two are, at line 0 or 4 [M K2 89-91].
- **GRPACX at or past the width:** nothing is drawn [M K2 72, 73, 92, 93].
- **GRPACX += 16** for every accepted code, also when nothing was drawn, and past the edge (248 → 264). It does not go to
  a new line, and GRPACY stays.
- **SCREEN 0-4:** the VRAM is unchanged; GRPACX += 16 [M K2 44-48].

**Behaviour in detail** (SCREEN 5; the kanji machines are the HB-F900 and the FS-A1WSX).
- **Position:** the cell's top-left is (GRPACX, GRPACY) exactly, not snapped to a grid: at (16, 16) [M KJ 0] and
  at (13, 15), where the drawn cell equals case 0's dot for dot and nothing outside X 13-28, Y 15-30 changes
  [M KJ 8]. GXPOS / GYPOS are neither used nor changed, also when they point inside the window (20 / 19)
  [M KJ 0-16]. After drawing, **GRPACX += 16** (16 → 32, 13 → 29), GRPACY unchanged [M KJ 0-5, 7-10, 14, 16].
- **Colours:** a set dot of the character is drawn in the colour at **$F3F2** (5), an unset dot in **BAKCLR**
  (4); neither FORCLR (15) nor $F3F3 (10) appears [M KJ 0-4]. Only their low nibble counts in SCREEN 5: $F3F2 $15
  and BAKCLR $24 draw exactly as 5 and 4 [M KJ 14 vs 0]. Every dot of the cell is written: none keeps the
  preset 3 [M KJ 0]. Nothing outside the cell changes: the 4-dot margin keeps its preset in every case [M KJ 0-7].
- **Logical operation:** LOGOPR applies to both kinds of dot: with XOR, the preset 3 became 3 XOR 5 = 6 and
  3 XOR 4 = 7 [M KJ 5].
- **Mode 0:** the whole 16 x 16 character, 16 lines [M KJ 0, 3, 4]. **Mode 1:** rows 0, 2, ..., 14 of the
  character, drawn on 8 consecutive lines from GRPACY; **mode 2:** rows 1, 3, ..., 15, the same way; the lines
  below the eighth are left as found [M KJ 1, 2] -- each line of mode 1 / 2 equals the matching row of mode 0's
  drawing on the same machine. "Even / odd" are rows, halved in height (as for an interlaced picture made of two
  pages). Both modes still move GRPACX by 16 [M KJ 1, 2].
- **Modes 3, 4, 5 and $FF** draw exactly as mode 2 (odd rows), and move GRPACX by 16, on all three [M KJ 7, 9, 10,
  16 vs 2]: every mode other than 0 and 1 is mode 2 (0-5 and $FF measured). This rules out "bit 1 picks the odd rows" and "mode AND 2"
  (4 and 5 have bit 1 clear) and "mode AND 3" (4 would be mode 0, 5 mode 1).
- **Refused codes:** nothing is drawn and GRPACX does not move, on all three, for BC $0000, $0021, $2100, $2120
  and $2220 [M KJ 6, 11-13, 15]: a code is refused when **either byte is below $21** -- not only B = 0, C = 0 or
  BC = 0 ($0021, $2100), and not "BC below $2121" ($2220 is above it and still refused). The upper limits
  are in the table above.
- **The character's dots** are the machine's own kanji ROM's: the HB-F900 and the FS-A1WSX draw $3021 with
  82 / 80 foreground dots and $2422 with 67 / 52 -- their fonts differ, so a comparison compares the placement and
  the colours, never the font [M KJ 0, 3].
- **Without a kanji ROM (the NMS 8250):** the call draws as if every dot were set: a solid block of the $F3F2
  colour, 16 x 16 in mode 0, 16 x 8 in the other modes, no background colour, GRPACX += 16; with XOR it XORs the block
  [M KJ 0-5, 7-10, 14, 16]; at (13, 15) the block covers X 13-28, Y 15-30 [M KJ 8]. The refused codes draw
  nothing there too [M KJ 6, 11-13, 15].

### Open (not measured)

| case | inputs | desynced state | what it separates |
|---|---|---|---|
| KJ-13 | one code through SUBROM | — | equal to EXTROM's results |
| KJ-4c | LOGOPR 8-12 with BAKCLR 0 | — | whether those dots keep the screen's colour |
| KJ-16 | a level 2 code ($5021) on an MSX2+ without the second kanji ROM | — | refused, or a solid block |

The test is `make msx2stage-acceptance`.
