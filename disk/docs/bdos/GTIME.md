<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# GTIME ($2C) — get the time

Answers the time of day.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $2C.

## In / Out

| | In | Out |
|---|---|---|
| C | $2C | — |
| H | — | hours |
| L | — | minutes |
| D | — | seconds |
| A | — | 0 |

## Behaviour

An MSX1 has no clock chip: the time is always 00:00:00, even after [STIME](STIME.md). Files get time 0. Through $F37D, interrupts are off when the call returns, as after every BDOS call there.

## Errors

None.

## Our implementation

`bb_gtime` in [disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $55DB, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- After start-up and after STIME: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)

## Not yet measured

Nothing.

**See also:** [GDATE](GDATE.md) · [SDATE](SDATE.md) · [GTIME](GTIME.md) · [STIME](STIME.md) · [FCLOSE](FCLOSE.md) (which date a file gets)
