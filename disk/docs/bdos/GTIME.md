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
| BC | — | the same as HL (with a clock chip) |
| E | — | 0 |
| A | — | 0 |

## Behaviour

With a clock chip the time is the chip's at each call, and a file written gets it in steps of two seconds. Without one the time is
always 00:00:00, even after [STIME](STIME.md), and files get time 0. Through $F37D, interrupts are on during every call and when it returns, also for a program that had them off; only the CF-3300 returns with them off ([measured](https://github.com/andete/zerobas/blob/main/evidence/callints_probe.out)).

## Errors

None.

## Our implementation

`gtime_body` in [disk/kernel-date.asm](../../kernel-date.asm); `clk_find` in [disk/kernel-filecmd.asm](../../kernel-filecmd.asm) looks for the chip at start-up.

**Kernel entry:** $55DB, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

It clears $F306. MSX-DOS gives a program HL only then; otherwise L is A, so the minutes would always be 0.

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- After start-up and after STIME: [NMS 1200](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95d8d6584dc8/scratchpad/XBSYS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbsys1.asm)
- With a clock chip: [the three MSX2 references](https://github.com/andete/zerobas/blob/b6ca85663d67/evidence/AE_xclkdos_msx2.out) · [the probe](https://github.com/andete/zerobas/blob/b6ca85663d67/probes/bios/spec/xclkdos.asm) · checked on our machines by `make clock-acceptance`
- From an MSX-DOS program: [three MSX2 originals](https://github.com/andete/zerobas/blob/067ecfd861c1/evidence/dosclock_probe.out) · [the probe](https://github.com/andete/zerobas/blob/067ecfd861c1/evidence/dosclock_probe.py)

## Not yet measured

Nothing.

**See also:** [GDATE](GDATE.md) · [SDATE](SDATE.md) · [GTIME](GTIME.md) · [STIME](STIME.md) · [FCLOSE](FCLOSE.md) (which date a file gets)
