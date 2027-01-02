<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `SETMLT` (sub-ROM $00F1) — set the VDP up for SCREEN 3

`SETMLT` puts the VDP in SCREEN 3 and leaves video memory and the rest of the work area alone. A program that has filled the tables itself can show them with this call; [INIMLT](INIMLT.md) also clears the screen.

| | |
|---|---|
| **In** | nothing |
| **Out** | nothing. Interrupts are on |
| **Changed** | AF, BC, DE, HL |
| **Kept** | IY and the other register set |
| **Uses** | `MLTNAM`, `MLTCGP`, `MLTATR` and `MLTPAT` (`$F3D1`-`$F3D9`): where the tables are; `DPPAGE` (`$FAF5`): the page they are on; the copies of the VDP registers |

The copies of the VDP registers get the bits of this mode and the places of the tables, and then all registers get the value of their copy. So the border colour is that of `RG7SAV`, and with a cleared `RG1SAV` the screen
goes off. `SCRMOD` doesn't change: the BIOS and BASIC still think that the old mode is on.

This is a call in the sub-ROM: put its address, `$00F1`, in IX and call [EXTROM](../main/EXTROM.md).

The call waits until the VDP has just finished a picture, and comes back at that moment ([measured](../../../evidence/modeframe_probe.out)). That takes up to one picture, 1/50 or 1/60 second.

## Differences from the reference

None on the screen. The registers return other values: on the original machines A is 0 when the display page is 0.

## On the turbo R

On the FS-A1GT and FS-A1ST: every register, VRAM sum and work-area byte is the FS-A1WSX's, on both models. What differs is the machine and the timing, not the call: $FFF8 = $FF as the boot leaves it (the A1WSX $00; no screen-mode call touches it), VDP S#2 read at a random moment, R#36 = $80 before case 0 (the boot's last VDP command), power-on cells, and one JIFFY count in xmode2 case 27 ([AE_trall/xmode.out](../../../evidence/AE_trall/xmode.out), [AE_trall/xmode2.out](../../../evidence/AE_trall/xmode2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The screen-modes page](../concepts/screen-modes.md); [INIMLT](INIMLT.md); MSX1
[SETMLT](../../bios/SETMLT.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xmode.asm](../../../probes/bios/spec/xmode.asm), [evidence/AE_xmode_msx2.out](../../../evidence/AE_xmode_msx2.out), decoded by [evidence/xmode_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xmode_decode.py) into [evidence/AE_xmode_msx2_decoded.out](../../../evidence/AE_xmode_msx2_decoded.out); round 2 [xmode2.asm](../../../probes/bios/spec/xmode2.asm), [evidence/AE_xmode2_msx2.out](../../../evidence/AE_xmode2_msx2.out), decoded by [evidence/xmode2_decode.py@3934b4f4d](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/xmode2_decode.py) into [evidence/AE_xmode2_msx2_decoded.out](../../../evidence/AE_xmode2_msx2_decoded.out)).

Round 3 (2026-12-22): 170 cases over the sub-ROM's and the main ROM's entries, [xsubsm.asm](../../../probes/bios/spec/xsubsm.asm), [evidence/AE_xsubsm_msx2_decoded.out](../../../evidence/AE_xsubsm_msx2_decoded.out).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Case numbers as on [CHGMOD](CHGMOD.md#the-specification): `[M xmode r]` round 1 (every case after a main CHGMOD 0,
copies RG0SAV-RG7SAV := $A5), `[M xmode2 n]` round 2 (entered from another mode with no CHGMOD 0 in between, the
copies $00 or $8F / $FF, FORCLR / BAKCLR / BDRCLR $0A / $05 / $03 or $0E / $0C / $09, the widths and SCRMOD / OLDSCR
given other values, A / F on entry $FF / $FF unless stated, VRAM := $5A and a non-default palette where VRAM is
read). The three references agree on every output except the machine's own constants: R#9 bit 1 (PAL, $02 on the
NMS 8250), the default LINL40 (37 EU, 39 JP) and BDRCLR (4 EU, 7 JP), the font, MODE and $FFF7-$FFFC. The VDP keeps
only some bits of what is written: R#0 $7E, R#1 $7F, R#2 $7F, R#4 $3F, R#6 $3F, R#10 $07, R#11 $03 (a raw OUT of
$FF read back) [M xmode2 29]; the copies keep all 8.

