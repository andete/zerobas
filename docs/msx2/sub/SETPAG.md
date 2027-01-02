<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `SETPAG` (sub-ROM $013D) — show a page

`SETPAG` shows another page of video memory, as the first number of `SET PAGE` in BASIC. Put the page in `DPPAGE` first.

| | |
|---|---|
| **In** | nothing |
| **Out** | A: the mode, from `SCRMOD`. Interrupts are on |
| **Kept** | all other registers |
| **Uses** | `DPPAGE` (`$FAF5`): the page; `SCRMOD`, and in SCREEN 0 `LINLEN`; the cells with the places of the tables |

It works in every mode, not only in SCREEN 5 and up: a page is 4 KB in SCREEN 0, 8 KB with 80 columns, and 16 KB in SCREEN 1 to 4.

The call works out the VDP's table registers and then sends all registers from their copies in the work area. A register that you changed without its copy goes back to the copy.
`ACPAGE`, the page that is drawn on, plays no part.

In SCREEN 5 and up the picture gets 212 lines, also when you had set 192, and the sprites come from the tables of the page that is shown. CHGMOD only fills those of page 0, so set them up in the other page too, or switch sprites off.

This is a call in the sub-ROM: put its address, `$013D`, in IX and call [EXTROM](../main/EXTROM.md).

The call waits until the VDP has just finished a picture, and comes back at that moment ([measured](../../../evidence/modeframe_probe.out)). That takes up to one picture, 1/50 or 1/60 second. So the page changes between two pictures, never halfway down one.

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every register, VRAM sum and work-area byte is the FS-A1WSX's, on both models. What differs is the machine and the timing, not the call: $FFF8 = $FF as the boot leaves it (the A1WSX $00; no screen-mode call touches it), VDP S#2 read at a random moment, R#36 = $80 before case 0 (the boot's last VDP command), power-on cells, and one JIFFY count in xmode2 case 27 ([AE_trall/xmode.out](../../../evidence/AE_trall/xmode.out), [AE_trall/xmode2.out](../../../evidence/AE_trall/xmode2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The screen-modes page](../concepts/screen-modes.md); [CLS](CLS.md); [CHGMOD](CHGMOD.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xmode.asm](../../../probes/bios/spec/xmode.asm), [evidence/AE_xmode_msx2.out](../../../evidence/AE_xmode_msx2.out), decoded by [evidence/xmode_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xmode_decode.py) into [evidence/AE_xmode_msx2_decoded.out](../../../evidence/AE_xmode_msx2_decoded.out); round 2 [xmode2.asm](../../../probes/bios/spec/xmode2.asm), [evidence/AE_xmode2_msx2.out](../../../evidence/AE_xmode2_msx2.out), decoded by [evidence/xmode2_decode.py@3934b4f4d](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/xmode2_decode.py) into [evidence/AE_xmode2_msx2_decoded.out](../../../evidence/AE_xmode2_msx2_decoded.out)).

Round 3 (2026-12-22): every mode, [xsubpag.asm](../../../probes/bios/spec/xsubpag.asm).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

