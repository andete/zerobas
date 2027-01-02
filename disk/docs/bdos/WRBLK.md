<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# WRBLK ($26) — write a block of records

Writes HL records, of the FCB's record size, from the DTA, starting at the random record.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $26.

## In / Out

| | In | Out |
|---|---|---|
| C | $26 | — |
| DE | an open [FCB](../overview/fcb.md): record size at +14 (a word), first record at +33.. | kept |
| HL | the number of records; 0 = set the file's size | the number written |
| A | — | 0 written · 1 not written |

## Behaviour

WRBLK writes at byte (random record × record size), advances the random record, and sets the file's size to
the larger of the old size and where the write stopped.

A place 16 MB or more from the start is a full disk: A = 1. The fourth byte of the
record number (+36) counts only when the record size is below 64; from 64 on it is ignored (through `PUT`, [measured on six machines](https://github.com/andete/zerobas/blob/f60b1db3395a/probes/basic/answers/farrecord.out)).

**HL = 0 writes nothing:** it sets the size to random record × record size, shrinking or growing the file.

Writing past the end leaves the bytes in between **not zeroed**: a sector the file already had keeps its
older bytes, and a new one keeps whatever the disk held. Use [WRZER](WRZER.md) to get zeros.

WRBLK does not use or change the extent (+12) or the current record (+32). It clears bit 6 of +24.

## Errors

| Condition | What happens |
|---|---|
| the write does not fit on the disk | A = 1, HL = 0, and the whole write is refused: the file stays as it was, no cluster is claimed |
| the disk is write-protected | the disk-error handler is called for the write: [When the disk fails](../overview/fcb.md#when-the-disk-fails) |
| no such drive (the drive byte) | A = 1 |

## Our implementation

**Device names** (CON, AUX, NUL, LST, PRN) are answered without the disk: see [Device names in FCB calls](../overview/devices.md).

`wrblk_body`, reached through `bdos_tab` in [disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $47BE, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

- Shrinking with HL = 0: the CF-3300's own truncation leaves the file unclosable (FCLOSE answers $FF and never
  writes the FAT chain); ours closes it. A deliberate difference.
- A block over a whole sector, when a part of that sector was read or written shortly before without a FCLOSE: the originals keep the old
  part in their buffer, and at the close it goes over the new block, so the new bytes are lost. On ours the file has what was written last.
  With a FCLOSE between them the originals are right too. A deliberate difference
  ([blockoverpart.out](https://github.com/andete/zerobas/blob/e27c5098a126/evidence/blockoverpart.out)).

## Evidence

Measured on the NMS 1200 and the CF-3300. Gated rows of `make bdos-acceptance`, against the CF-3300:
BDOSXG-TWICE, BDOSXG-WRBLK and BDOSXG-GROW (a full disk, compared on the disk image too), BDOSXW (write
protect), DOSL-D6 and DOSL-D7 (a sort that truncates and appends).

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, HL, the FCB, the DTA bytes the call touched), the reference's line first; the record layout is in the probe's header comment.
- Writes and sizes: [NMS 1200](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbblk1.asm)
- HL = 0: shrink and grow; the larger size: [NMS 1200](https://github.com/andete/zerobas/blob/274aec658fb4/scratchpad/XBBLK4_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/274aec658fb4/scratchpad/XBBLK4_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbblk4.asm)
- Past the end: the gap: [NMS 1200](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK6_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK6_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbblk6.asm)

## Not yet measured

Nothing.

**See also:** [The FCB, the DTA and the extent](../overview/fcb.md) · [RDBLK](RDBLK.md) · [WRBLK](WRBLK.md) · [WRZER](WRZER.md) · [FSIZE](FSIZE.md)
