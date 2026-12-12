<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FSIZE ($23) — get a file's size in records

Puts the size of the file named in the FCB, counted in 128-byte records, into the FCB's random record field.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $23.

## In / Out

| | In | Out |
|---|---|---|
| C | $23 | — |
| DE | an [FCB](../overview/fcb.md) holding the name | kept |
| A | — | 0 found · $FF not found |
| FCB +33..+35 | — | the size in records |
| FCB +36 | — | left as entered |

## Behaviour

A file of 768 bytes gives 6; a size that is not a multiple of 128 is rounded up (200 bytes give 2). The record
size at +14 does not change the unit: FSIZE always counts 128-byte records, and it clears +14 (keeping +15).
The rest of the FCB is left as entered.

FSIZE reads the size from the **directory**, so bytes written to a file that is still open are not counted
until [FCLOSE](FCLOSE.md) writes the entry.

## Errors

| Condition | A | Carry |
|---|---|---|
| no such file | $FF | set |

## Our implementation

`fsize_body` in [disk/kernel-wrblk.asm](../../kernel-wrblk.asm).

**Kernel entry:** $501E, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300; holds on both, and on ours.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, the FCB, the DTA's first
13 bytes), the reference's line first; the record layout is in the probe's header comment.
- An empty file: 0: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbfile1.asm)
- A 6-record file over $FF bytes; a missing file: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile3.asm)

The rounding, +14 and the directory: [NMS 1200](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK1_run1.out) ·
[CF-3300](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XBBLK1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbblk1.asm).

## Differences from the reference

None: ours clears +14 as the references do.

## Not yet measured

Nothing.

**See also:** [The FCB](../overview/fcb.md)
