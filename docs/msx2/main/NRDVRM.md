<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `NRDVRM` ($0174) — read a VRAM byte (128 KB)

`NRDVRM` reads one byte of video memory. It is [RDVRM](../../bios/RDVRM.md) for all 128 KB.

| | |
|---|---|
| **In** | HL: the address |
| **Out** | A: the byte. Interrupts are on |
| **Changed** | F |
| **Kept** | all other registers |

In SCREEN 5 and up HL counts from the start of the active page (`ACPAGE`, set by `SET PAGE`). In SCREEN 0 to 4 it is the whole address, as long as
`ACPAGE` is 0; with another `ACPAGE` HL is not used at all. [The exact rule](README.md#the-shared-vram-address-matrix) is the same for the five calls that
take a long address. A VDP interrupt can't come between the writes that set the address, but it can come between the address and the byte. So a timer routine that uses video memory has to put the VDP's address back.

For many bytes in a row [NSETRD](NSETRD.md) once and then the data port is faster.

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: xva14 gives the same bytes as on the FS-A1WSX, on both models, and xva3 differs only in case 0's port-log slots that the call does not use (power-on RAM). xva16 is timing: the FS-A1GT's calibration counts one more loop per frame than the A1ST and the A1WSX ($2A, not $29), so each step's interrupt lands one NOP elsewhere and the marks, logged writes and SP depths move -- the same SP depths ($1C-$26) as on the MSX2s, no new outcome ([AE_trall/xva14.out](../../../evidence/AE_trall/xva14.out), [AE_trall/xva3.out](../../../evidence/AE_trall/xva3.out), [AE_trall/xva16.out](../../../evidence/AE_trall/xva16.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[region page](README.md), [NSETRD](NSETRD.md), [NWRVRM](NWRVRM.md); MSX1 [RDVRM](../../bios/RDVRM.md).

## How it was measured

> **Spec:** DRAFT 1

The shared VRAM address matrix: measured on the HB-F900, NMS 8250 and FS-A1WSX
(identical on all three) -- the address rule, the R#14 / $FFED writes and the SCREEN 0-4 ACPAGE quirk are in
[README.md](README.md#the-shared-vram-address-matrix) "Measured" (all sixteen VA cases, an interrupt during the call
included); measured this page's AF, registers, interrupt state, port and save-cell rows
([xva3.asm](../../../probes/bios/spec/xva3.asm), [evidence/AE_xva3_msx2.out](../../../evidence/AE_xva3_msx2.out), decoded by [xva3_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xva3_decode.py));
stack depth and time are open.

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- In: HL = the VRAM address [P A1]. Out: A = the byte read [P A1]. Changes: F [P A1] (A is the
  output).
- A16, R#14 and its save cell, and SCREEN 0-4: one of the rival rules of the
  [shared VRAM address matrix](README.md#the-shared-vram-address-matrix) [A].
- **Measured** [M] ([xva3.asm](../../../probes/bios/spec/xva3.asm), [evidence/AE_xva3_msx2.out](../../../evidence/AE_xva3_msx2.out); the same on all three references, entered with interrupts off
  and S-REGS): A = the byte read; **F = the flags of an AND giving the high address byte written to port $99** (H 1,
  N 0, C 0, P/V parity, S / Z, bits 5 and 3) -- not the flags of H AND $3F: in SCREEN 1 with ACPAGE 3 and HL $C123
  the high byte written is $03 and F = $14 (parity even), where H AND $3F = $01 would give $10 (xva case 19, xva3
  case 16 with entry F $FF); $14 for HL $1234, $3C for $FFFF, $54 for SCREEN 1 ACPAGE $40. BC, DE, HL, IX, IY, BC',
  DE', HL', AF' kept; **interrupts ON on return, entered off**; no port $98 / $9A / $9B write, no save cell changed,
  **VRAM unchanged** (128 KB sums). The pointer is left at the address + 2 (the pre-fetch, then the read).
- **Measured** [M] (VA-16, the same on all three references; [xva16.asm](../../../probes/bios/spec/xva16.asm), [evidence/AE_xva16_msx2.out](../../../evidence/AE_xva16_msx2.out)): entered with interrupts on, it
  returns with them on, and a VDP interrupt is never taken between its first and fourth port $99 write -- one
  arriving there waits until after the fourth, so the address is right however the interrupt falls. The call
  re-enables interrupts itself after the fourth write, inside the call (the rerun's stack depth), not by an EI just
  before its RET; whether its port $98 read comes before or after that is not measured (the port log sees OUTs only).

### Open (not measured)

The [shared VA cases](README.md#the-shared-vram-address-matrix) VA-1 to VA-16 and VC-1 / VC-2: A
names the rule through S-MARK; then one read of port $98 (where the counter was left) and the shared
read-back, whose sixteen 8 KB-block sums and markers show VRAM unchanged. VC-1 / VC-2 and the 128 KB VRAM read-back have run (xva3; [README](README.md#the-shared-vram-address-matrix)
"Measured"); S-MARK's markers have not -- the address is read from the VDP instead. Plus:

| case | inputs | state | separates | F900 | 8250 | WSX |
|---|---|---|---|---|---|---|
| RV-5 | HL $1234, interrupts on, an H.TIMI handler that reads VRAM | VA-16's sweep | whether the port $98 read lies inside the window with interrupts off (VA-16's port log sees OUTs only) | ? | ? | ? |
| RV-4 | HL $1234 | S-BASE | stack depth and time (README methods) | ? | ? | ? |

Also open: the display off.

### Cases that were answered

| case | inputs | state | separates | F900 | 8250 | WSX |
|---|---|---|---|---|---|---|
| RV-1 | HL $1234 / $FFFF; SCREEN 1 ACPAGE 3 (HL $C123, high byte written $03, H AND $3F $01); F $00 / $FF; A $C7 / $00 / $FF | S-BASE, S-REGS | F's source: the flags of H AND $3F (RDVRM's MSX1 rule), of H, of the byte read, or of the high byte written | flags of the high byte written: $14 / $3C; ACPAGE 3 $14 [M] | the same [M] | the same [M] |
| RV-2 | HL $1234 | S-BASE, interrupts on, then off | the interrupt state: kept / always on / off | on, entered on or off [M] | on, either way [M] | on, either way [M] |
| RV-3 | HL $1234 | as NSETRD's SR-3 | no other VDP register or save cell written | four port $99 writes only; no save cell changed [M] | the same [M] | the same [M] |

None measured: C-BIOS's MSX2 / MSX2+ builds (the subject, cbios/src/video_shared.asm) address every case of the
[shared matrix](README.md#the-shared-vram-address-matrix) as the references do, ACPAGE above 3, SCREEN 0-4 with ACPAGE not 0
and SCRMOD 10 included, with the same registers and port writes. What still differs in the probes is the content of VRAM: each
machine has its own font. Gated by `make msx2stage-acceptance`.

The test is `make msx2stage-acceptance`.
