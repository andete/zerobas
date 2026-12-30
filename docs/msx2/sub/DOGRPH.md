<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `DOGRPH` (sub-ROM $0085) — draw a line

`DOGRPH` draws a line between two points.

| | |
|---|---|
| **In** | BC and DE: X and Y of one end; `GXPOS` and `GYPOS` (`$FCB3`, `$FCB5`): the other end |
| **Out** | nothing. Interrupts are on |
| **Changed** | AF |
| **Kept** | BC, DE, HL |
| **Uses** | `ATRBYT` (`$F3F2`): the colour; `LOGOPR` (`$FB02`): the logical operation; `ACPAGE` (`$FAF6`): the page |

It is for SCREEN 5 to 8. A point off the screen is first brought back to the edge, so a line that is partly off the screen gets another slope. The call returns while the VDP may still be
drawing. The current position doesn't change. The handbook doesn't list this entry.

This is a call in the sub-ROM: put its address, `$0085`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models except A and F in xsubbox cases 3 and 6 and xsubbox2 cases 7-9: A is a VDP S#2 read there, as on the A1WSX, and its value depends on the moment (timing; the A1GT and A1ST differ the same way) ([AE_trall/xsubbox.out](../../../evidence/AE_trall/xsubbox.out), [AE_trall/xsubbox2.out](../../../evidence/AE_trall/xsubbox2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The concept page](../concepts/graphics-cursor.md); [NVBXLN](NVBXLN.md), [GRPPRT](GRPPRT.md),
[SETC](SETC.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubbox.asm](../../../probes/bios/spec/xsubbox.asm), [evidence/AE_xsubbox_msx2.out](../../../evidence/AE_xsubbox_msx2.out), decoded by [xsubbox_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubbox_decode.py); [xsubbox2.asm](../../../probes/bios/spec/xsubbox2.asm), [evidence/AE_xsubbox2_msx2.out](../../../evidence/AE_xsubbox2_msx2.out), decoded by [xsubbox2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubbox2_decode.py) into [AE_xsubbox2_msx2_decoded.out](../../../evidence/AE_xsubbox2_msx2_decoded.out)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- No published entry at $0085 [P TH A1 SUB-ROM, by absence]; the name and address are the C-BIOS
  peer's. The entry is callable [M xsubbox case 4; xsubbox2 cases 10-12, 14, 15; SCREEN 8].
- Called through EXTROM, IX = $0085 [P TH A1 SUB-ROM, preamble].
- In: BC, DE one end; GXPOS ($FCB3), GYPOS ($FCB5) the other; the colour ATRBYT at $F3F2; the logical operation
  LOGOPR ($FB02) [M, see Measured]. GRPACX / GRPACY are not read [M].
- By the LINE command in every mode measured, SCREEN 2-8 [M D 0-25], SCREEN 2-4 included: the coordinates there are
  SCALXY's multicolour ones, and no VRAM byte is written by the CPU [M D 21-25: nothing sent to port $98]. What the
  VDP does with a command in SCREEN 2-4 is the chip's affair, not recorded.
- Registers after: A = the command byte and F its flags (see Measured); BC, DE and HL as given; interrupts on,
  entered with DI or EI, through EXTROM (whether the call or EXTROM enables them is not separated) [M D 0-25].

**Measured** [M] (the same on all three references, SCREEN 8; every OUT to $99 / $9B logged in xsubbox2):
- **The points.** With BC / DE, GXPOS / GYPOS and GRPACX / GRPACY all different, the line drawn **joins (BC, DE) and
  (GXPOS, GYPOS)**: (20, 15)-(23, 9) [M xsubbox case 4]; (11, 14)-(21, 11) and the same pair swapped give the same
  pixels, both ends inside the window with 2 pixels to spare and no pixel past either end [M xsubbox2 cases 10, 11];
  likewise (11, 11)-(21, 14) and its swap [M xsubbox2 cases 14, 15]. GRPACX / GRPACY are neither used nor updated
  (10 / 10, then markers 77 / 33); GXPOS / GYPOS kept [M the same cases].
