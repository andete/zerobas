<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.EOF ($FEA3) — EOF(n)

Answers whether an input file is at its end.

**Called by:** MS-BASIC, for EOF(n), after GETP.

## In / Out

| | In | Out |
|---|---|---|
| HL | the block | — |
| DAC, VALTYP | — | an integer (VALTYP 2): −1 at the end or at a Ctrl-Z, 0 before |

**Returns:** BASIC's return word replaced: the result is a function value.

## Behaviour

The result goes back as a function result, in DAC.

## Errors

A file that is not open for input: 61 Bad file mode ([every statement on every kind of file](https://github.com/andete/zerobas/blob/971cafc59690/probes/basic/answers/filemodes.out)). Microsoft's BASIC calls the hook for a file of any mode; the handler refuses.

EOF reads the next byte. When the disk cannot be read, the disk's own error comes (69, 70), not an answer ([with the disk out of the drive](https://github.com/andete/zerobas/blob/c050964c97f7/evidence/diskout_probe.out)).

## Our implementation

`ms_eof` in [disk/kernel.asm](../../kernel.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [EOF, LOC and LOF in expressions](https://github.com/andete/zerobas/blob/81801632947e/scratchpad/AE_outfam_acc.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
