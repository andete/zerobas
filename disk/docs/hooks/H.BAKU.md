<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.BAKU — give back a byte read past a CR

INPUT # and LINE INPUT # read a line from a file. A line ends at CR, and a CR may be followed by an LF.
To find out, BASIC reads one byte more. When that byte is not an LF, it belongs to the next line,
and BASIC calls H.BAKU to give it back.

**Called by:** MS-BASIC, while reading INPUT # or LINE INPUT # from a disk file.

## In / Out

| | In | Out |
|---|---|---|
| C | the byte to give back | kept |
| HL | the file block | the cell that now holds the byte |
| BC, DE | — | kept |
| return | to the hook's caller | to MS-BASIC's $6E41 (see below) |

## Behaviour

The disk ROM stores the byte in the file block, at offset +3. The next read of that file
([H.INDS](H.INDS.md)) returns it first, before reading the disk again.

Then the hook does not return to where BASIC called it. It returns to $6E41: 8 bytes further on, past
BASIC's own code for giving a byte back to a device. That code has no case for a disk file; if the hook
returned there, BASIC would stop with "Internal error". The NMS 1200's disk ROM returns to $6E41 whatever
the caller, and so does ours.

```mermaid
sequenceDiagram
    participant B as MS-BASIC (INPUT #)
    participant D as disk ROM
    B->>D: H.INDS: next byte
    D-->>B: CR
    B->>D: H.INDS: next byte
    D-->>B: 'A' (not LF)
    B->>D: H.BAKU, C = 'A'
    Note over D: block +3 := 'A'
    D-->>B: return to $6E41
    B->>D: H.INDS (next INPUT #)
    D-->>B: 'A', from +3
```

## Errors

None. H.BAKU cannot fail.

## Our implementation

`ms_baku` in [disk/kernel-chanout.asm](../../kernel-chanout.asm). It rewrites the hook's return address
on the stack to $6E41.

## Evidence

- [The return to $6E41 on the NMS 1200](https://github.com/andete/zerobas/blob/04052f35fcdf/scratchpad/AE_bakuexit_ref.out)
- [Which MS-BASIC entries the NMS 1200 calls during INPUT #](https://github.com/andete/zerobas/blob/2ace9dc21cf2/scratchpad/AE_nmscalbas_ref.out)

## Not yet measured

Nothing.

**See also:** [H.INDS](H.INDS.md) · [How a hook works](../overview/basic-hooks.md) · [The file block](../overview/file-channels.md)