`[M P n]` is [xsubpag.asm](../../../probes/bios/spec/xsubpag.asm) case n
([evidence/AE_xsubpag_msx2_decoded.out](../../../evidence/AE_xsubpag_msx2_decoded.out)); `[M xmode2 n]` as on
[CHGMOD](CHGMOD.md#the-specification). The three references agree on every output.

**Interface.**
- In: DPPAGE ($FAF5) the display page [P App. 1, SUB-ROM SETPAG]; SCRMOD; LINLEN in SCREEN 0; the table cells below; the copies
  of R#0-R#23 (and R#25-R#27). The handbook also lists ACPAGE ($FAF6); it changes nothing [M P 46-48].
- Out: **A = SCRMOD**, F as on entry; BC, DE, HL, IX, IY and the alternates kept [M P 0-161; xmode2 12-17, 31]. Interrupts
  **on**, after a DI and after an EI entry [M P 101, 102].

**What is sent.** Every copy: R#0-R#7 from $F3DF-$F3E6, R#8-R#23 from $FFE7-$FFF6, and on the MSX2+ R#25-R#27 from $FFFA-$FFFC.
So a register whose copy differs from it takes the copy's value [M P 152-156]. R#17 cannot be sent this way; it ends as the
number after the last register, $18 or on the MSX2+ $1C [M P 0-161].

**The copies it changes first.** SCRMOD decides, not the mode the VDP is in [M P 61-67]. A page is:

| SCREEN | 0, 40 columns | 0, 80 columns | 1-4 | 5, 6 | 7, 8 |
|---|---|---|---|---|---|
| bytes per page | $1000 | $2000 | $4000 | $8000 | $10000 |

SCREEN 0 is the 80-column mode when LINLEN is 41 or more; LINL40 is not read [M P 147, 148, 150, 151, 160, 161]. Below, "base"
is the table cell plus DPPAGE pages, and a register takes the low byte of the quotient. DPPAGE is not masked, so copies can
hold more bits than the VDP keeps [M P 40-45, 103-123].

| copies | SCREEN 0, 40 | SCREEN 0, 80 | SCREEN 1 | SCREEN 2 | SCREEN 3 | SCREEN 4 | SCREEN 5-8 |
|---|---|---|---|---|---|---|---|
| R#2 name table | TXTNAM / $400 | TXTNAM / $400 OR 3 | T32NAM / $400 | GRPNAM / $400 | MLTNAM / $400 | GRPNAM / $400 | DPPAGE · $20 OR $1F |
| R#3, R#10 colours, / $40 | kept | TXTCOL OR 7 | T32COL | GRPCOL OR $7F | kept | GRPCOL OR $7F | kept |
| R#4 characters, / $800 | TXTCGP | **CGPBAS** | T32CGP | GRPCGP OR 3 | MLTCGP | GRPCGP OR 3 | kept |
| R#5, R#11 sprite attributes, / $80 | kept | kept | T32ATR | GRPATR | MLTATR | **ATRBAS** OR 3 | ATRBAS OR 3 |
| R#6 sprite patterns, / $800 | kept | kept | T32PAT | GRPPAT | MLTPAT | GRPPAT | PATBAS |

- R#10, R#11: the quotient's bits 8 and up. The base is a sum, not an OR: T32NAM $5400 on page 1 gives R#2 $25
  [M P 68-100, 124-146, 149].
- **R#0** := its copy AND $F1 OR the mode bits (0, or 4 with 80 columns; 0, 2, 0, 4, 6, 8, $0A, $0E for SCREEN 1-8).
  **R#1** := its copy AND $E7 OR the mode bits ($10 in SCREEN 0, 8 in SCREEN 3) [M P 49-60]. With RG1SAV $00 the screen goes off.
- **R#9** bit 7 (212 lines) := set for SCREEN 5-8, clear for 0-4; its other bits kept [M P 20-35, 157-159].
- R#7 and the other copies keep their values. NAMBAS, CGPBAS, PATBAS, ATRBAS, DPPAGE and ACPAGE stay as set
  [M xmode2 12-16, 31]. The palette is left as found [M xmode2 31].

**SCRMOD over 8.** [SCREEN 10-12](../concepts/screen-modes.md#screen-10-12) keep SCRMOD 8, so this is not a value a program meets. With SCRMOD 9, 10 or 12 set by hand the
FS-A1WSX sent nothing; other runs with 9 or 12 did not come back [M]. It is left out of the probe.

### Open (not measured)

Recorded per case: as [CHGMOD](CHGMOD.md#open-not-measured); VRAM was not read in the SETPAG cases.

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| SP-VRAM | DPPAGE 1 | SCREEN 5, VRAM $5A | VRAM untouched | ? | ? | ? |

The runs of C-BIOS: [AE_xsubpag_msx2.out](../../../evidence/AE_xsubpag_msx2.out).

The test is `make msx2stage-acceptance`.
