<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `CHGCLR` (sub-ROM $0111) — set the screen colours

`CHGCLR` shows the colours that are in `FORCLR`, `BAKCLR` and `BDRCLR`, as `COLOR` in BASIC does.

| | |
|---|---|
| **In** | nothing. The handbook says that A holds the mode, but it isn't read |
| **Out** | nothing. Interrupts are on |
| **Changed** | AF, BC, DE, HL, IX |
| **Uses** | `FORCLR` (`$F3E9`): the text colour, `BAKCLR` (`$F3EA`): the background, `BDRCLR` (`$F3EB`): the border, `SCRMOD` (`$FCAF`) |

In SCREEN 0 the VDP's colour register gets the text and background colour. In the other modes it gets the border colour, and in SCREEN 1 the colour table is filled as well (in the active page). The register's copy, `RG7SAV`, changes along. What is
already on a graphics screen keeps its colours.

Outside SCREEN 8, `FORCLR` and `BAKCLR` are cut to 0-15. The main ROM's [CHGCLR](../../bios/CHGCLR.md) doesn't do that.

This is a call in the sub-ROM: put its address, `$0111`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None in the colours. A and F return other values.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models ([AE_trall/xsubcls.out](../../../evidence/AE_trall/xsubcls.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[The screen-modes page](../concepts/screen-modes.md); [CHGMOD](CHGMOD.md); [CLS](CLS.md); MSX1
[CHGCLR](../../bios/CHGCLR.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xsubcls.asm](../../../probes/bios/spec/xsubcls.asm), [evidence/AE_xsubcls_msx2.out](../../../evidence/AE_xsubcls_msx2.out), decoded by [xsubcls_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xsubcls_decode.py) into [evidence/AE_xsubcls_msx2_decoded.out](../../../evidence/AE_xsubcls_msx2_decoded.out)). `[XC n]` = that run's case n (0-36; 21-36 added 2026-11-23).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- In: A = the mode; FORCLR ($F3E9), BAKCLR ($F3EA), BDRCLR ($F3EB) [P App. 1, SUB-ROM CHGCLR].
- Out: none; all registers may change [P App. 1, SUB-ROM CHGCLR].
- Interrupts on return: on, whatever they were [M C 0-26].

**Behaviour.**
- FORCLR and BAKCLR := their low 4 bits, unless SCRMOD is 8.
- SCRMOD 0 (40 and 80 columns): R#7 := FORCLR x 16 + BAKCLR; any other SCRMOD: R#7 := BDRCLR, all 8 bits, in SCREEN 6
  too [M C 0-9, 16, 17].
- SCREEN 1: also the 32 bytes at T32COL := FORCLR x 16 + BAKCLR; a table at $3FF0 goes on at $0000 [M C 1, 18, 19].
- R#12 (the blink colours), R#13 and R#12's copy are left, in 80 columns too [M C 0-26].
- Which it reads for the mode: the handbook names A [P App. 1]; MEASURED: SCRMOD (below), as the MSX1 main-ROM
  CHGCLR ([CHGCLR](../../bios/CHGCLR.md)).

**Measured** [M] (the same on all three references; FORCLR $3A, BAKCLR $C5, BDRCLR $F9; **A = 0 on entry in every
case** -- the cases are named by the SCREEN CHGMOD set, not by A):
- **The mode comes from SCRMOD, not A and not the register copies:** with A = 0 throughout, R#7 and the masking
  followed the mode [XC 0-4, 27-31]; with the VDP and the copies in SCREEN 5 and SCRMOD 0, R#7 := $A5 (the text
  rule) [XC 34]; with them in SCREEN 0 and SCRMOD 5, R#7 := $F9 (BDRCLR) [XC 35].
- **FORCLR and BAKCLR are masked to 4 bits** in the cells ($0A / $05) in SCREEN 0-7 [XC 0-3, 28-31], not in SCREEN 8,
  where they stay $3A / $C5 [XC 4]. SCRMOD 9, 10, 12, $80, $81 and $FF mask too
  [M C 20-25].
- R#7 := FORCLR x 16 + BAKCLR ($A5) in SCREEN 0, BDRCLR ($F9, as is) in SCREEN 1-8 [XC 0-4, 28-31].
- SCREEN 1: the colour table := FORCLR x 16 + BAKCLR ($A5), exactly 32 bytes: $2000-$201F filled, $2020 left
  [XC 1, 27]. SCREEN 2 / 4's colour table at $2000 left [XC 2, 29].
- Interrupts ON on return, from a DI entry [XC 0-4] and from an EI entry [XC 32].

`C n` = [xsubcc2.asm](../../../probes/bios/spec/xsubcc2.asm) case n, the same on all three references
([evidence/AE_xsubcc2_msx2_decoded.out](../../../evidence/AE_xsubcc2_msx2_decoded.out)):
- **A is not read:** A 5 in SCREEN 0, A 0 and 8 in SCREEN 5 and A 1 in SCREEN 8 change nothing [M C 12-15].
- **SCRMOD out of range** gets BDRCLR in R#7 [M C 20-25].
- **The main ROM's CHGCLR ($0062)** on the same machines does not mask: FORCLR $3A and BAKCLR $C5 stay and make $E5 in
  R#7 and in SCREEN 1's table. SCRMOD $81 and $FF get the text colours there, $80 BDRCLR. The rest is as here [M C 27-53].

### Open (not measured)

Recorded per case: registers (incl. A, F, BC, DE, HL), interrupt state, R#7, R#12, R#13, all copies,
the T32COL colour table byte for byte, the palette, VRAM block sums.

| case | inputs | state | what it separates | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|---|---|---|
| CC-1 | A = 1 | T32COL moved, $3FF0 (wrap); MODE bit 3 set, then clear; R#14 garbage | colour table fill and wrap in 16 KB vs 128 KB | ? | ? | ? |
| CC-4 | A = 4 | GRPCOL table garbage | SCREEN 4 colour table untouched (as SCREEN 2) | ? | ? | ? |
| CC-PAL | each A | palette non-default | palette untouched | ? | ? | ? |
| CC-MAIN | main-ROM $0062, A = 0..8 | same | main-ROM CHGCLR is marked *1, "same as MSX1" [P App. 1]: whether it reaches the sub-ROM in any mode, by a breakpoint on the sub-ROM entry and on EXTROM ($015F) as a call trace; outputs compared in every mode | ? | ? | ? |

The runs of C-BIOS: [AE_xsubcc2_msx2.out](../../../evidence/AE_xsubcc2_msx2.out).

The test is `make msx2stage-acceptance`.
