<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `READC` (sub-ROM $0095) — read the colour of the current pixel

`READC` reads the colour of the dot at the current position.

| | |
|---|---|
| **In** | nothing |
| **Out** | A: the colour. Interrupts are on |
| **Changed** | F |
| **Kept** | BC, DE, HL |
| **Uses** | `CLOC` (`$F92A`) and `CMASK` (`$F92C`): the position, as [MAPXYC](MAPXYC.md) sets it; `ACPAGE` (`$FAF6`): the page |

The colour is 0 to 15 in SCREEN 5 and 7, 0 to 3 in SCREEN 6 and 0 to 255 in SCREEN 8. In SCREEN 2 to 4 it reads the blocks of SCREEN 3; for SCREEN 2 and 4 use the main ROM's
[READC](../../bios/READC.md). The handbook doesn't list this entry.

This is a call in the sub-ROM: put its address, `$0095`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: xsubgc gives the same bytes as on the FS-A1WSX, on both models; xsubgc2 too, except R#36 = $80 (the boot's last VDP command) and VDP S#2 (read at a random moment) in its state records ([AE_trall/xsubgc.out](../../../evidence/AE_trall/xsubgc.out), [AE_trall/xsubgc2.out](../../../evidence/AE_trall/xsubgc2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The concept page](../concepts/graphics-cursor.md); the MSX1 [READC](../../bios/READC.md);
[MAPXYC](MAPXYC.md), [SETC](SETC.md), [SCANR](SCANR.md) / [SCANL](SCANL.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubgc.asm](../../../probes/bios/spec/xsubgc.asm), [evidence/AE_xsubgc_msx2.out](../../../evidence/AE_xsubgc_msx2.out), decoded by `evidence/xsubgc_decode.py@75c35e018`; the separating cases [xsubgc2.asm](../../../probes/bios/spec/xsubgc2.asm), [evidence/AE_xsubgc2_msx2.out](../../../evidence/AE_xsubgc2_msx2.out), decoded by [evidence/xsubgc2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubgc2_decode.py) into [evidence/AE_xsubgc2_msx2_decoded.out](../../../evidence/AE_xsubgc2_msx2_decoded.out)). `[G1]` = the first run, `[G2 Pnn]` / `[G2 STATE]` = the second run's records.

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- No published entry at $0095 [P TH A1 SUB-ROM, by absence]; a callable entry on all three references [M] (case RD-00).
- In: CLOC / CMASK, as [MAPXYC](MAPXYC.md) left them [A]. Out: A, the colour: 0-15 (SCREEN 5, 7),
  0-3 (6), 0-255 (8) [M, below]; the pixel layout is [P TH 4 §3.6-§3.9].
- If the POINT command is used, its result comes from S#7 and the call writes R#32-R#35, R#45,
  R#46 [P TH 4 §6.5.12 for the command; its use here A].
- ACPAGE's part: [A]. Changes nothing else [A, as MSX1]; interrupts after: [A] (MSX1: on).

**Measured** [M] (the same on all three references; CHGMOD's state: LOGOPR 0, ACPAGE 0, LN 1 in SCREEN 5-8, no
command running [G2 STATE]): **READC returns the pixel's field from VRAM**, right-aligned -- not ATRBYT, not a copy of
the last SETC. Planted bytes read with no SETC before, ATRBYT set to something else (the decoded file's `READC1`):
- SCREEN 5, byte $A5 with ATRBYT 9: X even $0A, X odd $05 [G2 P01, P02]. SCREEN 7 at X 300 / 301: $0A / $05
  [G2 P09, P10] (X past 255 reaches the byte X / 2).
- SCREEN 6, byte $1B (fields 00 01 10 11) with ATRBYT 1: X 0..3 give $00, $01, $02, $03 [G2 P04-P07].
- SCREEN 8, byte $C3 with ATRBYT $5A: $C3 [G2 P11].
- SCREEN 2, 3, 4 (the multicolour form, [MAPXYC](MAPXYC.md)), byte $A5 at CLOC: CMASK $F0 gives $0A, $0F gives $05
  [G2 P12-P29].
- After SETC, READC returns what SETC wrote: $0B in SCREEN 2, 5, 7, 8 and $03 in SCREEN 6 [G1]; ATRBYT $1A written
  into a low nibble reads back $0A [G2 P03].
- READC leaves the byte as it was (the decoded `byte(after READC1)` is the planted byte in every case).

**With CLOC, CMASK and ACPAGE set by hand** [M] ([xsubgc3.asm](../../../probes/bios/spec/xsubgc3.asm), [evidence/AE_xsubgc3_msx2_decoded.out](../../../evidence/AE_xsubgc3_msx2_decoded.out); the same on all three references):
- **SCREEN 5-8** is the VDP's POINT at X = CLOC, Y = CMASK on page ACPAGE: R#32-R#35 hold them, R#45 is 0. F is chance.
- **SCREEN 2, 3 and 4** share one rule: the high nibble when CMASK bit 7 is set, else the low one; F is that of `and $0F`.
  The byte is at **CLOC AND $3FFF** on page ACPAGE by [NRDVRM](NRDVRM.md)'s rule. [SETC](SETC.md) uses all 16 bits of CLOC, so from
  $4000 up the two calls address different bytes: with $A5 at $0C22C and CLOC $C22C, READC returns the nibble at $0022C.
- BC, DE and HL are kept, and interrupts are on afterwards.

**The main ROM's READC ($011D)** on these machines: in SCREEN 5-8 the same POINT. In SCREEN 2 and 4 it is the MSX1
[READC](../../bios/READC.md): the pattern bit picks a nibble of the colour byte. In SCREEN 0, 1 and 3 it returns a nibble of the pattern
byte, although the main SETC sets a bit there in SCREEN 0 and 1. Interrupts are on afterwards.

**SCREEN 10** of the MSX2+ has 16 palette colours: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10).

