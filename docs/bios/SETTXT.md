<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `SETTXT` ($0078) — set the VDP up for 40-column text

`SETTXT` puts the video chip in SCREEN 0, text of 40 columns, and leaves video memory alone. A program that has filled the tables itself can show them with this call;
[INITXT](INITXT.md) also clears the screen.

| | |
|---|---|
| **In** | nothing |
| **Out** | nothing. Interrupts are on |
| **Kept** | IX, IY |
| **Uses** | `TXTNAM` to `TXTPAT` (`$F3B3`-`$F3BB`): where the tables are in VRAM; `RG0SAV` and `RG1SAV`: the bits that have nothing to do with the mode stay |

It sets registers 0 to 6 and their copies in the work area. The colours, register 7, don't change, and neither does `SCRMOD`, so the BIOS and BASIC still think that the
old mode is on.

## Differences from the reference

DE, HL and F return other values (rule R-TX-REGS, D-SETREGSCBIOS). They are not documented, and no program is known to read them.

## On later generations (MSX2, MSX2+)

From the MSX2 on, the call waits until the VDP has just finished a picture, and comes back at that moment ([measured](../../evidence/modeframe_probe.out)). That takes up to one picture, 1/50 or 1/60 second. On an MSX1 it does not wait.

The same cases on the Sony HB-F900 and Philips NMS 8250 (MSX2) and the Panasonic FS-A1WSX (MSX2+): [evidence/AE_m1on2/xset.out](../../evidence/AE_m1on2/xset.out); triage: [evidence/m1on2-triage-slots.md](../../evidence/m1on2-triage-slots.md).

| rule | MSX2 (HB-F900, NMS 8250) | MSX2+ (FS-A1WSX) |
|---|---|---|
| R-TX-SHADOW | only RG2SAV and RG4SAV are computed from the cells; RG3SAV, RG5SAV and RG6SAV keep what they held ($A5, or $5A) | the same |
| R-TX-R01 | RG0SAV := RG0SAV AND $F1: only M3-M5 (bits 3-1) cleared ($FF gives $F1, $5A $50, $FE $F0); RG1SAV as stated | the same |
| R-TX-VDP | R#7 is written: R#7 := RG7SAV ($A5, $00, $FF, $5A); R#0-R#6 := the new RG0SAV-RG6SAV, in the VDP's own widths (below) | the same |
| R-TX-REGS | A $00 (not the new RG6SAV), F a logical result's flags on the new RG2SAV ($44, $0C, $2C, $00, $20), BC $0010, DE as entered, HL the new RG2SAV in its high byte ($0000, $0F00, $3F00, $1000, $2000); IX and IY kept | the same |
| every other rule | holds | holds |

