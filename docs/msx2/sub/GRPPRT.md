<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `GRPPRT` (sub-ROM $0089) — draw a character on a bitmap screen

`GRPPRT` draws a character on a bitmap screen, as `PRINT #` does on a file opened with `GRP:`. The main ROM's [GRPPRT](../../bios/GRPPRT.md) uses this call in SCREEN 5 to 8. The handbook calls it GRPRT.

| | |
|---|---|
| **In** | A: the character |
| **Out** | nothing. Interrupts are on |
| **Changed** | F, IX; `ATRBYT` (`$F3F2`) gets the colour of `FORCLR`; `CLOC` and `CMASK` get the place of the character |
| **Kept** | A, BC, DE, HL |
| **Uses** | `GRPACX` (`$FCB7`) and `GRPACY` (`$FCB9`): where; `FORCLR` and `BAKCLR`: the colours; `CGPNT` (`$F91F`): the font; `LOGOPR` (`$FB02`): the logical operation; `ACPAGE` (`$FAF6`): the page |

The character takes 8 by 8 dots, and the background is drawn too. The position then moves 8 dots to the right. At the right edge, and after code 13, it goes to the start of the next line, and from the
bottom back to the top.

A character that starts off the screen isn't drawn, and the position stays. One that is cut by the right edge comes out wrong: the dots that don't fit are not left out, but shift into the next lines ([measured](../../../evidence/msx2calls_probe.out)).

In SCREEN 2 to 4 only the position moves, and `ATRBYT` changes; the main ROM's call draws there.

This is a call in the sub-ROM: put its address, `$0089`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None in the dots, apart from the font, which is C-BIOS's own. IX returns another value.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xsubgpp.out](../../../evidence/AE_trall/xsubgpp.out), [AE_trall/xsubgpp2.out](../../../evidence/AE_trall/xsubgpp2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The concept page](../concepts/graphics-cursor.md); the MSX1 [GRPPRT](../../bios/GRPPRT.md);
[SETC](SETC.md), [MAPXYC](MAPXYC.md), [NVBXLN](NVBXLN.md) (the other LOGOPR readers).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubgpp.asm](../../../probes/bios/spec/xsubgpp.asm), [evidence/AE_xsubgpp_msx2.out](../../../evidence/AE_xsubgpp_msx2.out), decoded by [xsubgpp_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubgpp_decode.py); [xsubgpp2.asm](../../../probes/bios/spec/xsubgpp2.asm), [evidence/AE_xsubgpp2_msx2.out](../../../evidence/AE_xsubgpp2_msx2.out), decoded by [xsubgpp2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubgpp2_decode.py) into [AE_xsubgpp2_msx2_decoded.out](../../../evidence/AE_xsubgpp2_msx2_decoded.out)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- One character to the graphics screen, active only in SCREEN 5-8; in: A, the character code;
  out: none; registers: none changed [P TH A1 SUB-ROM: GRPRT].
- The main-ROM entry ($008D) calls the sub-ROM in SCREEN 5-8 and takes the logical operation code
  in LOGOPR ($FB02) [P TH A1 MAIN-ROM: GRPPRT; legend `*2`]. The sub-ROM entry reads LOGOPR too
  [M xsubgpp2 cases 8, 9, 11].
- "Active only in SCREEN 5-8": in SCREEN 2 nothing is drawn in the character cell, but GRPACX still advances and
  ATRBYT := FORCLR [M xsubgpp case 6; xsubgpp2 case 6]; SCREEN 3 and 4 the same way [M G 45, 46].
