<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.NODE ($FEB7) — the device of a name

Answers which device a file name names.

**Called by:** MS-BASIC, after H.PARD, for every statement that names a file; for a name that starts with `*`,
after [H.POSD](H.POSD.md).

## In / Out

| | In | Out |
|---|---|---|
| A | $FF: the name carried no device | the device: 0 for the default drive |

**Returns:** plain.

## Behaviour

For a name without a prefix the disk ROM answers 0, and H.NULO then sees A = 0. For a name with a drive (`B:X`) BASIC does not call
this hook. Under the FS-A1GT's MSX-DOS 2 kernel it is not called for either ([drivehook_probe.py](https://github.com/andete/zerobas/blob/c147dff6c24f/evidence/drivehook_probe.py)).

## Errors

None measured.

## Our implementation

`ms_node` in [disk/kernel-errtext.asm](../../kernel-errtext.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out)


**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
