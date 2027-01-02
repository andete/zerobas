<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FREN ($17) — rename files

Renames every file matching the name at FCB +1 to the name at FCB +17.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $17.

## In / Out

| | In | Out |
|---|---|---|
| C | $17 | — |
| DE | an [FCB](../overview/fcb.md): the old name at +1..+11, the new name at +17..+27 | kept |
| A | — | 0 renamed · $FF see *Errors* |

The FCB is left as it was.

## Behaviour

Both names may hold `?`. Every file matching the old name is renamed. Where the new name has a `?`, the
file keeps its own character: `X?.TMP` → `Z?.TMP` renames X1.TMP to Z1.TMP and X2.TMP to Z2.TMP.
The new name goes to the disk in capitals, whatever the FCB holds ([measured on six machines](https://github.com/andete/zerobas/blob/f60b1db3395a/probes/basic/answers/fcbnames.out)).

A hidden, system or directory entry is renamed only when the drive byte has bit 7 set; otherwise it stays ([the rule](../overview/fcb.md#hidden-system-and-directory-entries)).

## Errors

| Condition | A | Carry |
|---|---|---|
| no file matches the old name | $FF | set |
| no such drive (either drive byte) | $FF | set |
| the disk is write-protected | [When the disk fails](../overview/fcb.md#when-the-disk-fails) | |
| the new name already exists | $FF | **clear**; both files left as they were (BDOSX7). A hidden or system file, a directory and the volume label count, whatever the drive byte says. With a wildcard the files before it in the directory have their new name, those after it keep the old one ([measured on six machines](https://github.com/andete/zerobas/blob/02db6c303428/evidence/fcbcall_probe.out)) |
| the new name is a device's (`CON`, `NUL.TXT`, or `?UL` for the file `N`) | $FF | **clear**; the file keeps its name ([measured on six machines](https://github.com/andete/zerobas/blob/bc0a05300a65/probes/basic/answers/renamedevice.out)) |

## Our implementation

`fren_wild` in [disk/kernel-wrblk.asm](../../kernel-wrblk.asm). BASIC's NAME calls it too, as the CF-3300's Disk BASIC
calls its FREN ([the kernel calls per statement](https://github.com/andete/zerobas/blob/c7609149464b/evidence/AE_basdup.out)). It goes through the directory once, by entry,
so a renamed file that still matches the old name is not renamed twice.

**Kernel entry:** $4392, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300 (single names) and on the CF-3300 (wildcards); every rule
above holds on ours. The wildcard case is a gated row (DOSL-D5) of `make bdos-acceptance`.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, the FCB, the DTA's first
13 bytes), the reference's line first; the record layout is in the probe's header comment.
- Rename, then the old name is gone: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbfile1.asm)
- Onto a name that exists: [NMS 1200](https://github.com/andete/zerobas/blob/c8a043d86983/scratchpad/XBFILE2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/c8a043d86983/scratchpad/XBFILE2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile2.asm)
- A missing file: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile3.asm)
- Wildcards, against the CF-3300: [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/disk/dosl/d5rendel.asm).

**See also:** [FDEL](FDEL.md) · [The FCB](../overview/fcb.md)
