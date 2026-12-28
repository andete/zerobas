<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `NSETWR` ($0171) — set the VDP to write VRAM at an address (128 KB)

`NSETWR` sets the VDP up to write video memory from a given address. After it, each write to the VDP's data port fills the next byte. It is
[SETWRT](../../bios/SETWRT.md) for all 128 KB. The handbook calls it NSTWRT.

| | |
|---|---|
| **In** | HL: the address |
| **Out** | nothing. Interrupts are on |
| **Changed** | AF |
| **Kept** | all other registers |

In SCREEN 5 and up HL counts from the start of the active page (`ACPAGE`, set by `SET PAGE`). In SCREEN 0 to 4 it is the whole address, as long as
`ACPAGE` is 0; with another `ACPAGE` HL is not used at all. [The exact rule](README.md#the-shared-vram-address-matrix) is the same for the five calls that
take a long address. A VDP interrupt can't come between the writes that set the address.

The port number is in ROM at `$0007` (always `$98` in practice).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: xva14 gives the same bytes as on the FS-A1WSX, on both models, and xva3 differs only in case 0's port-log slots that the call does not use (power-on RAM). xva16 is timing: the FS-A1GT's calibration counts one more loop per frame than the A1ST and the A1WSX ($2A, not $29), so each step's interrupt lands one NOP elsewhere and the marks, logged writes and SP depths move -- the same SP depths ($1C-$26) as on the MSX2s, no new outcome ([AE_trall/xva14.out](../../../evidence/AE_trall/xva14.out), [AE_trall/xva3.out](../../../evidence/AE_trall/xva3.out), [AE_trall/xva16.out](../../../evidence/AE_trall/xva16.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[region page](README.md), [NSETRD](NSETRD.md), [NWRVRM](NWRVRM.md), [BIGFIL](BIGFIL.md); MSX1
[SETWRT](../../bios/SETWRT.md).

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
- In: HL = the VRAM address [P A1]. Out: none [P A1]. Changes: AF [P A1].
- After it, a write to port $98 stores at the address, the address counting up after each write
  [P 4§2.2] [A].
- A16, R#14 and its save cell, and SCREEN 0-4: one of the rival rules of the
  [shared VRAM address matrix](README.md#the-shared-vram-address-matrix) [A]; that it follows the
  same rule as [NSETRD](NSETRD.md) [A].
- **Measured** [M] ([xva3.asm](../../../probes/bios/spec/xva3.asm), [evidence/AE_xva3_msx2.out](../../../evidence/AE_xva3_msx2.out); the same on all three references, entered with interrupts off
  and S-REGS): **A = the high address byte written to port $99** (A13-A8 OR $40, the write flag) and **F = the flags
  of an OR giving it** (H 0, N 0, C 0, P/V parity, S / Z, bits 5 and 3 of A) -- A $52 F $00 for HL $1234, $7F / $28
  for $FFFF, $40 / $00 for SCREEN 1 ACPAGE $40, whatever the entry A and F; BC, DE, HL, IX, IY, BC', DE', HL', AF'
  kept; **interrupts ON on return, entered off**; no port $98 / $9A / $9B write, no save cell changed, **VRAM
  unchanged** (128 KB sums, SW-2), no byte left in the port $99 latch. The pointer is left at the address.
- **Measured** [M] (VA-16, the same on all three references; [xva16.asm](../../../probes/bios/spec/xva16.asm), [evidence/AE_xva16_msx2.out](../../../evidence/AE_xva16_msx2.out)): entered with interrupts on, it
  returns with them on, and a VDP interrupt is never taken between its first and fourth port $99 write -- one
  arriving there waits until after the fourth, so the address is right however the interrupt falls. The call
  re-enables interrupts itself after the fourth write, inside the call (the rerun's stack depth), not by an EI just
  before its RET.

### Open (not measured)

The [shared VA cases](README.md#the-shared-vram-address-matrix) VA-1 to VA-16 and VC-1 / VC-2, each
followed by two writes to port $98 ($C7, $C8, which no marker equals) and the shared read-back: the
marked addresses show which rule's byte became $C7 (and that none other did), the block sums that
nothing else changed. VC-1 / VC-2 and the 128 KB VRAM read-back have run (xva3; [README](README.md#the-shared-vram-address-matrix)
"Measured"); S-MARK's markers have not -- the address is read from the VDP instead. Plus:

| case | inputs | state | separates | F900 | 8250 | WSX |
|---|---|---|---|---|---|---|
| SW-1 | HL $C123, NSETRD then NSETWR on the same state | VA-3, then VA-4 | the two calls follow the same bank rule (same HL, both repaired states) | ? | ? | ? |
| SW-5 | HL $1234 | S-BASE | stack depth and time (README methods) | ? | ? | ? |

Also open: the display off (write timing).

### Cases that were answered

| case | inputs | state | separates | F900 | 8250 | WSX |
|---|---|---|---|---|---|---|
| SW-2 | HL $1234 / $C123 / SCREEN 1 ACPAGE 1, no port write after | S-BASE, VA-3, VA-11 | the call itself writes no VRAM byte (128 KB sum and XOR) | unchanged [M] | unchanged [M] | unchanged [M] |
| SW-3 | HL $1234; A $C7 / $00 / $FF, F $00 / $FF | S-BASE, S-REGS, interrupts off, then on | AF on return; other registers kept; the interrupt state | A $52 F $00; the rest kept; on, entered on or off [M] | the same [M] | the same [M] |
| SW-4 | HL $1234 | as NSETRD's SR-3 | no other VDP register or save cell written | four port $99 writes only; no save cell changed [M] | the same [M] | the same [M] |

The test is `make msx2stage-acceptance`.
