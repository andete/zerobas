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
| CF-3300 | $F1BF | $78 | 2.0 s (one write, `00` to the latch) |
| NMS 1200 | $F1C1 | $96 | 3.0 s at 50 Hz (it writes the latch on every interrupt) |

Neither keeps a copy of an earlier H.TIMI claim that RAM shows: a marker put in the hook before INIT is in no RAM cell
after the claim.

```mermaid
flowchart LR
    A["transfer ends"] --> B["count := 100"]
    C["interrupt"] --> D{"count"}
    D -- "0" --> F["the earlier H.TIMI"]
    D -- "not 0" --> E["count - 1"]
    E -- "now 0" --> G["motor off"] --> F
    E -- "not yet" --> F
```

## Errors

None.

## Our implementation

INIT copies the cell's five bytes to `TIMI_SAVE` ($F1C0..$F1C4) and then claims it (`hook_tab`'s H_TIMI row,
[disk/kernel-rdblk.asm](../../kernel-rdblk.asm)). `ms_timi` in [disk/kernel-hooks.asm](../../kernel-hooks.asm) counts
`MOTOR_CNT` ($F1BF, the CF-3300's cell) down and calls MTOFF at 0, then jumps to `TIMI_SAVE`. `fdc_prep` clears the
count when the motor starts and DSKIO's end loads 100 (2.0 s at 50 Hz) in
[disk/driver.asm](../../driver.asm). FORMAT's error exit still turns the motor off at once.

zerobas BASIC writes nothing to H.TIMI: its own interrupt work runs in the BIOS interrupt, so the copy holds `ret`.

## Evidence

[The count cells and the marker test](https://github.com/andete/zerobas/blob/7ffac57d2bcd/scratchpad/AE_motorram.out)

## Not yet measured

- At 60 Hz: whether either reference counts frames (100 frames are 1.67 s there, ours too) or time.

**See also:** [MTOFF](../bios/MTOFF.md) · [DSKIO](../bios/DSKIO.md) · [How a hook works](../overview/basic-hooks.md)
