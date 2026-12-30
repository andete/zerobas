<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `WRTCLK` (sub-ROM $01F9) — write a clock-IC register

`WRTCLK` writes one register of the clock chip: the time, the alarm, or a setting that BASIC keeps there.

| | |
|---|---|
| **In** | C: the block (0-3) times 16, plus the register (0-15); A: the value, 0 to 15 |
| **Out** | A: the value, without its high four bits. Interrupts are on |
| **Changed** | F |
| **Kept** | BC, DE, HL |

What the blocks hold is on [the clock page](../concepts/clock-and-misc.md). Registers 13 to 15 are the chip's own and the same in each block: 13 is the mode register, so don't write it this way. The chip's mode register is left on the block that was written; the timer and the alarm go on as they
were. A register keeps only the bits it has.

This is a call in the sub-ROM: put its address, `$01F9`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: the MODE register, every block 1-3 register and WRTCLK's results are the FS-A1WSX's, on both models; REDCLK's block-0 time registers (seconds, minutes, hours), with the A and F that carry them, read the time of day of the run (the clock chip follows the host clock; the A1GT and A1ST ran seconds apart) ([AE_trall/xclk.out](../../../evidence/AE_trall/xclk.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[REDCLK](REDCLK.md); [the clock concept page](../concepts/clock-and-misc.md); [BEEP](BEEP.md) (reads
its sound from block 2); [EXTROM](../main/EXTROM.md); [the inventory](../index.md).

## How it was measured

