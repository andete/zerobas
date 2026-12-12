<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# CHOICE ($4019) — the format menu

Answers the text a FORMAT command shows to let the user choose a disk format.

**Called by:** MSX-DOS and programs, with an inter-slot call (CALSLT) into the disk interface's slot. The slot is in DRVTBL at $FB22; $FB21 holds the number of drives, 0 when there is no interface.

## In / Out

| | In | Out |
|---|---|---|
| HL | — | the menu text, inside the disk ROM; 0 if there is only one format |
| AF, BC, DE | — | kept |

## Behaviour

The text lives in the disk ROM, so a caller reads it with RDSLT or prints it from the disk ROM's slot. Its
choices are the ones [DSKFMT](DSKFMT.md) takes. CHOICE writes nothing.

## Errors

None.

## Our implementation

`choice` in [disk/driver.asm](../../driver.asm); the text is `choice_txt` in
[disk/kernel-date.asm](../../kernel-date.asm). It offers the CF-3300's four formats.

## Evidence

Raw logs: one hex record per case (the registers after the call and the buffer bytes it touched); the cases are listed in the probe's header comment.
- With the motor off: [NMS 1200](https://github.com/andete/zerobas/blob/2100fd867b9b/scratchpad/XCHOICE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/2100fd867b9b/scratchpad/XCHOICE1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xchoice1.asm)
- After a read: [NMS 1200](https://github.com/andete/zerobas/blob/e220dc7906a7/scratchpad/XCHOICE2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/e220dc7906a7/scratchpad/XCHOICE2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xchoice2.asm)

## Not yet measured

- Whether any interface answers HL = 0.

**See also:** [DSKIO](DSKIO.md) · [DSKCHG](DSKCHG.md) · [GETDPB](GETDPB.md) · [CHOICE](CHOICE.md) · [DSKFMT](DSKFMT.md) · [MTOFF](MTOFF.md)