Machine differences, not the call's: the V9938 / V9958 holds more bits of R#2-R#6 than the MSX1's VDP (read back: R#2 $3F, R#4 $1F, R#5 $A5 / $FF whole, R#6 $25 from $A5), and drops R#0's bits 7 and 0 and R#1's bit 7.

**On the turbo R** (FS-A1GT, FS-A1ST): every case gives the same bytes as on the FS-A1WSX, on both models: the FS-A1WSX column above holds ([AE_trall/xset.out](../../evidence/AE_trall/xset.out); overview: [turbor/remeasured.md](../turbor/remeasured.md)).

## Not measured

- Cells and RG0SAV / RG1SAV values other than the measured sets: cell bits that always move
  together in them (walking-one values would pin each bit), RG1SAV only $00 / $FF / $A5 (its bits
  move in two groups), and the PAT (SETTXT / SETGRP) or ATR (SETT32 / SETMLT) cell with bits 14 and
  15 apart; RG2SAV-RG6SAV preset to $5A only with cell set 1, so a merge of the old shadow into the
  bits that set computes as 0 is not ruled out; VDP register presets other than the probe's one; entry F other than $00 and $FF, and entry A
  other than $A7.
- VRAM writes that keep every 1 KB block's sum (the read-back compares sums, not bytes).
- Whether the register writes are protected from an interrupt arriving during the call.
- Entry with a VDP interrupt pending (the probe reads the status just before the call), and an
  interrupt arriving during it once the call has set R#1's interrupt bit (RG1SAV $FF, $A5).
- Transient, repeated or reordered register writes (the snapshot shows the state after the
  call; a port trace would show each write).
- Entry SCRMOD other than $77 and 0-3, RG7SAV other than $A5 / $00 / $FF / $5A, and BC, DE, HL,
  IX, IY other than their two marker sets; I/O state other than the VDP after the call.
- The VDP's address latch and status register after the call; RAM other than RG0SAV-RG7SAV,
  SCRMOD and the 20 cells.
- What is written into the register bits the TMS9918 drops (the snapshot shows the registers
  as the VDP holds them; a port trace would show the bytes sent).
- A write that leaves VRAM block 1 ($0400-$07FF) all zero: the probe's fill sums to $0000
  there, as a cleared block would, so the block sums cannot show it.
- The alternate registers and SP; the time it takes.
- The CF-3300 (the second reference).

## Related pages

the other SETxxx calls ([SETTXT](SETTXT.md), [SETT32](SETT32.md), [SETGRP](SETGRP.md), [SETMLT](SETMLT.md)),
measured by the same probe; [INITXT](INITXT.md), which also sets up the VDP and clears the screen;
[WRTVDP](WRTVDP.md); [screen modes](../concepts/screen-modes.md).

## How it was measured

> **Spec:** FINAL (2026-11-18)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in
all of them. The results are the reference's first, then zerobas's.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/bios/spec/xsettxt_rules.py -- do not edit; `python3 tools/spec_rules.py probes/bios/spec/xsettxt_rules.py --write` -->

**6 rules; 6 hold on the reference. Of the 494 recorded outputs (each case's cursor, cells, A, table entries ...): 494 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. SETTXT ($0078): set the VDP up for 40-column text

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-TX-SHADOW** RG2SAV-RG6SAV := TXTNAM / $400, TXTCOL / $40, TXTCGP / $800, TXTATR / $80, TXTPAT / $800 -- each cell shifted right, its low byte (so a cell's low bits are dropped and $FFFF gives $3F, $FF, $1F, $FF, $1F). Whatever they held ($A5, or $5A), RG2SAV-RG6SAV are wholly replaced; RG7SAV is kept ($A5, $00, $FF, $5A). Six sets of cells: the published defaults, moved, others with low bits set, every cell $FFFF, and two with $4000 / $8000 / $C000 -- bits 14 and 15 apart (a plain shift: NAM $4000 gives $10, $8000 $20). | 38 | ✓ | ✓ |
| **R-TX-R01** RG0SAV := RG0SAV AND $01 (only bit 0 kept); RG1SAV := (RG1SAV AND $E7) OR $10 (bits 4 and 3 the mode: M1 set) (RG0SAV / RG1SAV $00 / $00, $FF / $FF, $5A / $A5, and apart: $01 / $00, $FE / $FF). | 38 | ✓ | ✓ |
| **R-TX-VDP** The VDP registers R#0-R#6 := those values, as the VDP holds them (R#0 bits 1-0, R#1 all but bit 2, R#2 bits 3-0, R#4 / R#6 bits 2-0, R#5 bits 6-0); R#7 is not written. | 38 | ✓ | ✓ |
| **R-TX-REGS** On return A = the new RG6SAV, F = $00, BC = $0007, DE = $0000 and HL = $F3BD (just past TXTPAT); IX and IY are kept -- whatever F was on entry ($00, $FF). | 38 | ✓ | ✗ 38: XS N00, XS N01, XS N02, XS N03, XS N04, XS N05 … (+32) |
| **R-TX-EI** Interrupts are on after the call, whether they were on or off before it. | 38 | ✓ | ✓ |
| **R-TX-KEEP** VRAM is not written (each 1 KB block still has its own sum from the probe's fill, sixteen different sums), and SCRMOD (entry $77, 0, 1, 2, 3) and the 20 screen-table cells are not changed. | 38 | ✓ | ✓ |

<!-- RULES END -->

### The runs

References: the Philips VG-8020's main BIOS, alone (row `N`) and with an NMS 1200 disk interface
(row `D`). Ours: zerobas, diskless on row `N`, the disk build on `D`.

**[XS rNN]**: case `NN` of the XSET probe, run 4, on row `r`, both rows in
[`evidence/XSET_run4.out`](../../evidence/XSET_run4.out) (the two rows recorded the same bytes).
`probes/bios/spec/xset.asm` documents the presets, the table sets, the case table and the 112-byte
record:
- Before each case the probe sets, by hand: the 20 screen-table cells TXTNAM ($F3B3) .. MLTPAT
  ($F3D9) to one of six sets (0 the published defaults; 1 other aligned values; 2 other values,
  most with low bits set -- SETGRP's are all $3FFF; 3 every cell $FFFF; 4 and 5 cells of $4000,
  $8000 and $C000, bits 14 and 15 apart, each way round in most cells -- PAT for SETTXT /
  SETGRP and ATR for SETT32 / SETMLT are $C000 in both); RG0SAV / RG1SAV to $00 /
  $00, $FF / $FF, $5A / $A5, or (cases 48-63) apart: $01 / $00, $FE / $FF; RG2SAV-RG6SAV to $A5
  ($5A in cases 72-75); RG7SAV and SCRMOD to the case's ($00, $FF, $5A and 0-3 in cases 48-63, $A5 and
  $77 in the others);
  the VDP registers to $00 $80 $06 $80 $00 $36 $07 $F4; every VRAM byte to ((address low) XOR
  (address high) XOR $5A) OR the block number (address / $400), so the sixteen 1 KB blocks sum to
  sixteen different values. It reads the VDP status last, so no VDP interrupt is pending at the
  call.
- BC $1357, DE $9BDF, HL $2468, IX $4321, IY $8765 (complemented in odd cases), A $A7, entry F and
  interrupts as the case lists them.
- After the call it records every register, the interrupt state (read twice: an interrupt accepted
  during the first read would show "off"), RG0SAV-RG7SAV, SCRMOD, the VDP
  registers R#0-R#7 as the VDP holds them (written into the record by the emulator's debugger,
  `@vdpsnap` in [probes/bios/biosl_run.py](../../probes/bios/biosl_run.py)), the 16-bit sums of
  VRAM's sixteen 1 KB blocks (read with R#1 := $80 first, so all 16 KB are addressed), and the 20
  screen-table cells.
- SETTXT: cases 00-11 and 48-51; SETT32: 12-23 and 52-55; SETGRP: 24-35 and 56-59; SETMLT: 36-47 and
  60-63; cell sets 4 and 5: 64 and 68 (SETTXT), 65 and 69 (SETT32), 66 and 70 (SETGRP), 67 and 71
  (SETMLT); the $5A preset: 72-75, one per call in that order.