### Open (not measured)

The sets [PG], [LG], [LN], [MD], [SN] and [R9] are defined on [the concept page](../concepts/graphics-cursor.md#shared-measurement-setup-every-pages-matrix-assumes-it).

Every case runs on all three references; each machine's result is recorded on its own, and a rule that holds on one generation only names it ([the concept page](../concepts/graphics-cursor.md)). `—` = not measured yet; `n/a` = the mode does not exist on that machine.

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| RD-00 | — | SCREEN 5, CLOC / CMASK from MAPXYC (10, 10) | a callable entry vs not | [M] callable [G1] | [M] callable | [M] callable |
| RD-01 | MAPXYC (X even / odd, Y 7) | SCREEN 5, byte $A5 there, ATRBYT 9, no SETC before | the nibble read ($A vs $5): the cursor model's mask; the pixel vs ATRBYT | [M] $0A / $05 [G2 P01, P02] | [M] same | [M] same |
| RD-02 | MAPXYC X 0..3 | SCREEN 6, byte $1B, ATRBYT 1, no SETC before | each 2-bit field (0, 1, 2, 3) | [M] 0, 1, 2, 3 [G2 P04-P07] | [M] same | [M] same |
| RD-03 | MAPXYC (300, 7) | SCREEN 7 vs 5 | X past 255 | [M] SCREEN 7: $0A / $05 at X 300 / 301 [G2 P09, P10]; SCREEN 5 (planted) — | [M] same | [M] same |
| RD-04 | MAPXYC (9, 9) | SCREEN 8, byte $C3, ATRBYT $5A, no SETC before | the full byte | [M] $C3 [G2 P11] | [M] same | [M] same |
| RD-07 | — | a command running at entry; S#7 garbage; [SN] | POINT used (waits, S#7 changes, R#32-R#35 / R#45 / R#46 residue = the pixel's coordinates and $40) vs CPU read (no command in the port log) | — | — | — |
| RD-08 | — | R#45 with MXS set (expansion RAM) | MXS cleared by the call vs left (the read then comes from expansion RAM) | — | — | — |
| RD-09 | garbage in all registers, F; DI / EI | SCREEN 5 | A's flags, registers kept, the interrupt state | — | — | — |
| RD-10 | — | SCRMOD 2, 3, 4; [MD] | the MSX1 rules through the sub-ROM | [M] not the MSX1 rule: the multicolour nibble in all three [G2 P12-P29]; [MD] — | [M] same | [M] same |
| RD-11 | — | SCRMOD 10-12 (FS-A1WSX) | the value returned in the YJK modes | n/a | n/a | SCREEN 11, 12: as SCREEN 8; SCREEN 10: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10) [M xsc10] |
| RD-13 | MAPXYC (10, 10) | SCREEN 2 with R#25 CMD set and clear | POINT in a non-bitmap mode on the V9958 -- per machine (on the V9938 there is no R#25: the MSX2 rows are the baseline) | — | — | — |

The runs of C-BIOS: [AE_xsubgc3_msx2.out](../../../evidence/AE_xsubgc3_msx2.out).

The test is `make msx2stage-acceptance`.
