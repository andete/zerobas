<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FMAKE ($16) — create a file

Creates the file named in the FCB, empty, and fills the FCB as [FOPEN](FOPEN.md) would, ready to write.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $16.

## In / Out

| | In | Out |
|---|---|---|
| C | $16 | — |
| DE | the [FCB](../overview/fcb.md): drive and name | kept |
| A | — | 0 created · $FF not created |

**The FCB after FMAKE:**

| Offset | Value |
|---|---|
| +12, +13 | as entered |
| +14..+19 | 0 (record size, file size) |
| +20 | today's date (the date after start-up, 1984-01-01, is $0821) |
| +22 | time 0 |
| +24 | $40 |
| +25 | the new entry's index in the directory |
| +26..+31 | 0 |
| +32..+36 | as entered |

## Behaviour

The new file takes the **first free** directory entry: after the file in entry 0 is deleted, the next new
name gets index 0. A name that already exists is made again: FMAKE answers 0, with today's date. No data
cluster is taken until the first write, so an empty file uses none.

## Errors

Not measured on the references. Ours answers $FF for a full directory, a write-protected disk and a disk
error. On a write-protected disk the disk-error handler (DISKVE) is called first, on the references and on
ours alike: see the BDOSXE rows of `make bdos-acceptance`.

## Our implementation

`bdos_create_body` in [disk/driver.asm](../../driver.asm), pinned at the CF-3300's $461D.

## Evidence

Measured on the NMS 1200 and the CF-3300; every rule above holds on both, and on ours.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, the FCB, the DTA's first
13 bytes), the reference's line first; the record layout is in the probe's header comment.
- Make, close, open: [NMS 1200](../../../scratchpad/XBFILE1_run1.out) · [CF-3300](../../../scratchpad/XBFILE1_run2.out) · [probe](../../../probes/bios/spec/xbfile1.asm)
- Make over a pre-filled FCB, make again: [NMS 1200](../../../scratchpad/XBFILE2_run1.out) · [CF-3300](../../../scratchpad/XBFILE2_run2.out) · [probe](../../../probes/bios/spec/xbfile2.asm)
- The first free entry: [NMS 1200](../../../scratchpad/XBFILE4_run1.out) · [CF-3300](../../../scratchpad/XBFILE4_run2.out) · [probe](../../../probes/bios/spec/xbfile4.asm)

## Not yet measured

- FMAKE of a file that holds data: whether its clusters are freed.
- A full directory; a write-protected disk; an explicit drive byte.

**See also:** [FOPEN](FOPEN.md) · [FCLOSE](FCLOSE.md) · [FDEL](FDEL.md) · [The FCB](../overview/fcb.md)
