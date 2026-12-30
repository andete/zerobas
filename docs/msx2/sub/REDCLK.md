<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `REDCLK` (sub-ROM $01F5) — read a clock-IC register

`REDCLK` reads one register of the clock chip: the time, the alarm, or a setting that BASIC keeps there.

| | |
|---|---|
| **In** | C: the block (0-3) times 16, plus the register (0-15) |
| **Out** | A: the value, 0 to 15 |
| **Changed** | F |
| **Kept** | BC, DE, HL |

For the seconds, `C` is 0 (units) and 1 (tens). What the blocks hold is on [the clock page](../concepts/clock-and-misc.md). The chip's mode register is left on the block that
was read; the timer and the alarm go on as they were. Through `EXTROM` the call returns with interrupts on.

This is a call in the sub-ROM: put its address, `$01F5`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: the MODE register, every block 1-3 register and WRTCLK's results are the FS-A1WSX's, on both models; REDCLK's block-0 time registers (seconds, minutes, hours), with the A and F that carry them, read the time of day of the run (the clock chip follows the host clock; the A1GT and A1ST ran seconds apart) ([AE_trall/xclk.out](../../../evidence/AE_trall/xclk.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[WRTCLK](WRTCLK.md); [the clock concept page](../concepts/clock-and-misc.md);
[EXTROM](../main/EXTROM.md), [SUBROM](../main/SUBROM.md); [the inventory](../index.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xclk.asm](../../../probes/bios/spec/xclk.asm), [evidence/AE_xclk_msx2.out](../../../evidence/AE_xclk_msx2.out), decoded by [xclk_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xclk_decode.py)). `[R1]` = that run's first sweep (64 reads, MODE's bank set to the block after the case's, TE = 1, AE = 0, blocks as found); `[R2]` = its second (52 reads, blocks 2 / 3 preset so every address's named register differs from the preselected block's, MODE's bank = the case's block XOR 2, TE / AE = each of the four pairs, A $5C on entry). Every reading below is the same on all three references.

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Tags as on the [concept page](../concepts/clock-and-misc.md#references-subject-citation-tags).

**Interface.**
- Called through EXTROM / SUBROM with IX = $01F5 [P A1]: through EXTROM, $01F5 returned the named register on every
  read [M R1, R2]. Chapter 5 heads the call with $015F, EXTROM's own address [P 5§6.8].
- In: C = `00MMAAAA` — MM the block (0-3), AAAA the register (0-15) [P A1, 5§6.8].
- Out: A = the register's value, bits 7-4 = 0 (entry A $5C: the 5 is not kept) [M R1, R2].
- F = the flags of `AND $0F` on the value: S 0, Z set for 0, H 1, P/V set for even parity, N 0, C 0, bit 3 a copy
  of the value's bit 3 — $54 for 0, $10 / $14 / $18 / $1C otherwise [M R1, R2: 116/116 reads].
- Registers changed: F [P A1]. B, C, DE and HL are kept [M X 0-71]; IX, IY and the alternate set were not recorded [A].

**Behaviour.**
- The call selects the block itself; the caller need not write MODE first [P 5§6.8] [M R2: 52/52 reads return the
  named block's register with MODE on another block, every named register preset to differ from the preselected
  one; R1 agrees on 64/64 but some of its blocks hold equal values, so it does not separate on its own].
- **MODE afterwards = (MODE before AND $0C) OR MM:** the bank is left at the block read, TE (bit 3) and AE (bit 2)
  are kept [M R2: all four TE / AE pairs on every block, 52/52; R1 with TE = 1, AE = 0, 64/64].
- Register 13 reads back as MODE after that selection: $08 OR MM in R1 (entry TE = 1, AE = 0) [M R1].
- Registers 14 and 15 (write-only [P 5§6.2]) read $F [M R1] — openMSX's model of a write-only register, recorded
  as such.
- C's bits 7-6 are ignored [M X 64-71: $40, $80, $C0, $C5, $6A, $9B, $FF, $D5].
- Called through EXTROM with interrupts off, it returns with them on [M X 0-71].

`X n` = [xclk2.asm](../../../probes/bios/spec/xclk2.asm) case n, the same on all three references ([evidence/AE_xclk2_msx2_decoded.out](../../../evidence/AE_xclk2_msx2_decoded.out)): all 64 values of `00MMAAAA`,
each entered with MODE on another block, A compared with the register read through the ports.

### Open (not measured)

The measurement matrix. Fixtures — apparatus, the per-address RTC preset, the register frame, both
call paths, all three references — as on the
[concept page](../concepts/clock-and-misc.md#shared-measurement-fixtures-for-the-call-pages-matrices).
Every case records A (all 8 bits), F, B, **C**, DE, HL, IX, IY, the alternates, SP, the interrupt
state, MODE and all four blocks (debugger and ports), and the emulated cycles the call took.
RC-0 (the entry), RC-1 / RC-2 (the named block vs the selected one; A's bits 7-4) and RC-6 (TE / AE) are measured
above (R1, R2); RC-1's remaining part, a block-0 read with the clock stopped, is RC-9's question.

| case | inputs | desynced state | what it separates |
|---|---|---|---|
| RC-3 | C = $0D, $1D, $2D, $3D | MODE = each of the 16 values | reading MODE: its value as set, or with the bank bits rewritten to MM |
| RC-4 | C = $0E, $0F (and $1E-$3F) | TEST / RESET last written with distinct values | what a write-only register reads as (openMSX's model; noted) |
| RC-7 | C = each block × registers 0-12 | register frame | the registers actually kept, C included (only F is listed as changed) and F's value |
| RC-8 | C = each block × registers 0-12 | entered with DI, then with EI | the interrupt state on return |
| RC-9 | block 0, registers 0-12, clock running (TE = 1), the call placed so a seconds carry falls inside it | — | whether a read during a carry returns the old or the new digit (no rule is published; recorded only) |
| RC-10 | C = each block × registers 0-12, through SUBROM ($015C) | — | equal to EXTROM's results |
| RC-11 | C = each block × registers 0-12 | — | the time it takes, in emulated cycles, per block |

The runs of C-BIOS: [AE_xclk2_msx2.out](../../../evidence/AE_xclk2_msx2.out).

The test is `make msx2stage-acceptance`.
