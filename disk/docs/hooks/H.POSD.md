<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.POSD ($FEBC) — a name that starts with `*`

Lets a disk ROM take a file name that starts with `*`, which MS-BASIC would otherwise refuse.

**Called by:** MS-BASIC's name parse, after H.PARD, when the name's first character is `*`.

## In / Out

| | In | Out |
|---|---|---|
| HL | the name | — |

**Returns:** not to the caller. The cell drops the return word and jumps to $6F1D in MS-BASIC, where the parse goes on
as for any other name: a device's name up to a `:`, or none, and then H.NODE.

## Behaviour

The NMS 1200 writes these 5 bytes into the cell at start-up, and ours writes the same:

| Byte | Instruction |
|---|---|
| `33 33` | `inc sp / inc sp`: drop the return word |
| `C3 1D 6F` | `jp $6F1D` |

The cell holds code, not a CALLF, so every register reaches $6F1D unchanged. The name then goes through H.NODE, and
the statement parses its arguments before the file is opened:

```mermaid
flowchart LR
    A["name starts with *"] --> B["H.POSD"]
    B -- "cell is a ret" --> C["Bad file name"]
    B -- "the NMS 1200's bytes" --> D["$6F1D"] --> E["H.NODE"] --> F["arguments"] --> G["open: Bad file name"]
```

So `BSAVE "*.BIN"` (too few arguments) is Syntax error, and `BSAVE "*.BIN",&HC000,&HC001` is Bad file name, given by
the open.

## Errors

None of its own. A name that still holds `?` or `*` at the open is Bad file name (56) there.

## Our implementation

INIT copies `posd_bytes` (in front of `hook_tab`, [disk/kernel-rdblk.asm](../../kernel-rdblk.asm)) into the cell,
in [disk/kernel-hooks.asm](../../kernel-hooks.asm). zerobas BASIC calls the hook from `ms_fname` and keeps a jump at
$6F1D to the H.NODE call that follows.

## Evidence

[The cell and the BSAVE / BLOAD rows](https://github.com/andete/zerobas/blob/db881ab5f1b9/scratchpad/AE_posd_cell.out)

**See also:** [H.PARD](H.PARD.md) · [H.NODE](H.NODE.md) · [How a hook works](../overview/basic-hooks.md) ·
[File channels](../overview/file-channels.md)