**Interface.**
- In: as INIMLT (MLTNAM .. MLTPAT) [P App. 1, SUB-ROM SETMLT]; the copies RG0SAV, RG1SAV, RG3SAV, RG7SAV. Not
  inputs: A, F, SCRMOD [M xmode2 27, 28].
- Out: **A $00, F $44** whatever A / F were on entry ($FF / $FF and $00 / $00) [M xmode2 27, 28; xmode
  18]; BC, DE, HL changed; IX the entry; IY and the alternates kept [M xmode2 27, 28].
- Interrupts on return: **ON** after a DI entry [M xmode2 27, 28; xmode 18].

**Behaviour.**
- Sets the VDP to MULTI COLOUR [P App. 1, SUB-ROM SETMLT]: **M1 cleared, M2 set** -- RG1SAV $FF (M1 set) gives
  RG1SAV $EF, VDP $6F [M xmode2 27].
- **Only the VDP and the copies change**: SCRMOD, OLDSCR, LINLEN, NAMBAS..ATRBAS, the cursor and the palette are
  left as found -- SCRMOD stays 0 where a write would give 3 [M xmode2 27, 28; xmode 18]; VRAM was not read here.
- **R#0** := RG0SAV AND $F1 OR the mode's bits; **R#1** := RG1SAV AND $E7 OR the mode's M1 / M2: the screen-on,
  interrupt and size bits come from the copy -- RG1SAV $00 leaves the screen **off**, $FF on (bit 7 stays in the
  copy, the VDP keeps $7F) [M xmode2 27, 28]. The copies RG0SAV / RG1SAV := the same.
- **R#7 := RG7SAV** (the probe's $FF / $00 / $A5 came back, with FORCLR / BAKCLR / BDRCLR other values and the VDP's
  R#7 another): not rebuilt from the colours [M xmode2 27, 28; xmode 18].
- **R#2 $02, R#3 := RG3SAV** ($FF / $00 / $A5 came back), **R#4 $00, R#5 $36, R#6 $07** -- as INIMLT [M xmode2 27, 28;
  xmode 18]. Examples: copies $8F / $FF → `00 6F 02 FF 00 36 07 FF`; copies $00 → `00 08 02 00 00 36 07 00` (screen
  off); copies $A5 → R#1 **$2D** (RG1SAV $AD) [M xmode2 27, 28; xmode 18].
- R#9 $02 and R#11 $00 as on entry (from SCREEN 0: not separated).

**Round 3** [M xsubsm]: all the copies go to the VDP, R#0-R#14 and R#18-R#23 (on the FS-A1WSX R#25-R#27 too), after
the ones of this mode are set; R#9 bit 7 := 0, in the copy too. SCRMOD does not matter. Nothing else in the work area
changes. The main ROM's entry does the same.
- R#2, R#4, R#5, R#6 from MLTNAM, MLTCGP, MLTATR, MLTPAT; R#11 := the high bits of MLTATR. R#3 and R#10 := their copies:
  MLTCOL is not used.

**The display page**: $4000 * DPPAGE is added to every table address; ACPAGE is not used, and neither cell changes. The same
from the main ROM's entry. [M] on the NMS 8250, FS-A1WX and FS-A1GT ([setpage_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/setpage_probe.py)).

### Open (not measured)

Recorded per case: as [CHGMOD](CHGMOD.md#open-not-measured); the -ONLY cases add a whole work-area diff
$F380-$FFFF (only the register copies may differ).

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| IE | — | entered with DI and with EI | interrupt state on return: on after DI: "kept" and "forced off" are excluded; the EI half cannot add a rule | on [M xmode2 27, 28] | on | on |
| SM-R89 | — | R#8 bits 1, 3, 5, 6, 7 and R#9 bits 1, 2, 3, 4, 5 each walked alone, copies ≠ VDP | which bits kept, from the copy or the VDP | ? | ? | ? |
| SM-MAIN | main-ROM $0081 | same | the *3 claim by a breakpoint on the sub-ROM entry and on EXTROM ($015F) as a call trace | ? | ? | ? |

The test is `make msx2stage-acceptance`.
