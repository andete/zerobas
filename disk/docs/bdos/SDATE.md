<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# SDATE ($2B) — set the date

Sets the date.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $2B.

## In / Out

| | In | Out |
|---|---|---|
| C | $2B | — |
| HL | the year | — |
| D | the month | — |
| E | the day | — |
| A | — | 0 accepted · $FF refused |

## Behaviour

A date is accepted when the year is 1980–2099, the month 1–12 and the day 1 up to that month's own length (February 29 in a
leap year only, [measured on six machines](https://github.com/andete/zerobas/blob/f69a29d79de6/evidence/fcbcall_probe.out)). The clock chip holds years up to 2079: on a machine with one, 2080 reads back as 1980. A date accepted also goes to the clock chip when there
is one; the chip's day of the week is left as it is. A = 0 means
accepted; it is not the day of the week ([GDATE](GDATE.md) answers that). Through $F37D, interrupts are on during every call and when it returns, also for a program that had them off; only the CF-3300 returns with them off ([measured](https://github.com/andete/zerobas/blob/main/evidence/callints_probe.out)).

## Errors

| Condition | A | The stored date |
|---|---|---|
| month 0 or 13 | $FF | unchanged: no field written |
| a year before 1980 or after 2099 | $FF | unchanged |
| day 0, or past the month's length (32, November 31) | $FF | unchanged |

## Our implementation

`sdate_body` in [disk/kernel-date.asm](../../kernel-date.asm); the check and the day count are `sd_days` in
[disk/kernel-chanrand.asm](../../kernel-chanrand.asm).

**Kernel entry:** $5552, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- A valid date, month 13: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- Refusals: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys2.asm)
- Month lengths and the edges: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys3.asm)
- Every month: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS4_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS4_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys4.asm)
- With a clock chip: [the three MSX2 references](https://github.com/andete/zerobas/blob/b6ca85663d67/evidence/AE_xclkdos_msx2.out) · [the probe](https://github.com/andete/zerobas/blob/b6ca85663d67/probes/bios/spec/xclkdos.asm) · checked on our machines by `make clock-acceptance`

**See also:** [GDATE](GDATE.md) · [SDATE](SDATE.md) · [GTIME](GTIME.md) · [STIME](STIME.md) · [FCLOSE](FCLOSE.md) (which date a file gets)
