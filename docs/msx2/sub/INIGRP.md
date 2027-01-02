<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `INIGRP` (sub-ROM $00DD) — set up the high-resolution graphics screen (SCREEN 2)

`INIGRP` switches to SCREEN 2, graphics of 256 by 192 dots, and clears it.

| | |
|---|---|
| **In** | nothing |
| **Out** | nothing. Interrupts are as they were |
| **Changed** | AF, BC, DE, HL |
| **Kept** | IY and the other register set |
| **Uses** | `GRPNAM` to `GRPPAT` (`$F3C7`-`$F3CF`): where the tables are in video memory; `FORCLR`, `BAKCLR` and `BDRCLR`: the colours |

The palette stays as it is. Page 0 becomes the active and the displayed page. [CHGMOD](CHGMOD.md) with A = 2 does the same, and is the usual way.

Before the call, switch the line interrupt (bit 4 of `RG0SAV`) off, or have a routine on `H.KEYI` that reads VDP status register 1. Otherwise the call never comes back, also with interrupts off.

This is a call in the sub-ROM: put its address, `$00DD`, in IX and call [EXTROM](../main/EXTROM.md).

The call waits until the VDP has just finished a picture, and comes back at that moment ([measured](../../../evidence/modeframe_probe.out)). That takes up to one picture, 1/50 or 1/60 second.

## Differences from the reference

None that a program can see. As on the original machines, the call lets interrupts in while it works, also when it was entered with them off.

## On the turbo R

On the FS-A1GT and FS-A1ST: every register, VRAM sum and work-area byte is the FS-A1WSX's, on both models. What differs is the machine and the timing, not the call: $FFF8 = $FF as the boot leaves it (the A1WSX $00; no screen-mode call touches it), VDP S#2 read at a random moment, R#36 = $80 before case 0 (the boot's last VDP command), power-on cells, and one JIFFY count in xmode2 case 27 ([AE_trall/xmode.out](../../../evidence/AE_trall/xmode.out), [AE_trall/xmode2.out](../../../evidence/AE_trall/xmode2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The screen-modes page](../concepts/screen-modes.md); [SETGRP](SETGRP.md); [CHGMOD](CHGMOD.md);
MSX1 [INIGRP](../../bios/INIGRP.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xmode.asm](../../../probes/bios/spec/xmode.asm), [evidence/AE_xmode_msx2.out](../../../evidence/AE_xmode_msx2.out), decoded by [evidence/xmode_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xmode_decode.py) into [evidence/AE_xmode_msx2_decoded.out](../../../evidence/AE_xmode_msx2_decoded.out); round 2 [xmode2.asm](../../../probes/bios/spec/xmode2.asm), [evidence/AE_xmode2_msx2.out](../../../evidence/AE_xmode2_msx2.out), decoded by [evidence/xmode2_decode.py@3934b4f4d](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/xmode2_decode.py) into [evidence/AE_xmode2_msx2_decoded.out](../../../evidence/AE_xmode2_msx2_decoded.out)).

Round 3 (2026-12-22): 64 cases over the sub-ROM's and the main ROM's entries, [xsubini.asm](../../../probes/bios/spec/xsubini.asm), [evidence/AE_xsubini_msx2_decoded.out](../../../evidence/AE_xsubini_msx2_decoded.out).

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
- In: GRPNAM, GRPCOL, GRPCGP, GRPATR, GRPPAT ($F3C7-$F3D0) [P App. 1, SUB-ROM INIGRP]; FORCLR, BAKCLR, BDRCLR and
  the copies RG0SAV, RG1SAV (below). Not inputs: A, F, LINLEN, SCRMOD, OLDSCR [M xmode2 21].
- Out: A $00, F $40 (A / F $FF on entry); BC, DE, HL changed; IX the entry ($00DD); IY and the alternates kept
  [M xmode2 21; xmode 13].
- The palette is not initialised [P App. 1, main-ROM INIGRP]: left as found [M xmode2 21].
- Interrupts on return: as entered (off after DI) [M xmode2 21; xmode 13]; an EI entry was not measured (IE).

**Behaviour** (from SCREEN 5 with SCRMOD 7, OLDSCR 6, copies $8F / $FF, colours $0E / $0C / $09 [M xmode2 21]; from
SCREEN 0 with copies $A5 [M xmode 13]):
- **VDP**: R#0 := RG0SAV AND $F1 OR $02 (RG0SAV $83, VDP $02); R#1 := RG1SAV AND $07 OR $60 ($67 / $65); R#2 $06, R#3
  $FF, R#4 $03, R#5 $36, R#6 $07; **R#7 := BDRCLR** ($09; $04 / $07 by default); R#9 bit 7 := 0; R#11 $00 [M xmode2 21;
  xmode 13]. Copies := the same.
- **Cells**: SCRMOD := 2; **OLDSCR and LINLEN are left as found** (6 and 29 stay) [M xmode2 21]; NAMBAS..ATRBAS :=
  $1800 $0000 $3800 $1B00 [M xmode2 21; xmode 13]. Moved cells: round 3.
- **VRAM** (13149 bytes rewritten, all below $4000): the name table 0..255 three times (768, of which 3 bytes are
  $5A anyway), the pattern table (6144), the colour table (6144, its last byte := **BAKCLR**, $0C), and the 32
  sprite attribute entries: Y := **209**, pattern := 4n (16 × 16: RG1SAV bit 1 set), 4th byte := FORCLR ($0E), X
  untouched; no sprite colour table [M xmode2 21].

**Round 3** [M xsubini] (every copy of R#0-R#23 given a value; from SCREEN 0, 5 and 8):
- R#0-R#13 and R#18-R#22 := the copies after the ones of this mode are set. R#13 is not reset. R#23 and its copy := 0.
  R#14 keeps what the last VRAM access of the call left; its copy is not written.
- A $00, F $40; the interrupt state as entered. Inside the call the references let interrupts in, also when it was
  entered with them disabled: JIFFY goes on counting. With the line interrupt enabled in RG0SAV (bit 4) all three hang.
- The main ROM's entry gives the same.
- R#2-R#6 from the GRP cells, with R#3 OR $7F and R#4 OR 3; NAMBAS-ATRBAS := the cells. CNSDFG does not matter.

### Open (not measured)

Recorded per case: as [CHGMOD](CHGMOD.md#open-not-measured).

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| IG-BYTE | — | VRAM $5A, read byte for byte | the pattern-table fill and every colour-table byte (only the count and the last byte measured) | ? | ? | ? |
| IG-R89 | — | R#8 bits 1, 3, 5, 6, 7 and R#9 bits 1, 2, 3, 4, 5 each walked alone, copies ≠ VDP | which bits kept, from the copy or the VDP | ? | ? | ? |
| IG-PREV | — | from SCREEN 0, 4, 7 with OLDSCR ≠ SCRMOD | OLDSCR untouched (measured from SCREEN 5 with OLDSCR 6); R#0 M4 cleared | OLDSCR untouched [M xmode2 21] | same | same |
| IG-COL | BDRCLR $F9, BAKCLR $C5 | — | R#7 and the colour-table byte in 8 bits | ? | ? | ? |
| IG-PAL | — | palette non-default | untouched | untouched [M xmode2 21] | untouched | untouched |
| IG-MAIN | main-ROM $0072 | same set-ups | the *3 claim by a breakpoint on the sub-ROM entry and on EXTROM ($015F) as a call trace | ? | ? | ? |

The test is `make msx2stage-acceptance`.
