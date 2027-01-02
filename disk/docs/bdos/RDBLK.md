<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# RDBLK ($27) — read a block of records

Reads HL records, of the FCB's record size, from the random record on, into the DTA.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $27.

## In / Out

| | In | Out |
|---|---|---|
| C | $27 | — |
| DE | an open [FCB](../overview/fcb.md): record size at +14 (a word), first record at +33.. | kept |
| HL | the number of records | the number read |
| A | — | 0 all read · 1 the end came first |
| the [DTA](../overview/fcb.md#the-dta) | — | HL × record size bytes |

## Behaviour

Unlike the 128-byte record functions, the block functions use the **record size** in +14 as one 16-bit word.
Set it before the first block call: after FOPEN, +14 is 0 but +15 holds CP/M's record count, so a block read
straight after FOPEN uses records of (+15 × 256) bytes.

The random record advances by the records read. A partial last record counts as read: HL includes it, and
its tail past the end of the file is **zeros** in the DTA. RDBLK does not use or change the extent (+12) or
the current record (+32). A sector that [WRSEQ](WRSEQ.md) still holds is read with what was written into it
([measured on six machines](https://github.com/andete/zerobas/blob/02db6c303428/evidence/fcbcall_probe.out)).

## Errors

| Condition | A | HL |
|---|---|---|
| the end of the file came before HL records | 1 | the records read, a partial last one included |
| a sector cannot be read, and the [disk-error handler](../overview/fcb.md#when-the-disk-fails) answers Ignore | 0 or 1, as without the error | as without the error |

After Ignore the references leave out everything behind the bad sector in one big read, though HL counts it. Ours reads on: only the
bad sector is lost ([six machines](https://github.com/andete/zerobas/blob/02db6c303428/evidence/ignore_probe.out)). So `TYPE` and `COPY` give the rest of the file after one Ignore.

## Our implementation

**Device names** (CON, AUX, NUL, LST, PRN) are answered without the disk: see [Device names in FCB calls](../overview/devices.md).

`k47b2_body`, reached through `bdos_tab` in [disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $47B2, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300; holds on both, and on ours. Gated under MSX-DOS by DOSL-D6 (record
size 64) in `make bdos-acceptance`.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, HL, the FCB, the DTA bytes the call touched), the reference's line first; the record layout is in the probe's header comment.
- Reads and the end: [NMS 1200](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbblk1.asm)
- The record size straight after FOPEN: [NMS 1200](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbblk3.asm)

**See also:** [The FCB, the DTA and the extent](../overview/fcb.md) · [RDBLK](RDBLK.md) · [WRBLK](WRBLK.md) · [WRZER](WRZER.md) · [FSIZE](FSIZE.md)
