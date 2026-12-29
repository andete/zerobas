<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.TIMI ($FD9F) — the timer interrupt

Turns the drive motor off a while after the last disk transfer, then passes the interrupt on to whatever held the hook
before.

**Called by:** the main ROM's interrupt routine, once per VDP frame interrupt (50 or 60 times a second).

## In / Out

| | In | Out |
|---|---|---|
| A | the VDP status | kept |
| every other register | — | kept |

## Behaviour

Both reference disk ROMs leave the motor running after a transfer and count interrupts down in their own work area.
The count holds while the drive works and is loaded when the transfer ends; the interrupt that brings it to 0 turns
the motor off.

| Machine | Count cell | Loaded with | Off after the last transfer |
|---|---|---|---|
| CF-3300 | $F1BF | $78 | 2.0 s at its 60 Hz (one write, `00` to the latch) |
| NMS 1200 | $F1C1 | $96 | 3.0 s at 50 Hz, 2.5 s at 60 Hz (it writes the latch on every interrupt) |

The count is a constant in both, whatever the machine's frequency: the NMS 1200 plugged into a 60 Hz machine
still loads $96 ([measured](https://github.com/andete/zerobas/blob/f48f5d3d4471/evidence/AE_motor60.out)). The CF-3300's disk ROM is built into a 60 Hz
machine.

An earlier claim that is an inter-slot call, `F7 <slot> <address> C9`, is kept in DRVINT ($FB29, three bytes per disk ROM: the slot and
the address) and called after the disk ROM's own work. A hook that begins with anything else counts as empty: DRVINT is 0. A
cartridge that puts a jump there stops the references at the start; ours starts, without that routine.

```mermaid
flowchart LR
    A["transfer ends"] --> B["count := 120"]
    C["interrupt"] --> D{"count"}
    D -- "0" --> F["the earlier H.TIMI"]
    D -- "not 0" --> E["count - 1"]
    E -- "now 0" --> G["motor off"] --> F
    E -- "not yet" --> F
```

## Errors

None.

## Our implementation

INIT puts the slot and the address of an earlier inter-slot call in DRVINT (`timi_keep`,
[disk/kernel-hooks.asm](../../kernel-hooks.asm)) and then claims the hook (`hook_tab`'s H_TIMI row,
[disk/kernel-rdblk.asm](../../kernel-rdblk.asm)). An INIT that finds its own claim there leaves DRVINT as it is: BASENT
from a running program keeps the hooks and then reruns every cartridge INIT (MemMan's installer does this on a machine with
no mapper), and a copy of the claim would make `ms_timi` run itself ([TIMIRERUN_run.out](https://github.com/andete/zerobas/blob/96c68a2926ca/evidence/TIMIRERUN_run.out)).
`ms_timi` in [disk/kernel-errtext.asm](../../kernel-errtext.asm) counts
`MOTOR_CNT` ($F1BF, the CF-3300's cell) down and calls MTOFF at 0, then calls the routine in DRVINT, if there is one. It works in the
Z80's second register set, so an interrupt takes no more stack than on the reference machines: 48 bytes. `fdc_prep` clears the
count when the motor starts and DSKIO's end loads 120, the CF-3300's constant (2.0 s at 60 Hz, 2.4 s at 50 Hz), in
[disk/driver.asm](../../driver.asm). FORMAT's error exit still turns the motor off at once.

zerobas BASIC writes nothing to H.TIMI: its own interrupt work runs in the BIOS interrupt, so DRVINT's entry is 0.

## Evidence

[An earlier claim, on the FS-5500F2](https://github.com/andete/zerobas/blob/ee82447c3de3/evidence/twodrives_ref.out) · [The count cells](https://github.com/andete/zerobas/blob/7ffac57d2bcd/scratchpad/AE_motorram.out)

## Not yet measured

- The CF-3300's disk ROM at 50 Hz (it is built into a 60 Hz machine).

**See also:** [MTOFF](../bios/MTOFF.md) · [DSKIO](../bios/DSKIO.md) · [How a hook works](../overview/basic-hooks.md)