- Position: GRPACX ($FCB7) / GRPACY ($FCB9); the colour FORCLR ($F3E9), with ATRBYT ($F3F2) := FORCLR [M, see
  Measured]; the font from CGPNT ($F91F) [M G 0-46, a font of the probe's own].
- Advance, wrap, bottom edge and control codes: see Measured.
- The glyph's 0 pixels are drawn in BAKCLR, and a T-operation makes the colour-0 pixels of either kind
  transparent [M, see Measured].
- How it draws (CPU writes, PSET / LMMC commands) and whether it waits for CE is [A]; the page is
  ACPAGE [M G 38].
- Interrupts after: ON [M xsubgpp, xsubgpp2, every case, entered with them off].

**Measured** [M] (the same on all three references; FORCLR $05, ATRBYT $0A, BAKCLR $03 all different unless named,
the windows preset $0F):
- **The cell.** The glyph is drawn as an 8 x 8 cell at GRPACX / GRPACY: its 1 pixels in **FORCLR** (not the ATRBYT
  found at entry), its 0 pixels in **BAKCLR** -- the whole cell is written [M xsubgpp case 0; xsubgpp2 case 10]. The
  same in SCREEN 5, per pixel: at X 11 the cell covers X 11-18 and pixels 10 and 19, which share their bytes, are left
  [M xsubgpp case 2; xsubgpp2 case 7].
- **ATRBYT := FORCLR** after a printable character ($05; $00 with FORCLR 0) [M xsubgpp2 cases 0, 1, 5-11]; after CR
  ATRBYT keeps its $0A [M xsubgpp2 cases 2-4]. Whether the pixels are drawn from FORCLR or from the ATRBYT just set
  cannot be told apart from outside the call; the result is the same.
- **LOGOPR is honoured for both kinds of pixel.** XOR (3) over $0F: 1 pixels $0A = $0F XOR FORCLR, 0 pixels $0C = $0F
  XOR BAKCLR [M xsubgpp2 case 8]. TIMP (8) with BAKCLR 0: the 0 pixels are left, the 1 pixels drawn; with FORCLR 0: the
  1 pixels left, the 0 pixels drawn [M xsubgpp2 cases 9, 11]. With both colours non-zero TIMP draws the whole cell
  [M xsubgpp case 1].
- **The advance.** GRPACX += 8 after a character [M xsubgpp case 0]. **CR ($0D): GRPACX := 0 and a line feed**
  [M xsubgpp case 3].
- **The right edge.** A character at X 250 is drawn at X 250-255 only (its first 6 columns, rows 10-17); nothing
  appears at X 0-15 of rows 8-27; then GRPACX := 0 and a line feed (GRPACY 10 -> 18) [M xsubgpp case 4; xsubgpp2
  case 0]. The wrap starts at X 248 (504 in SCREEN 6 and
  7) [M G 11-20].
- **The line feed** (from CR or the right-edge wrap): GRPACY + 8 when that is at most 211, otherwise 0 -- CR at Y 203
  gives 211, at Y 204 and 207 gives 0; 'A' at (250, 207) gives (0, 0) [M xsubgpp2 cases 1-4]. No scroll: rows 0-19 at
  X 0-15 are untouched [M the same cases]. A character at Y 207 is clipped at row 211: rows 207-211 drawn, 212-215
  left [M xsubgpp2 case 1]; one at Y 207 with no line feed due leaves GRPACY 207 [M xsubgpp case 5].
  With 192 lines the limit is the same 211: (250, 184) goes on to (0, 192), and a character at Y 187 is drawn into rows
  192-194 [M G 39-41].
- **SCREEN 2.** Nothing is written to the pattern bytes $0100-$023F or the colour bytes $2100-$223F (the character
  cell of (10, 10) is $0108-$010F / $2108-$210F); GRPACX += 8 [M xsubgpp case 6; xsubgpp2 case 6].
- **Registers.** A, BC, DE, HL and IY kept (garbage in) [M xsubgpp2, every case]; IX := $000C after a printable
  character, IX ($0089, EXTROM's) kept after CR [M the same]; F is not a defined output ($60 in xsubgpp, $28 in
  xsubgpp2) [A]. Interrupts ON.

`G n` = [xsubgpp3.asm](../../../probes/bios/spec/xsubgpp3.asm) case n, the same on all three references
([evidence/AE_xsubgpp3_msx2_decoded.out](../../../evidence/AE_xsubgpp3_msx2_decoded.out)):
- **CLOC and CMASK** := the character's GRPACX and GRPACY in SCREEN 8, when it is drawn; CR and a character below the screen
  leave them [M] ([xsc10.asm](../../../probes/bios/spec/xsc10.asm)).
- **Control codes.** 13 is CR and a line feed; $00, $08, $0A and $1F do nothing, ATRBYT included; $7F is printed
  [M G 28-34]. **$01** only sets GRPHED; the next character $41 then prints glyph $01, and $0D is still a CR
  [M G 35-37].
- **From outside the screen** (X 256 in SCREEN 5, X or Y -3, Y 212) nothing is drawn and the position stays, but
  ATRBYT := FORCLR [M G 21-24].
- **A character clipped at the right edge is sheared.** All 64 pixels are sent, and the VDP starts its next line at the
  edge, so the pixels cut off one line begin the next [M G 13, 14, 18, 19].
- **The colours** are masked to the pixel's bits: FORCLR 7 is 3 in SCREEN 6, $C3 is 3 in SCREEN 5 and whole in SCREEN 8;
  ATRBYT keeps the whole byte [M G 2, 5, 6]. SCREEN 6 and 7 draw per pixel too [M G 3, 4].
- **LOGOPR's** low nibble counts ($13 as 3) [M G 7-10].
- GXPOS / GYPOS are not read or changed [M G 0-46].

**SCREEN 10** of the MSX2+ has 16 palette colours: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10).

