<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# ALLOC ($1B) — disk size and free space

Answers a disk's geometry and its free space.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $1B.

## In / Out

| | In | Out |
|---|---|---|
| C | $1B | — |
| E | the drive: 0 = current, 1 = A: | — |
| A | — | sectors per cluster |
| BC | — | bytes per sector |
| DE | — | clusters on the disk |
| HL | — | free clusters |
| IX | — | the drive's DPB (disk parameter block) |
| IY | — | the FAT buffer |

## Behaviour

An empty 720 KB disk answers A = 2, BC = 512, DE = 713 and HL = 713. So the free space in bytes is
HL × A × BC. IX and IY point into the disk ROM's own work area, so their values differ between interfaces; a
program may read through them but should not keep them. Through $F37D, interrupts are off when the call returns, as after every BDOS call there.

## Errors

None measured.

## Our implementation

`getalloc_body` in [disk/kernel-dirsearch.asm](../../kernel-dirsearch.asm).

**Kernel entry:** $505D, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- The empty disk: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- IX at the DPB, IY at the FAT: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys2.asm)
- Gated under MSX-DOS: `make bdos-acceptance` (BDOSX9, DOSL-D4).

## Not yet measured

- A drive that is not there; an empty drive.

**See also:** [VERSION](VERSION.md) · [CURDRV](CURDRV.md) · [SELDSK](SELDSK.md) · [LOGIN](LOGIN.md) · [DSKRST](DSKRST.md) · [SETDTA](SETDTA.md) · [ALLOC](ALLOC.md)
