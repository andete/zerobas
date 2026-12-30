<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `NVBXFL` (sub-ROM $00CD) — draw a filled box

`NVBXFL` draws a filled box.

| | |
|---|---|
| **In** | BC and DE: X and Y of one corner; `GXPOS` and `GYPOS` (`$FCB3`, `$FCB5`): the opposite corner |
| **Out** | nothing. The box is finished, and interrupts are on |
| **Changed** | AF, BC, DE, HL and IX. When the corner in `GXPOS` and `GYPOS` was off the screen, they get the place at the edge |
| **Uses** | `ATRBYT` (`$F3F2`): the colour; `LOGOPR` (`$FB02`): the logical operation; `ACPAGE` (`$FAF6`): the page |

It is for SCREEN 5 to 8. The corners can be given in any order. A point off the screen is brought back to the edge.

The handbook puts the colour at `$F3F3`, but it is `$F3F2` that is read.

This is a call in the sub-ROM: put its address, `$00CD`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None on the screen. After the box, the two MSX2 machines give the VDP a search command that draws nothing; the MSX2+ and C-BIOS don't. A and F return other values.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models except A and F in xsubbox cases 3 and 6 and xsubbox2 cases 7-9: A is a VDP S#2 read there, as on the A1WSX, and its value depends on the moment (timing; the A1GT and A1ST differ the same way) ([AE_trall/xsubbox.out](../../../evidence/AE_trall/xsubbox.out), [AE_trall/xsubbox2.out](../../../evidence/AE_trall/xsubbox2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The concept page](../concepts/graphics-cursor.md); [NVBXLN](NVBXLN.md); [SETATR](SETATR.md).

## How it was measured

> **Spec:** DRAFT 1

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubbox.asm](../../../probes/bios/spec/xsubbox.asm), [evidence/AE_xsubbox_msx2.out](../../../evidence/AE_xsubbox_msx2.out), decoded by [xsubbox_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubbox_decode.py); [xsubbox2.asm](../../../probes/bios/spec/xsubbox2.asm), [evidence/AE_xsubbox2_msx2.out](../../../evidence/AE_xsubbox2_msx2.out), decoded by [xsubbox2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubbox2_decode.py) into [AE_xsubbox2_msx2_decoded.out](../../../evidence/AE_xsubbox2_msx2_decoded.out)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- Draws a painted box; in: start X in BC, Y in DE; end X in GXPOS ($FCB3), Y in GYPOS ($FCB5); the
  colour in ATRBYT, given as **$F3F3**; the logical operation code in LOGOPR ($FB02); out: none;
  registers: all [P TH A1 SUB-ROM: NVBXFL]. ATRBYT is $F3F2 in [P TH A4]; the call reads $F3F2 [M xsubbox cases 2,
  6: SCREEN 8 and 5].
- Called through EXTROM, IX = $00CD [P TH A1 SUB-ROM, preamble]; EXTROM keeps IY and the alternate
  registers [P TH A1 MAIN-ROM: EXTROM].
- The fill: one LMMV (per pixel, logical operation in R#46's low nibble) [M xsubbox2 cases 7-9, 13, the port log;
  the command P TH 4 §6.5.8], with DIX / DIY from the corner order -- the corners are NOT sorted (see Measured).
- The modes, the page, clipping and the cells left: measured below; SCREEN 10-12 are open.

**Measured** [M] (the same pixels on all three references; SCREEN 8 and SCREEN 5; every OUT to $99 / $9B logged in
xsubbox2):
- **The pixels.** The box (BC, DE)-(GXPOS, GYPOS) filled, both corners inclusive, in either corner order [M xsubbox
  cases 2, 3, 6; xsubbox2 cases 7, 8]. Per pixel: in SCREEN 5 the box (11, 10)-(20, 15) leaves pixels 10 and 21, which
  share their bytes with 11 and 20, untouched [M xsubbox2 case 9]. **The colour is ATRBYT at $F3F2**, not the
  handbook's $F3F3: with $F3F2 $05 and $F3F3 $0A every drawn pixel is $05 [M xsubbox cases 2, 6]. LOGOPR is honoured:
  XOR over $0C gives $09 [M xsubbox2 case 13].
- **The command.** One LMMV: DX / DY = (BC, DE), NX = |GXPOS - BC| + 1, NY = |GYPOS - DE| + 1, CLR = ATRBYT, ARG = DIX
  / DIY pointing from (BC, DE) towards (GXPOS, GYPOS) ($00 for (10, 10)-(20, 15), $0C for (20, 15)-(10, 10)), CMD = $80
  OR LOGOPR; then a wait for CE [M xsubbox2 cases 7-9, 13, the logs].
