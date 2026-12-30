<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# DSKCHG ($4013) — has the disk changed?

Answers whether the disk in a drive may have been changed, and when it reads the disk, fills a DPB for it.

**Called by:** MSX-DOS and programs, with an inter-slot call (CALSLT) into the disk interface's slot. The slot is in DRVTBL at $FB22; $FB21 holds the number of drives, 0 when there is no interface.

## In / Out

| | In | Out |
|---|---|---|
| A | the drive: 0 = A:, 1 = B: | the disk's media byte, when it read · the drive, when it answers "unchanged" |
| B | — | 1 unchanged · 0 unknown · $FF changed |
| C | the media byte the caller last saw | as entered |
| HL | a DPB to fill | — |
| carry | — | set on an error |

## Behaviour

DSKCHG counts timer interrupts since it last **read** the disk. A disk cannot be swapped faster than a
second or so, so:

```mermaid
flowchart LR
    A[DSKCHG] --> T{"read the disk within the last ~1 s?"}
    T -- yes --> U["B = 1, unchanged; nothing read"]
    T -- "no, or the first call" --> R["read the FAT's first byte, the media byte; fill the DPB at HL for it"]
    R --> C{"media byte = C?"}
    C -- yes --> Z["B = 0, unknown"]
    C -- no --> F["B = $FF, changed"]
```

The window is the interface's: the CF-3300 answers "unchanged" up to 56 interrupts after a read and reads
from 64 on (at 60 Hz, about one second); the NMS 1200 reads from 56 on (at 50 Hz). A DSKCHG that reads
restarts the count; an "unchanged" answer, GETDPB and MTOFF do not. A sector read with [DSKIO](DSKIO.md) restarts it on the
CF-3300, the NMS 8250, the FS-A1WSX, the FS-A1GT and ours, not on the HBD-F1 and the HB-F700P; so does a read through the BDOS ([diskentry_probe.py](https://github.com/andete/zerobas/blob/a7614a634475/evidence/diskentry_probe.py)). The HBD-F1 says
"unchanged" far longer: 180 interrupts after its last read it still did. The DPB it fills is the one
[GETDPB](GETDPB.md) gives for the disk's media byte. The HB-F700P reads again at a call straight after another.

A disk of another format put in: B = $FF and the new format's DPB. The boot sector's own media byte is not looked at.
Under MSX-DOS an error comes back to the caller too: its disk-error handler is not called.

On a machine with one drive, A: and B: are two disks in the same drive. A call for the one the drive does not hold
prints "Insert diskette for drive B:" and "and strike a key when ready", waits for a key typed from then on, and
then reads the disk (B = 0, unknown); the same drive again is silent. Evidence: [phydrv.out](https://github.com/andete/zerobas/blob/57da02e4e87e/evidence/phydrv.out),
[AE_xdrvb.out](https://github.com/andete/zerobas/blob/e8fc197b0be7/evidence/AE_xdrvb.out).

## Errors

| Condition | What happens |
|---|---|
| a drive the machine does not have | carry set, A = 12, B = 1 |
| C is no media byte (below $F8) and the disk would be read | carry set, A = 12, B = 1; nothing read |
| the FAT's first byte is no media byte (an unformatted disk) | carry set, A = 12 ($0A on the HBD-F1, the NMS 8250 and the HB-F700P); the DPB untouched |
| no disk in the drive | carry set, A = 2 (not ready), B = 1; the DPB untouched. The count is not restarted, so the next call tries again |

## Our implementation

`dskchg_body` in [disk/kernel-errtext.asm](../../kernel-errtext.asm). Ours takes the CF-3300's window, 60 interrupts, and
counts it where the CF-3300 does: $F1C0 is set to 60 at every sector command and goes down by one per interrupt. With 0
put there the next call reads the disk, with another value it does not.

## Differences from the reference

- The window follows the CF-3300 (60 interrupts), not the NMS 1200 (49–56): one count cannot be both, and the
  disk ROM follows the CF-3300.
- The working registers when it reads differ (D-DSKCHGREGS).

## Evidence

Raw logs: one hex record per case (the registers after the call and the buffer bytes it touched); the cases are listed in the probe's header comment.
- First call and read: [NMS 1200](https://github.com/andete/zerobas/blob/820331d06e5c/scratchpad/XDENT1_run1.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xdent1.asm)
- The window: 48 and 96 interrupts: [NMS 1200](https://github.com/andete/zerobas/blob/820331d06e5c/scratchpad/XDENT3_run1.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xdent3.asm)
- An empty drive: [NMS 1200](https://github.com/andete/zerobas/blob/820331d06e5c/scratchpad/XDENT5_run1.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xdent5.asm)
- The window on both machines: [CF-3300](https://github.com/andete/zerobas/blob/4946bce463df/scratchpad/XDENT8_cf3300.out), [NMS 1200](https://github.com/andete/zerobas/blob/4946bce463df/scratchpad/XDENT8_run1.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xdent8.asm)
- A swap, other formats, an unformatted disk, an empty drive and a wrong C: [diskentry_probe.py](https://github.com/andete/zerobas/blob/a7614a634475/evidence/diskentry_probe.py), six original machines alike.


**See also:** [DSKIO](DSKIO.md) · [DSKCHG](DSKCHG.md) · [GETDPB](GETDPB.md) · [CHOICE](CHOICE.md) · [DSKFMT](DSKFMT.md) · [MTOFF](MTOFF.md)
