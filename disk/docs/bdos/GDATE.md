<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# GDATE ($2A) — get the date

Answers the date.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $2A.

## In / Out

| | In | Out |
|---|---|---|
| C | $2A | — |
| HL | — | the year |
| D | — | the month, 1–12 |
| E | — | the day |
| A | — | the day of the week, Sunday = 0 |

## Behaviour

An MSX1 has no clock chip: the date is 1984-01-01 after start-up, then whatever [SDATE](SDATE.md) set. The
day of the week is computed from the date. Files written get this date ([FCLOSE](FCLOSE.md)). Through $F37D, interrupts are off when the call returns, as after every BDOS call there.

## Errors

None.

## Our implementation

`gdate_body` in [disk/kernel-chanrand.asm](../../kernel-chanrand.asm).

**Kernel entry:** $553C, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- After start-up, after SDATE: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- The day of the week: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys3.asm)
- The 15th of every month: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS4_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS4_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys4.asm)

## Not yet measured

Nothing.

**See also:** [GDATE](GDATE.md) · [SDATE](SDATE.md) · [GTIME](GTIME.md) · [STIME](STIME.md) · [FCLOSE](FCLOSE.md) (which date a file gets)
