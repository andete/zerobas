<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# DSKRST ($0D) — reset the disk system

Resets the disk system: the DTA back to $0080, drive A current, buffers written.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $0D.

## In / Out

| | In | Out |
|---|---|---|
| C | $0D | — |
| A | — | 0 |

## Behaviour

DSKRST sets the DTA to $0080 and makes drive A the current drive, whatever E holds. A sector still held from
a sequential write ([WRSEQ](WRSEQ.md)) is written to the disk, and so is a FAT changed since it was last
written, marked clean first (see [$50A9](../fixed/50A9.md)). Under MSX-DOS the kernel's DSKRST sets the DTA at
$509F and runs into $50A9, the entry the kernel also calls at every warm start. Through $F37D, interrupts are on during every call and when it returns, also for a program that had them off; only the CF-3300 returns with them off ([measured](https://github.com/andete/zerobas/blob/main/evidence/callints_probe.out)).

## Errors

None.

## Our implementation

`bb_dskrst` in [disk/fat.asm](../../fat.asm) for $F37D; `k_509F` into `w50a9_stub` in
[disk/kernel.asm](../../kernel.asm) for the kernel entry. Both write back through `imf_clean`.

**Kernel entry:** $509F, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- The DTA reset: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- Drive A current again: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys2.asm)
- $509F runs into $50A9, the DTA kept by $50A9 itself: [both machines](https://github.com/andete/zerobas/blob/5a1375351179/evidence/AE_dskrst50.out) · [probe](https://github.com/andete/zerobas/blob/5a1375351179/evidence/dskrst50_probe.py)
- Whatever E is: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys3.asm)

## Not yet measured

Nothing.

**See also:** [VERSION](VERSION.md) · [CURDRV](CURDRV.md) · [SELDSK](SELDSK.md) · [LOGIN](LOGIN.md) · [DSKRST](DSKRST.md) · [SETDTA](SETDTA.md) · [ALLOC](ALLOC.md)
