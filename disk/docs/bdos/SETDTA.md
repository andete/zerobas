<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# SETDTA ($1A) — set the DTA

Sets the memory the record and search functions read from and write to.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $1A.

## In / Out

| | In | Out |
|---|---|---|
| C | $1A | — |
| DE | the new DTA | kept |

## Behaviour

The DTA lives in the work-area cell $F23D. Through $F37D from BASIC it is **$0000** until the first SETDTA
or DSKRST; under MSX-DOS a program starts with it at $0080. See [the DTA](../overview/fcb.md#the-dta). Through $F37D, interrupts are on during every call and when it returns, also for a program that had them off; only the CF-3300 returns with them off ([measured](https://github.com/andete/zerobas/blob/main/evidence/callints_probe.out)).

## Errors

None.

## Our implementation

`setdta_cache_body` in [disk/kernel.asm](../../kernel.asm).

**Kernel entry:** $5058, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

The references answer A = $08 and F = 0; ours answers other working values. Nothing known reads them. Tracked as D-F37DREGS.

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- $0000 before, DE after: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)

## Not yet measured

Nothing.

**See also:** [VERSION](VERSION.md) · [CURDRV](CURDRV.md) · [SELDSK](SELDSK.md) · [LOGIN](LOGIN.md) · [DSKRST](DSKRST.md) · [SETDTA](SETDTA.md) · [ALLOC](ALLOC.md)
