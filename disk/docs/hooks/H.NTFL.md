<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.NTFL ($FE62) — close a file

Closes a file: the last data, the directory entry, the block freed.

**Called by:** MS-BASIC, in CLOSE, after GETP, and when BASIC closes files itself (END, RUN, LOAD).

## In / Out

| | In | Out |
|---|---|---|
| A | the block's mode | 0 |
| HL | the block | — |
| PTRFIL | the block | 0 |
| +0 | — | 0: the block free |

**Returns:** 4 bytes of BASIC's stack dropped.

## Behaviour

An output file gets its closing Ctrl-Z, its partial last record and its directory entry (size, first cluster, date); a random file its entry if it was written since the open. The entry is written by the kernel's [FCLOSE](../bdos/FCLOSE.md), as on the CF-3300, so a file only read, or a device, writes nothing. A file killed or renamed while it was open closes without a
word, as on the CF-3300: FCLOSE finds another name in the entry and writes nothing
([the case](https://github.com/andete/zerobas/blob/a092f799a536/probes/disk/disk_probe_namecase.py)). If writing an output file's last data or entry fails (a full disk, a write-protected
one), the error is raised with the file left open as a **random** file (+0 = 4): PRINT # to it is then Bad file
mode, and the next CLOSE writes only its entry, so it stays on the disk with length 0. The NMS 1200 and the
CF-3300 both do this.

## Errors

The disk's own (Disk full, 66; Disk write protected, 68), as above.

## Our implementation

`ms_ntfl` in [disk/kernel-chanout.asm](../../kernel-chanout.asm). It makes an output block random before the flush,
so a failing flush leaves exactly that; the entry goes through FCLOSE (`bdos_close`), whose name check ignores case:
Disk BASIC's FCB keeps the name as typed.

## Differences

At the end of a BSAVE the mode is 4 on ours, 2 on the references; the file is the same.

## Evidence

[A CLOSE on a full disk](https://github.com/andete/zerobas/blob/b51907e14cfe/scratchpad/AE_fix3_close_after.out) · [The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