### Open (not measured)

The sets [PG], [LG], [LN], [MD], [SN] and [R9] are defined on [the concept page](../concepts/graphics-cursor.md#shared-measurement-setup-every-pages-matrix-assumes-it).

Every case runs on all three references; each machine's result is recorded on its own, and a rule that holds on one generation only names it ([the concept page](../concepts/graphics-cursor.md)). `—` = not measured yet; `n/a` = the mode does not exist on that machine.

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| GP-02 | A 'A' | FORCLR 9, ATRBYT 4, BAKCLR 2, LOGOPR 0, over a patterned background | the colour cell; ATRBYT after; whether the glyph's 0 pixels become BAKCLR or stay (SCREEN 8 / 5: FORCLR, BAKCLR, ATRBYT := FORCLR) | S8, S5 | S8, S5 | S8, S5 |
| GP-04 | A 'A' | LOGOPR 8 with FORCLR = ATRBYT = 0 (so the result does not hang on GP-02's answer) | TIMP with the colour 0: nothing drawn (SCREEN 8, FORCLR 0: the 1 pixels left, the 0 pixels in BAKCLR) | S8 | S8 | S8 |
| GP-05 | A 'A' | LOGOPR 8 and 0, FORCLR 9, BAKCLR 0 (TIMP skips only colour 0, so BAKCLR must be 0 to separate) and LOGOPR 3 over a patterned background | the 0 pixels drawn in BAKCLR under IMP and skipped under TIMP, or never drawn (SCREEN 8: drawn under PSET / XOR, skipped under TIMP with BAKCLR 0) | S8 | S8 | S8 |
| GP-14 | A 'A' | a long LMMV running at entry; R#45 garbage; [SN] | waits for CE vs corrupts; command registers' residue; commands in the port log; RAM changed (PATWRK?) | — | — | — |
| GP-15 | garbage in BC, DE, HL, IX, IY, F; DI and EI | SCREEN 5 | "registers: none" (A? F?) and the interrupt state after (SCREEN 8: A, BC, DE, HL, IY kept, IX $000C, EI after DI) | S8, DI | S8, DI | S8, DI |
| GP-16 | A 'A' | SCRMOD 10-12 (FS-A1WSX) | drawing in the YJK modes | n/a | n/a | SCREEN 11, 12: as SCREEN 8; SCREEN 10: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10) [M xsc10] |
| GP-17 | the GP-01, GP-03, GP-12 and GP-16 inputs | called at the main-ROM GRPPRT ($008D) | the main entry: forwards in 5-8 (`*2`), reads LOGOPR ("0 to 8"), and in SCREEN 2-4 draws the MSX1 way | — | — | — |
| GP-18 | A 'A' | SCREEN 2 / 4 with R#25 CMD set and clear; R#26 / R#27 (horizontal scroll) non-zero | the MSX2+ sub-ROM's drawing outside 5-8, and whether scroll offsets enter the position -- per machine (on the V9938 there is no R#25: the MSX2 rows are the baseline) | — | — | — |

The runs of C-BIOS: [AE_xsubgpp3_msx2.out](../../../evidence/AE_xsubgpp3_msx2.out).

The test is `make msx2stage-acceptance`.
