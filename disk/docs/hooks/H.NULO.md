<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.NULO ($FE5D) — open a file block

Opens the file on the disk and fills BASIC's file block for it.

**Called by:** MS-BASIC, in every OPEN, LOAD and SAVE, after the verb's hook.

## In / Out

| | In | Out |
|---|---|---|
| A | the device: 0 the default drive, 1 `A:`, 2 `B:` ([drivehook_probe.py](https://github.com/andete/zerobas/blob/80593977b3de/evidence/drivehook_probe.py)) | — |
| CF | set for a drive, clear for every other device | — |
| E | the mode (1, 2, 4, 8, or $80 for a tokenised SAVE) | — |
| HL | a free file block | restored by BASIC |
| FILNAM ($F866) | the name BASIC parsed, 8.3 in 11 bytes | — |
| PTRFIL | — | the block |

**Returns:** 4 bytes of BASIC's stack dropped.

## Behaviour

BASIC calls it for every device. One that is no drive (`A` = `$FC` to `$FF`, or a cartridge's) goes back with a plain return, with `DE` and `HL` as they
were, and BASIC opens it itself.

Mode 1 serves OPEN FOR INPUT, LOAD and MERGE; mode 2 OPEN FOR OUTPUT and SAVE ,A; $80 a tokenised SAVE. Modes
2 and $80 make the file, or truncate one that exists. The handler fills the [file block](../overview/file-channels.md#the-file-block). For an input file the first
data byte is already read ahead into +3 ($FF for a tokenised file, its identifier byte), and +7 is $80 for a
tokenised file.

For **append** the handler looks for the first Ctrl-Z (`$1A`), from the start of the file, and the next byte overwrites it. What stands
behind it stays on the disk. Without a Ctrl-Z the file goes on at its end; but a file of whole 256-byte records goes on at the start
of its last record, so that one is overwritten. In the block +0 is 2 (output), +3 `$1A` (found or not) and +6 the place in the record
(18 files on six machines: [append_probe.py](https://github.com/andete/zerobas/blob/80593977b3de/evidence/append_probe.py)).

For a LOAD the exit also has B = the byte read ahead and DE = the file's length.

A device name opens the device, not a file: `OPEN "CON" FOR OUTPUT` prints what PRINT # sends, `OPEN "NUL"` takes
it, and NUL opened for input is at its end at once (`EOF(1)` = -1). `CON.TXT` is CON too. Nothing reaches the
disk. Both references do this ([the device names](../overview/devices.md)).

## Errors

The open's errors (a missing file opened for input: "File not found", 53), raised through ERROR. A name with
`?` or `*` is Bad file name (56) in every mode: BASIC's parse leaves both in FILNAM, and the open refuses them. So
it does a character that is not allowed in a name (`A+B`) and a blank before another character (`A B`). Ours frees the
block first, as the references do.

## Our implementation

`ms_nulo` in [disk/kernel-chanout.asm](../../kernel-chanout.asm). It opens the channel's FCB through the kernel, as the
CF-3300's Disk BASIC does: [FMAKE](../bdos/FMAKE.md) for output, SAVE and a new random file,
[FOPEN](../bdos/FOPEN.md) for input, append and an existing random file; then the record size is 1. A device name is
answered by those calls without the disk. A failed open frees the block again and raises the error.

## Evidence

[Wildcard names](https://github.com/andete/zerobas/blob/3f50cef97800/scratchpad/AE_fix3_wild_after.out) · [The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [append](https://github.com/andete/zerobas/blob/81801632947e/scratchpad/AE_append_ref.out) · [device names](https://github.com/andete/zerobas/blob/2eb09f666b9f/evidence/AE_opendev.out) · [the kernel calls the CF-3300's Disk BASIC makes](https://github.com/andete/zerobas/blob/cbcbd13f1025/evidence/AE_basbdos.out)


**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
