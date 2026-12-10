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

A file of 768 bytes gives 6. A program that wants to append sets the random record to the size this way and
then writes at it. The rest of the FCB is left as entered.

## Errors

| Condition | A | Carry |
|---|---|---|
| no such file | $FF | set |

## Our implementation

`fsize_body` in [disk/kernel-wrblk.asm](../../kernel-wrblk.asm).

## Evidence

Measured on the NMS 1200 and the CF-3300; holds on both, and on ours.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, the FCB, the DTA's first
13 bytes), the reference's line first; the record layout is in the probe's header comment.
- An empty file: 0: [NMS 1200](../../../scratchpad/XBFILE1_run1.out) · [CF-3300](../../../scratchpad/XBFILE1_run2.out) · [probe](../../../probes/bios/spec/xbfile1.asm)
- A 6-record file over $FF bytes; a missing file: [NMS 1200](../../../scratchpad/XBFILE3_run1.out) · [CF-3300](../../../scratchpad/XBFILE3_run2.out) · [probe](../../../probes/bios/spec/xbfile3.asm)

## Not yet measured

- A size that is not a multiple of 128: whether it rounds up.
- Whether the record size at +14 changes the unit.

**See also:** [The FCB](../overview/fcb.md)
