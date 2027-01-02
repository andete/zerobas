<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# WRZER ($28) — write a record, zero-filling the gap

Writes the DTA's 128 bytes at the random record, as [WRRND](WRRND.md), but fills any gap before it with
zeros.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $28.

## In / Out

| | In | Out |
|---|---|---|
| C | $28 | — |
| DE | an open [FCB](../overview/fcb.md); the record number at +33..+35 | kept |
| the [DTA](../overview/fcb.md#the-dta) | 128 bytes to write | left |
| A | — | 0 written · 1 not written |

## Behaviour

The record is always 128 bytes, whatever the record size at +14 and whatever HL. When the record lies past
the end, every record between the old end and it is written as zeros, in new clusters too, over whatever the
disk held. WRZER never shrinks a file.

The DTA keeps the caller's record, also when it lies in page 1 ([measured on five machines](https://github.com/andete/zerobas/blob/02db6c303428/evidence/page1dta_probe.out)).

It clears the record size (+14, keeping +15) and sets CP/M's split of the position: +12 the extent
(record ÷ 128) and +32 the record inside it (record mod 128). +28 and +30 point at the cluster the call
reached last: the record's own, or, when it zero-filled a gap, the one holding the record before it.

## Errors

| Condition | What happens |
|---|---|
| no such drive (the drive byte) | A = 1 |
| the disk has no room up to the record | A = 1, the file as it was; +12, +14 and +32 hold the record asked for ([measured on six machines](https://github.com/andete/zerobas/blob/02db6c303428/evidence/fcbcall_probe.out)) |
| the disk is write-protected | [When the disk fails](../overview/fcb.md#when-the-disk-fails). Without a handler ours answers A = 2 when it is refused while filling with zeros |

## Our implementation

**Device names** (CON, AUX, NUL, LST, PRN) are answered without the disk: see [Device names in FCB calls](../overview/devices.md).

`wrz_ent`, reached through `bdos_tab` in [disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $47D1, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

None known.

## Evidence

Measured on the NMS 1200 and the CF-3300. Gated rows of `make bdos-acceptance`, against the CF-3300: WRZER
(records 0..19 read zero over a disk filled with $CC, where WRRND's read $CC), BDOSX9, DOSL-D6.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, HL, the FCB, the DTA bytes the call touched), the reference's line first; the record layout is in the probe's header comment.
- Zero fill: [NMS 1200](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK10_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK10_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbblk10.asm)
- Past 16 KB: the extent split: [NMS 1200](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK7_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK7_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbblk7.asm)

**See also:** [The FCB, the DTA and the extent](../overview/fcb.md) · [RDBLK](RDBLK.md) · [WRBLK](WRBLK.md) · [WRZER](WRZER.md) · [FSIZE](FSIZE.md)