- **The command.** One LINE, after a wait for CE (none after it): it starts at the end with the SMALLER Y and runs
  down (DIY 0), DIX towards the other end, whichever register pair holds which end -- (23, 9) with ARG $05, (21, 11)
  with ARG $04, (11, 11) with ARG $00; MAJ = the longer axis, NX the longer and NY the shorter difference [M xsubbox
  case 4 residue; xsubbox2 cases 10, 11, 14, 15, the $9B log]. For equal Ys see D 0 below.
- **The colour is ATRBYT at $F3F2**, not the handbook's $F3F3 (a cell named for [NVBXLN](NVBXLN.md)): with $F3F2 $05
  and $F3F3 $0A every drawn pixel is $05; CLR = $05 [M xsubbox case 4; xsubbox2 case 10].
- **LOGOPR** goes into R#46: CMD = $70 OR LOGOPR's low four bits; OR over $08 draws $0D [M xsubbox2 case 12]. **A = that command byte**
  ($70; $72 under OR), F $20 / $24 [M xsubbox case 4; xsubbox2 cases 10, 12].

**Measured** [M] (the same bytes on all three references). `D n` = [xdogrph.asm](../../../probes/bios/spec/xdogrph.asm)
case n, every OUT to $98, $99 and $9B logged
([evidence/AE_xdogrph_msx2_decoded.out](../../../evidence/AE_xdogrph_msx2_decoded.out)):
- **The sequence.** A wait for CE, R#17 := $24, then 11 bytes to $9B: R#36-R#46. There is no wait after it.
- **Ends of equal Y: the line starts at (GXPOS, GYPOS)** [M D 0, 1, 18, 21, 22, 25]. Otherwise it starts at the end
  with the smaller Y [M D 2-8, 12]. DIX is set when the other end's X is smaller, and clear when it is equal.
- **MAJ is set (the Y axis is the longer) when the Y difference is at least the X difference**, so at 45 degrees and for
  one point too [M D 4-6, 9].
- **Clipping** is SCALXY's, each end on its own, so a line leaving the screen changes slope: Y 250 and 260 both
  give 211 [M D 14], X -5 and Y -3 give 0 [M D 15, 16]. GXPOS / GYPOS keep the unclipped values.
- **The page:** DY's high byte is ACPAGE [M D 11, 12, 17, 18, 20].
- **LOGOPR is masked to its low four bits:** $8B gives the command byte $7B [M D 10].
- CLOC, CMASK, GRPACX and GRPACY are not written [M D 0-25].

**SCREEN 10** of the MSX2+ has 16 palette colours: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10).

### Open (not measured)

The sets [PG], [LG], [LN], [MD] and [SN] are defined on [the concept page](../concepts/graphics-cursor.md#shared-measurement-setup-every-pages-matrix-assumes-it).

Every case runs on all three references; each machine's result is recorded on its own, and a rule that holds on one generation only names it ([the concept page](../concepts/graphics-cursor.md)). `—` = not measured yet; `n/a` = the mode does not exist on that machine.

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| DG-06 | ATRBYT 9 at $F3F2, 4 at $F3F3 | SCREEN 5 | the colour cell (SCREEN 8: $F3F2) | S8: $F3F2 | S8: $F3F2 | S8: $F3F2 |
| DG-11 | garbage in IY and the alternate registers | SCREEN 5 | the registers xdogrph does not record | — | — | — |
| DG-12 | — | SCRMOD 10-12 (FS-A1WSX) | the YJK modes | n/a | n/a | SCREEN 11, 12: as SCREEN 8; SCREEN 10: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10) [M xsc10] |
| DG-13 | as DG-01 | SCREEN 2 / 4 with R#25 CMD set and clear | lines outside 5-8 on the V9958 -- per machine (on the V9938 there is no R#25: the MSX2 rows are the baseline) | — | — | — |

The runs of C-BIOS: [AE_xdogrph_msx2.out](../../../evidence/AE_xdogrph_msx2.out).

The test is `make msx2stage-acceptance`.
