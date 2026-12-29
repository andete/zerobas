<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# CURDRV ($19) — the current drive

Answers the current drive.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $19.

## In / Out

| | In | Out |
|---|---|---|
| C | $19 | — |
| A | — | 0 = A:, 1 = B: |

## Behaviour

Drive A after start-up and after [DSKRST](DSKRST.md); otherwise the last [SELDSK](SELDSK.md). Through $F37D, interrupts are on during every call and when it returns, also for a program that had them off; only the CF-3300 returns with them off ([measured](https://github.com/andete/zerobas/blob/main/evidence/callints_probe.out)).

## Errors

None.

## Our implementation

`curdrv_body` in [disk/kernel.asm](../../kernel.asm).

**Kernel entry:** $50C4, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- After start-up: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- After SELDSK 1, then DSKRST: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys2.asm)

## Not yet measured

Nothing.

**See also:** [VERSION](VERSION.md) · [CURDRV](CURDRV.md) · [SELDSK](SELDSK.md) · [LOGIN](LOGIN.md) · [DSKRST](DSKRST.md) · [SETDTA](SETDTA.md) · [ALLOC](ALLOC.md)