> **Spec:** DRAFT 1

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xclk.asm](../../../probes/bios/spec/xclk.asm), [evidence/AE_xclk_msx2.out](../../../evidence/AE_xclk_msx2.out), decoded by [xclk_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xclk_decode.py)). `[W1]` = that run's first WRTCLK set (block 2 registers 1 / 5, block 3 registers 1 / 12; A = 5, $A, 3, 9; MODE already on the block, TE = 1, AE = 0); `[W2]` = its second (the same registers, MODE on ANOTHER block with each TE / AE pair once -- $03, $04, $09, $0E --, A = $F5, $07, $3E, $C1: bits 7-4 set, odd and even parity). Each case's register and the preselected block's same register are read through the ports before and after; the probe restores them afterwards (the blocks are battery-backed). Every reading below is the same on all three references.

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Tags as on the [concept page](../concepts/clock-and-misc.md#references-subject-citation-tags).

**Interface.**
- Called through EXTROM / SUBROM with IX = $01F9 [P A1, 5§6.8]; measured through EXTROM [M W1, W2].
- In: C = `00MMAAAA` as for REDCLK; A = the value, bits 3-0 [P A1, 5§6.8]. Bits 7-4 of A are ignored: $F5, $3E,
  $C1 stored 5, $E, 1 [M W2] (the chip's registers hold four bits, so whether the call or the chip drops them is
  not visible).
- Out: nothing [P A1, 5§6.8]. **A is returned as the value AND $0F** ($F5 -> $05, $3E -> $0E, $C1 -> $01; values
  $0-$F come back unchanged) [M W1, W2] — A is changed although the handbook lists F only [P A1].
- F = the flags of `AND $0F` on the value, as REDCLK's: H 1, bit 3 a copy of the value's bit 3, P/V set for even
  parity — $14 / $1C for 5, 3 / $A, 9, $10 / $18 for the odd-parity 7, 1 / $E [M W1, W2].
- B, C, DE and HL are kept [M X 72-101]; IX, IY and the alternate set were not recorded [A].

**Behaviour.**
- The call selects the block itself [P 5§6.8] [M W2: with MODE on another block, the named register takes the value
  and the preselected block's same register keeps its own, 4/4].
- **MODE afterwards = (MODE before AND $0C) OR MM:** the bank is left at the block written, TE and AE kept [M W2:
  $3 -> $2, $4 -> $6, $9 -> $B, $E -> $F; W1 $A / $B with MODE already there].
- The handbook's example writes six characters to block 3 by calling it with C counting up from $30,
  one nibble per call [P 5§6.8, List 5.10].
- Bits a register does not have read back as 0 whatever is written [P 5§6.6].
- A write to register 13 is a plain write to MODE after the block selection: MODE ends as the value, bank bits
  included [M X 98: C = $2D with 7 leaves MODE 7, block 3]. Writes to 14 and 15 were not measured [A].
- C's bits 7-6 are ignored [M X 100, 101: $E1, $B2].
- Called through EXTROM with interrupts off, it returns with them on [M X 72-101].

`X n` = [xclk2.asm](../../../probes/bios/spec/xclk2.asm) case n, the same on all three references ([evidence/AE_xclk2_msx2_decoded.out](../../../evidence/AE_xclk2_msx2_decoded.out)): blocks 2 and 3, registers 0-12,
each entered with MODE on another block and read back through the ports.

### Open (not measured)

The measurement matrix. Fixtures as on the
[concept page](../concepts/clock-and-misc.md#shared-measurement-fixtures-for-the-call-pages-matrices). The
result of every case is read back through the debugger and ports $B4 / $B5 (all four blocks and
MODE), never through REDCLK, so a fault both calls share cannot hide. Every case also records A, F, B,
**C**, DE, HL, IX, IY, the alternates, SP, the interrupt state and the emulated cycles.
WC-6 (TE / AE kept) is measured above (W2: each pair once, each on a different bank).

| case | inputs | desynced state | what it separates |
|---|---|---|---|
| WC-1 | C = each block × registers 0-12; A = $A5, $5A, $0F, $F0, A recorded after | MODE selects another block (per-address preset); TE = 0 | writes the named block vs the selected one on blocks 0 / 1 and the other registers (W2 covers four registers of blocks 2 / 3) |
| WC-2 | the WC-1 set | the written register's neighbours and the same address in the other three blocks preset distinct | the write touches one register only |
| WC-3 | C = $0D-$3D, A = each value 0-$F | per row, MODE preset so A's bits 1-0, MM and the preset bank are three different blocks where possible | a MODE write: A's bank, MM, or the call's restore wins — counted only on rows where the three differ |
| WC-4a | C = $0F (RESET), A = each bit alone; TE = 0 | alarm registers and the sub-second stage preset non-zero | RESET bit 0 clears the alarm; bit 1 the sub-second stage |
| WC-4b | C = $0E (TEST), A = each bit alone, then A = 0; TE = 0, then 1 for one second of emulated time | TEST cleared (A = 0) before the next row | TEST reaches the chip. If openMSX does not model TEST, this row pins nothing (noted on the result) |
| WC-7 | the WC-1 set | register frame | the registers actually kept, C included (A is changed, W2; the handbook's example saves BC and HL, so it shows nothing) |
| WC-8 | block 0, TE = 0: seconds / minutes / hours / day / month / year units = $A-$F; month = 00; day = 00; hours tens = 3 (24-hour) | 12- / 24-hour bit both ways | values within the field width but invalid as BCD / as a date: does the call refuse, correct, or store them as written (then what the chip keeps) |
| WC-9 | — | — | moved: what BASIC's SET statements store and what the boot code makes of it are CK-1 / CK-2 on the [concept page](../concepts/clock-and-misc.md#open-not-measured--this-pages-own-as) — they pin the boot code, not WRTCLK |
| WC-10 | the WC-1 set | entered with DI, then with EI | the interrupt state on return |
| WC-11 | the WC-1 set through SUBROM ($015C) | — | equal to EXTROM's results |
| WC-12 | the WC-1 set | — | the time it takes, in emulated cycles |

The runs of C-BIOS: [AE_xclk2_msx2.out](../../../evidence/AE_xclk2_msx2.out).

The test is `make msx2stage-acceptance`.
