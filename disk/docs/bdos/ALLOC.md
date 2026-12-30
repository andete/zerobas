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
| E | the drive: 0 = current, 1 = A:, 2 = B: | — |
| A | — | sectors per cluster |
| BC | — | bytes per sector |
| DE | — | clusters on the disk |
| HL | — | free clusters |
| IX | — | the drive's DPB (disk parameter block) |
| IY | — | the FAT buffer |

## Behaviour

An empty 720 KB disk answers A = 2, BC = 512, DE = 713 and HL = 713. So the free space in bytes is
HL × A × BC. IX and IY point into the disk ROM's own work area, so their values differ between interfaces; a
program may read through them but should not keep them. On the CF-3300 IX is $F195 for drive A and $F1AA for B
(each DPB starts with its drive number and media byte), and IY is $E595 for A and $DF94 for B (each starts
with the FAT's media byte). The same holds through $0005 and through $F37D. Through $F37D, interrupts are on during every call and when it returns, also for a program that had them off; only the CF-3300 returns with them off ([measured](https://github.com/andete/zerobas/blob/main/evidence/callints_probe.out)).

## Errors

No disk in the drive: from BASIC, error 70 (Disk offline), on [six original machines](https://github.com/andete/zerobas/blob/05fe06ab2284/evidence/diskphys_probe.py) and ours.

## Our implementation

`getalloc_body` in [disk/kernel-dirsearch.asm](../../kernel-dirsearch.asm). BASIC's DSKF calls it too, as the CF-3300's
Disk BASIC calls its GETALLOC. IX is the mounted drive's DPB, at
the CF-3300's addresses. IY is the mounted drive's FAT image, also at the CF-3300's addresses: $E595 for A, $DF94 for B (img_base,
[disk/kernel-basent.asm](../../kernel-basent.asm); [ALLOCIXIY_run.out](https://github.com/andete/zerobas/blob/54984adf44ca/evidence/ALLOCIXIY_run.out)).

**Kernel entry:** $505D, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- The empty disk: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- IX at the DPB, IY at the FAT: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys2.asm)
- Every register for A:, B: and the current drive, through $0005 and $F37D: [ALLOCIXIY_run.out](https://github.com/andete/zerobas/blob/54984adf44ca/evidence/ALLOCIXIY_run.out) · [probe](https://github.com/andete/zerobas/blob/6364c6156f1f/probes/disk/allocixiy.asm)
- Gated under MSX-DOS: `make bdos-acceptance` (BDOSX9, DOSL-D4, ALLOCIXIY).

A drive the machine does not have answers A = $FF, and nothing is read ([AE_xdrvb.out](https://github.com/andete/zerobas/blob/e8fc197b0be7/evidence/AE_xdrvb.out)).

## Not yet measured

Nothing.

**See also:** [VERSION](VERSION.md) · [CURDRV](CURDRV.md) · [SELDSK](SELDSK.md) · [LOGIN](LOGIN.md) · [DSKRST](DSKRST.md) · [SETDTA](SETDTA.md) · [ALLOC](ALLOC.md)