- **Then, on the HB-F900 and NMS 8250 only**, a second command: R#32-R#35 := the LMMV's NY and NX words (SX = NY,
  SY = NX: (6, 11) for the 11 x 6 box), R#44 := the LMMV's command byte ($80 OR LOGOPR), R#45 := $04, R#46 := $60 -- a
  SRCH [M xsubbox2 cases 7-9, 13, the $99 log]. It writes no VRAM in the windows read; what it leaves in S#2 / S#8-S#9
  is unmeasured. The FS-A1WSX issues the LMMV alone [M the same cases].
- **After.** GRPACX / GRPACY kept (markers 77 / 33) and GXPOS / GYPOS kept (the corner was on the screen) [M xsubbox2 cases 7-9, 13; xsubbox cases 2,
  3, 6]. The residue R#44 / R#45 is the last command's: $80 (or $83) / $04 on the MSX2s (the SRCH), $05 / $00 forward
  and $05 / $0C reversed on the FS-A1WSX (the LMMV); on all three R#36 = BC and R#38 = the row past the last one
  filled (16 forward, 9 reversed) [M xsubbox cases 2, 3, 6]. A /
  F are not defined outputs: A $00, F $54 on the MSX2s; A $0C / $0E, F $88 on the FS-A1WSX [M the same cases; A].

`F n` = [xsubfill.asm](../../../probes/bios/spec/xsubfill.asm) case n, the same on all three references
([evidence/AE_xsubfill_msx2_decoded.out](../../../evidence/AE_xsubfill_msx2_decoded.out)):
- **Every corner order** starts at (BC, DE), with DIX / DIY towards the other corner: ARG $00, $0C, $04, $08 [M F 0-3].
  A box one pixel wide or high has NX or NY 1; equal coordinates give direction 0 [M F 4-8].
- **Clipping.** (-5, 10)-(300, 250) fills (0, 10)-(255, 211) in SCREEN 5, to X 511 in SCREEN 6; a box wholly outside
  becomes the one pixel (255, 211) [M F 9-13]. GXPOS / GYPOS hold the clipped corner afterwards.
- **The page:** ACPAGE x 256 is added to DY [M F 15-17]. **The colour** goes to the VDP as the whole byte in every mode
  [M F 18-20]. **LOGOPR's** low nibble is passed on, undefined codes too ($1B as $B) [M F 21-23].
- **SCREEN 2-4:** the corners are scaled to the multicolour grid (a quarter), and the LMMV is sent all the same:
  (10, 10)-(40, 30) fills (2, 2)-(10, 7) [M F 24-27].
- **It waits for the fill to end:** S#2's CE is 0 on return, after a full SCREEN 8 page too [M F 14].
- CLOC / CMASK and GRPACX / GRPACY are kept; called through EXTROM with interrupts off, it returns with them on
  [M F 0-27].

**SCREEN 10** of the MSX2+ has 16 palette colours: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10).

### Open (not measured)

The sets [PG], [LG], [LN], [MD] and [SN] are defined on [the concept page](../concepts/graphics-cursor.md#shared-measurement-setup-every-pages-matrix-assumes-it).

Every case runs on all three references; each machine's result is recorded on its own, and a rule that holds on one generation only names it ([the concept page](../concepts/graphics-cursor.md)). `—` = not measured yet; `n/a` = the mode does not exist on that machine.

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| BF-09 | the same | a command running at entry; R#45 garbage | waits for CE; ARG rewritten | — | — | — |
| BF-10 | the same | [SN] | S#2 on return (returns before the fill ends, a large box); the command residue and count (measured S8: LMMV + SRCH on the MSX2s, LMMV alone on the FS-A1WSX); S#2 / S#8-S#9 after the SRCH | count only | count only | count only |
| BF-12 | garbage in all registers; DI / EI | SCREEN 5 | what "all" covers; interrupts after | — | — | — |
| BF-13 | (10, 10)-(40, 30) | SCRMOD 2, 3, 4 with [MD]; 10-12 (FS-A1WSX only) | other modes | — | — | — |
| BF-14 | (10, 10)-(40, 30) | SCREEN 2 / 4 with R#25 CMD set and clear | filled boxes outside 5-8 on the V9958 -- per machine (on the V9938 there is no R#25: the MSX2 rows are the baseline) | — | — | — |

The runs of C-BIOS: [AE_xsubfill_msx2.out](../../../evidence/AE_xsubfill_msx2.out).

The test is `make msx2stage-acceptance`.
