<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FOPEN ($0F) — open a file

Finds the file named in the FCB and fills the FCB from its directory entry, so the record functions can
read and write it.

**Called by:** programs, through the BDOS entry at $F37D (MSX-DOS: $0005), with C = $0F.

## In / Out

| | In | Out |
|---|---|---|
| C | $0F | — |
| DE | the FCB: drive (+0), name (+1..+11), extent (+12) | kept |
| A | — | 0 opened · $FF not opened |
| carry | — | see *Errors* |

**The FCB after a successful open:**

| Offset | Field | Value |
|---|---|---|
| +12 | extent | as entered |
| +14 | — | 0 |
| +15 | records in this extent | at most 128 |
| +16..+19 | file size, in bytes | from the directory |
| +20, +22 | date, time | from the directory |
| +24 | — | $40 |
| +25 | directory entry index | |
| +26, +28 | first cluster, current cluster | both the file's first cluster |
| +30 | — | 0 |

## Extents

MSX-DOS 1 inherits the FCB from CP/M, where a file is read in **extents** of 16384 bytes: 128 records of
128 bytes. The extent byte (+12) says which 16 KB slice of the file the FCB is looking at; +15 counts the
records in that slice. Most programs leave +12 at 0 and use the random-record field (+33..+36) instead,
which counts across extents.

## Behaviour

FOPEN looks the name up in the directory of the drive in +0 (0 = the current drive). It opens extent
`e` (+12) when the file's size, rounded up to whole records of 128 bytes, reaches `e × 16384`. So a 16384-byte file
(and one of 16257 bytes) opens at extent 0 and at extent 1, and an empty file refuses extent 1. +15 then counts the
records from the start of that extent to the end of the file, at most 128: for the 16384-byte file 128 at extent 0 and
0 at extent 1.

It does not clear the FCB: +13 and +32 to +36 keep what the program left there, so a program sets the current record
(+32) itself ([measured on six machines](https://github.com/andete/zerobas/blob/7b7b9cd1badd/evidence/fcbcall_probe.out)).

```mermaid
flowchart LR
    A[FOPEN] --> B{name in directory?}
    B -- no --> N["A = $FF, carry set"]
    B -- yes --> C{"extent × 16384 ≤ size in whole records?"}
    C -- no --> E["A = $FF, carry clear"]
    C -- yes --> F["fill the FCB, A = 0, carry clear"]
```

A hidden, system or directory entry is opened only when the drive byte has bit 7 set; otherwise FOPEN answers $FF ([the rule](../overview/fcb.md#hidden-system-and-directory-entries)).

## Errors

| Condition | A | Carry |
|---|---|---|
| no such file | $FF | set |
| no such drive (the drive byte) | $FF | set |
| the file does not reach that extent | $FF | **clear** (+14 := 0, the rest of the FCB left) |

The carry tells a missing file apart from a refused extent.

## Our implementation

**Device names** (CON, AUX, NUL, LST, PRN) are answered without the disk: see [Device names in FCB calls](../overview/devices.md).

`bdos_open` in [disk/fat.asm](../../fat.asm), reached through `bdos_tab` in
[disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $4462, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

None known.

## Evidence

Measured on the NMS 1200 and the CF-3300; every rule holds on both.
- [Open, close, make: round 1](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run2.out)
- [Extents and the carry: round 3](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE3_run2.out)
- [A 16384-byte file at extents 0 and 1: round 4](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE4_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE4_run2.out)

**See also:** [FCLOSE](FCLOSE.md) · [FMAKE](FMAKE.md) · [The FCB](../overview/fcb.md)
