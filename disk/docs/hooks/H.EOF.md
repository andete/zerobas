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
| DAC, VALTYP | — | an integer (VALTYP 2): −1 at the end, 0 before |

**Returns:** BASIC's return word replaced: the result is a function value.

## Behaviour

The result goes back as a function result, in DAC.

## Errors

None measured.

## Our implementation

`ms_eof` in [disk/kernel.asm](../../kernel.asm).

## Evidence

[The hook sequence](../../../scratchpad/AE_chanall_ref.out) · [the returns](../../../scratchpad/AE_chanret_ref.out) · [EOF, LOC and LOF in expressions](../../../scratchpad/AE_outfam_acc.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
