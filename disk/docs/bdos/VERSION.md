<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# VERSION ($0C) — the CP/M version

Answers which CP/M version the BDOS imitates.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $0C.

## In / Out

| | In | Out |
|---|---|---|
| C | $0C | — |
| A | — | $22 |
| HL | — | $0022 |
| B | — | 0 |

## Behaviour

MSX-DOS 1 answers CP/M 2.2. A program that needs MSX-DOS 2 calls function $6F instead: MSX-DOS 1 answers A = 0 to it (see below). Through $F37D, interrupts are on during every call and when it returns, also for a program that had them off; only the CF-3300 returns with them off ([measured](https://github.com/andete/zerobas/blob/main/evidence/callints_probe.out)).

## Errors

Function numbers with no function answer A = 0, with the zero flag set, and do nothing: measured for $1C–$20,
$25, $29 and, above $30, for $31, $40, $5F, $6F, $7F and $FF.

## Our implementation

`bb_version` in [disk/kernel-errtext.asm](../../kernel-errtext.asm); the numbers without a function in `bm_none`, [disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $41EF, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- The system functions after start-up: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- The numbers without a function: gated by `make bdosf37d-acceptance` ($31, $40, $5F, $6F, $7F, $FF).

## Not yet measured

Nothing.

**See also:** [VERSION](VERSION.md) · [CURDRV](CURDRV.md) · [SELDSK](SELDSK.md) · [LOGIN](LOGIN.md) · [DSKRST](DSKRST.md) · [SETDTA](SETDTA.md) · [ALLOC](ALLOC.md)
