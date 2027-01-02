<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# SELDSK ($0E) — select a drive

Makes a drive the current one.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $0E.

## In / Out

| | In | Out |
|---|---|---|
| C | $0E | — |
| E | the drive: 0 = A:, 1 = B: | kept |
| A | — | the number of drives |

## Behaviour

The current drive is the one an FCB's drive byte 0 means. A one-drive machine answers **2**: drive A and its
**phantom drive B**, the same physical drive. Using B: makes MSX-DOS ask the user to swap disks ([SFIRST](SFIRST.md)). Through $F37D, interrupts are on during every call and when it returns, also for a program that had them off; only the CF-3300 returns with them off ([measured](https://github.com/andete/zerobas/blob/main/evidence/callints_probe.out)).

## Errors

A drive number past the last one (E = 2 and up) leaves the current drive as it is; A is the number of drives, as always
([measured on six machines](https://github.com/andete/zerobas/blob/02db6c303428/evidence/fcbcall_probe.out)).

## Our implementation

`seldsk_set` in [disk/kernel-rdblk.asm](../../kernel-rdblk.asm).

**Kernel entry:** $50D5, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- SELDSK 0: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- SELDSK 1, then CURDRV: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys3.asm)

**See also:** [VERSION](VERSION.md) · [CURDRV](CURDRV.md) · [SELDSK](SELDSK.md) · [LOGIN](LOGIN.md) · [DSKRST](DSKRST.md) · [SETDTA](SETDTA.md) · [ALLOC](ALLOC.md)
