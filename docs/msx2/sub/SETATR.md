<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `SETATR` (sub-ROM $0099) — set the graphics colour

`SETATR` sets the colour for the calls that draw.

| | |
|---|---|
| **In** | A: the colour |
| **Out** | carry: set when the colour was refused. Interrupts are on |
| **Changed** | F |
| **Kept** | A, BC, DE, HL |
| **Uses** | `ATRBYT` (`$F3F2`): the colour goes here |

0 to 15 is allowed in SCREEN 2 to 5, 7 and 10; anything else is refused and `ATRBYT` stays as it was. SCREEN 8, 11 and 12 take 0 to 255. SCREEN 6 takes everything and uses the low two bits; there `ATRBYT` becomes five times the
colour (3 gives 15). The handbook doesn't list this entry.

This is a call in the sub-ROM: put its address, `$0099`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None in `ATRBYT` and the carry. On the MSX2+, one undocumented flag is that of the MSX2 machines.

## On the turbo R

On the FS-A1GT and FS-A1ST: xsubgc gives the same bytes as on the FS-A1WSX, on both models; xsubgc2 too, except R#36 = $80 (the boot's last VDP command) and VDP S#2 (read at a random moment) in its state records ([AE_trall/xsubgc.out](../../../evidence/AE_trall/xsubgc.out), [AE_trall/xsubgc2.out](../../../evidence/AE_trall/xsubgc2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The concept page](../concepts/graphics-cursor.md); the MSX1 [SETATR](../../bios/SETATR.md);
[SETC](SETC.md), [NVBXLN](NVBXLN.md), [NVBXFL](NVBXFL.md) (ATRBYT's readers).

## How it was measured

> **Spec:** DRAFT 1

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubgc.asm](../../../probes/bios/spec/xsubgc.asm), [evidence/AE_xsubgc_msx2.out](../../../evidence/AE_xsubgc_msx2.out), decoded by `evidence/xsubgc_decode.py@75c35e018`; the separating cases [xsubgc2.asm](../../../probes/bios/spec/xsubgc2.asm), [evidence/AE_xsubgc2_msx2.out](../../../evidence/AE_xsubgc2_msx2.out), decoded by [evidence/xsubgc2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubgc2_decode.py) into [evidence/AE_xsubgc2_msx2_decoded.out](../../../evidence/AE_xsubgc2_msx2_decoded.out)). `[G1]` = the first run, `[G2 Ann]` = the second run's SETATR records.

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- No published entry at $0099 [P TH A1 SUB-ROM, by absence]; a callable entry on all three references [M] (case SA-00).
- In: A, the colour. Out: ATRBYT ($F3F2) := A and the carry clear when A is in range; ATRBYT kept
  and the carry set otherwise [M, below; SCREEN 6 stores a transform of A]. ATRBYT's cell: [P TH A4].
- The range: 0-15 in SCREEN 2, 5, 7; SCREEN 3 and 4 as SCREEN 2 ([setatr.msx2.out](../../../probes/basic/answers/setatr.msx2.out)); none in SCREEN 6 and 8 [M, below].
- A, BC, DE, HL and IY kept; interrupts on afterwards ([msx2calls_probe.out](../../../evidence/msx2calls_probe.out)).

**Measured** [M] (the same on all three references, except one undocumented flag bit, below). Each case: CHGMOD,
then FORCLR := 7 and ATRBYT := 5 by hand, SETATR, ATRBYT and F read at once [G2 A01-A17]. The range depends on the mode:
- **SCREEN 2, 5, 7: 0-15.** A $0F stored, carry clear (F $98); A $10 and $FF refused, ATRBYT kept at 5, carry set
  (F $41 for $10) [G2 A06-A09, A13, A14] (SCREEN 7: only A $10 run).
- **SCREEN 8: no test.** A $10, $80, $FF stored, carry clear (F $10, $90, $BC) [G2 A10-A12].
- **SCREEN 6: no test, and the value is transformed: ATRBYT := (A AND 3) x 5** -- the 2-bit colour copied into both
  halves of the nibble. A 1 -> $05, 2 -> $0A, 3 -> $0F, 4 -> $00, $0B -> $0F, $0E -> $0A, $0F -> $0F, $10 -> $00; the
  carry clear every time [G2 A01-A05, A15-A17]. This is why the first run's SCREEN 6 ATRBYT read $0F after SETATR $0B
  [G1] (that record was read at the end of the point, after SETC and READC; [G2] reads it right after SETATR).
- F beyond the carry: the values above. For A $FF in SCREEN 5 the NMS 8250 and HB-F900 give F $A9, the FS-A1WSX $89
  (bit 5, undocumented) [G2 A08].

**SCREEN 10** of the MSX2+ has 16 palette colours: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10).

### Open (not measured)

The sets [PG], [LG], [LN], [MD], [SN] and [R9] are defined on [the concept page](../concepts/graphics-cursor.md#shared-measurement-setup-every-pages-matrix-assumes-it).

Every case runs on all three references; each machine's result is recorded on its own, and a rule that holds on one generation only names it ([the concept page](../concepts/graphics-cursor.md)). `—` = not measured yet; `n/a` = the mode does not exist on that machine.

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| SA-00 | A 5 | SCREEN 5 | a callable entry vs not | [M] callable | [M] callable | [M] callable |
| SA-01 | A 1, 2, 3, 4, 15, 16 | SCREEN 6, ATRBYT 5 and FORCLR 7 planted | the SCREEN 6 range: 4 vs 16 | [M] neither: no test, (A AND 3) x 5, carry clear [G2 A01-A05, A15-A17] | [M] same | [M] same |
| SA-02 | A 15, 16, $FF | SCREEN 5, 7, ATRBYT 5 planted | the 4-bit range | [M] 0-15; 16 / $FF kept 5, carry set [G2 A06-A09] | [M] same | [M] same (F $89 for $FF) |
| SA-03 | A 16, $80, $FF | SCREEN 8, ATRBYT 5 planted | all 256 accepted vs the 4-bit test applied anyway: **the case that shows whether the range depends on the mode** | [M] all accepted, carry clear [G2 A10-A12] | [M] same | [M] same |
| SA-04 | A 4, 16 | SCRMOD 2, 3, 4 | the MSX1 range through the sub-ROM in the MSX1-shaped modes (SA-04 alone does not show mode dependence: under a fixed 0-15 test every mode agrees; SA-01 / SA-03 do) | [M] SCREEN 2: 15 stored, 16 refused [G2 A13, A14]; 3 / 4 — | [M] same | [M] same |
| SA-05 | A 7, entry F $00 / $FF, garbage in all registers | each mode | F beyond the carry (MSX1: CP $10 then CCF); registers kept | — | — | — |
| SA-06 | A 5 | ATRBYT $77, the byte at $F3F3 $66 | which cell is written (the handbook's $F3F3 / $F3F2 conflict) | — | — | — |
| SA-07 | A 16, $FF | SCRMOD 10-12 (FS-A1WSX) | the range in the YJK modes | n/a | n/a | SCREEN 11, 12: as SCREEN 8; SCREEN 10: [the rule of SCREEN 10](../concepts/screen-modes.md#the-pixels-of-screen-10) [M xsc10] |
| SA-08 | A 5; A 16 | SCREEN 5; [SN] | only ATRBYT changes in RAM; no VDP access | — | — | — |
| SA-09 | A 16, $80 | SCREEN 6, 8, called at the main-ROM SETATR ($011A) | the main entry forwards in SCREEN 5-8 vs the MSX1 0-15 test | — | — | — |

The test is `make msx2stage-acceptance`.
