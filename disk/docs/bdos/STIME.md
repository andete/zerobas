<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# STIME ($2D) — set the time

Sets the clock chip's time. Without a chip the time is accepted and forgotten.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $2D.

## In / Out

| | In | Out |
|---|---|---|
| C | $2D | — |
| H | hours | — |
| L | minutes | — |
| D | seconds | — |
| A | — | 0 accepted · $FF refused |

## Behaviour

A valid time (up to 23:59:59) is accepted with A = 0 and goes to the clock chip. Without a chip [GTIME](GTIME.md) still reads
00:00:00. Through $F37D, interrupts are on during every call and when it returns, also for a program that had them off; only the CF-3300 returns with them off ([measured](https://github.com/andete/zerobas/blob/main/evidence/callints_probe.out)).

## Errors

| Condition | A |
|---|---|
| hour 24 or more, minute 60, second 60 | $FF |

## Our implementation

`stime_body` in [disk/kernel-date.asm](../../kernel-date.asm). `clk_put` writes the digits twice: beside an old digit a new one can make an hour like 25,
which openMSX's clock chip changes at once.

**Kernel entry:** $55E6, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- 12:34:56 and hour 25: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- The other refusals: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbsys2.asm)
- With a clock chip: [the three MSX2 references](https://github.com/andete/zerobas/blob/b6ca85663d67/evidence/AE_xclkdos_msx2.out) · [the probe](https://github.com/andete/zerobas/blob/b6ca85663d67/probes/bios/spec/xclkdos.asm) · checked on our machines by `make clock-acceptance`

## Not yet measured

Nothing.

**See also:** [GDATE](GDATE.md) · [SDATE](SDATE.md) · [GTIME](GTIME.md) · [STIME](STIME.md) · [FCLOSE](FCLOSE.md) (which date a file gets)
