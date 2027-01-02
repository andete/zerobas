<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# DSKFMT ($401C) — format a disk

Formats the disk in a drive with one of the formats [CHOICE](CHOICE.md) lists.

**Called by:** MSX-DOS and programs, with an inter-slot call (CALSLT) into the disk interface's slot. The slot is in DRVTBL at $FB22; $FB21 holds the number of drives, 0 when there is no interface.

## In / Out

| | In | Out |
|---|---|---|
| A | the choice, 1–4 | 0 done · an error code |
| D | the drive: 0 = A:, 1 = B: | — |
| HL | a work area | — |
| BC | the work area's size | — |
| carry | — | clear done · set failed |

## Behaviour

The choices are the interface's. On the CF-3300, and on ours:

| Choice | Media | Format |
|---|---|---|
| 1 | $FC | 1 side, 40 tracks |
| 2 | $FD | 2 sides, 40 tracks |
| 3 | $F8 | 1 side, 80 tracks |
| 4 | $F9 | 2 sides, 80 tracks (720 KB) |

Each gets its standard boot-sector parameters (the BPB: 512 bytes per sector, 2 FATs, the format's root
entries and size) and a FAT that starts with the media byte, $FF, $FF.

Whatever the disk held is gone: the rest of the FAT and the root directory are 0, and the data area is filled with one value, $40 or
$E5, which differs per interface (the CF-3300's $40 on ours).

On a machine with one drive, a call for the drive that is not in asks for the disk swap first, as
[DSKIO](DSKIO.md) does. Evidence: [phydrv.out](https://github.com/andete/zerobas/blob/57da02e4e87e/evidence/phydrv.out).

## Errors

| Condition | A | What is written |
|---|---|---|
| a choice the interface does not offer (0, 5–8, $80, $81, $FF measured) | 12 | nothing; BC and HL as entered |
| the disk is write-protected | 0 | nothing |
| no disk | 2 | nothing |

The NMS 1200 offers other choices: it refuses 3 and formats $F8 for 1, $F9 for 2.

## Our implementation

`dskfmt_body` in [disk/kernel-filecmd.asm](../../kernel-filecmd.asm).

## Differences from the reference

A drive the machine does not have (D = 2): both references format the disk that is in, and the NMS 1200 then answers
A = 12. Ours answers A = 12 and writes nothing.

The registers after a format (F, C, E, HL) differ. No program is known that reads them.

## Evidence

Raw logs: one hex record per case (the registers after the call and the buffer bytes it touched); the cases are listed in the probe's header comment.
- Choices 0–4: [NMS 1200](https://github.com/andete/zerobas/blob/8d44fda97fa9/scratchpad/XDFMT1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/8d44fda97fa9/scratchpad/XDFMT1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xdfmt1.asm)
- Refusals and the high bit: [NMS 1200](https://github.com/andete/zerobas/blob/99e34be703a2/scratchpad/XDFMT3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/9e9ccbd39b53/scratchpad/XDFMT3_run2.out) · [probe](https://github.com/andete/zerobas/blob/c8c5064a0c4e/probes/bios/spec/xdfmt3.asm)
- A write-protected disk, on the CF-3300: [the answer](https://github.com/andete/zerobas/blob/dbeb9e94246c/scratchpad/AE_g8_fmtwp_cf.out), [both images unchanged](https://github.com/andete/zerobas/blob/dbeb9e94246c/scratchpad/AE_g8_fmtwp_img.out).
- A disk that held files, formatted: [diskphys_probe.py](https://github.com/andete/zerobas/blob/326449087ba2/evidence/diskphys_probe.py), six original machines alike.
- An empty drive: measured on both machines (A = 2, carry set, B = 0).

## Not yet measured

Nothing.

**See also:** [DSKIO](DSKIO.md) · [DSKCHG](DSKCHG.md) · [GETDPB](GETDPB.md) · [CHOICE](CHOICE.md) · [DSKFMT](DSKFMT.md) · [MTOFF](MTOFF.md)
