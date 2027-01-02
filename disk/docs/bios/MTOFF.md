<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# MTOFF ($401F) — stop the drive motors

Turns the drive motors off. MSX-DOS and BASIC call it when they have finished with the disk for a while.

**Called by:** MSX-DOS and programs, with an inter-slot call (CALSLT) into the disk interface's slot. The slot is in DRVTBL at $FB22; $FB21 holds the number of drives, 0 when there is no interface.

## In / Out

| | In | Out |
|---|---|---|
| DE | — | kept |
| A, F, BC, HL | — | the interface's own; on the CF-3300 A = 0, BC and HL kept |

## Behaviour

MTOFF writes nothing a program passed it and does not affect [DSKCHG](DSKCHG.md)'s count. Interrupts are off
after the call. The registers it returns differ by interface (the NMS 1200 answers A = 3, BC = $0022 every
time), so a caller should not rely on them.

## Errors

None.

## Our implementation

`mtoff` in [disk/driver.asm](../../driver.asm). It answers as the CF-3300's.

## Evidence

Raw logs: one hex record per case (the registers after the call and the buffer bytes it touched); the cases are listed in the probe's header comment.
- With the motor off: [NMS 1200](https://github.com/andete/zerobas/blob/2100fd867b9b/scratchpad/XCHOICE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/2100fd867b9b/scratchpad/XCHOICE1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xchoice1.asm)
- Right after a read: [NMS 1200](https://github.com/andete/zerobas/blob/e220dc7906a7/scratchpad/XCHOICE2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/e220dc7906a7/scratchpad/XCHOICE2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xchoice2.asm)

The motor itself: the drive's light goes out at once on the CF-3300 and the NMS 1200, and within a second on the NMS 8250 ([mtoff4029_probe.out](https://github.com/andete/zerobas/blob/02db6c303428/evidence/mtoff4029_probe.out)).

**See also:** [$4029](../fixed/4029.md), every interface's motors · [DSKIO](DSKIO.md) · [DSKCHG](DSKCHG.md) · [GETDPB](GETDPB.md) · [CHOICE](CHOICE.md) · [DSKFMT](DSKFMT.md) · [MTOFF](MTOFF.md)
