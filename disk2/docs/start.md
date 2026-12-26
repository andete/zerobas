<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The start

The ROM needs a memory mapper of 128 KB or more in the slot that holds page 3. Without it, or when another ROM has already lowered `HIMEM`, it changes nothing.

```mermaid
flowchart TD
    A["ROM scan: INIT ($4002)"] --> B{"HIMEM = $F380 and<br>8 segments or more?"}
    B -- no --> C["return: no DOS 2"]
    B -- yes --> D["HIMEM = $E61A<br>EXTBIO valid (HOKVLD bit 0)<br>H.RUNC = ours"]
    D --> E["the other ROMs' INIT"]
    E --> F["BASIC's first H.RUNC"]
    F --> G["H.RUNC given back<br>page-3 part, jump table and variable table written<br>kernel copied to its segment"]
    G --> H["F37D, EXTBIO, DISKVECT, BREAKVECT, RAMAD0-3 set"]
    H --> I["the former H.RUNC, then BASIC"]
```

The kernel waits for `H.RUNC` because a ROM or the BIOS may still use the highest segments before it: a turbo R copies its ROMs there.

## The ROM

| Bank | Content | Source |
|---|---|---|
| 0 | header, INIT, start; the image of the page-3 part | [rom.asm](../rom.asm), [resident.asm](../resident.asm) |
| 1 | the kernel | [kernel.asm](../kernel.asm) and what it includes |
| 2, 3 | empty | |

A write to `$7FF0` selects the bank in page 1. Bank 0 is there except while bank 1 is copied.

## Segments of the mapper

| Segment | Use |
|---|---|
| 0-3 | the basic 64 KB: pages 3, 2, 1, 0 |
| the highest | the kernel's code, in page 0 during a call |
| the one below | the kernel's data, in page 2 during a call |

On a turbo R the last four segments are left alone, and these two come below them.

## Page 3

| Address | Content |
|---|---|
| `$E900`-`$E97F` | the buffer between the caller's memory and the kernel's |
| `$EA00`-`$EB25` | the kernel's stack |
| `$EB26` | the page-3 part: calls, interrupt, BIOS calls, mapper routines |
| `$EFAA` | the mapper variable table; it ends at `$EFB2` |
| `$EFB4` | the disk transfer area at the start |
| `$F200` | the mapper jump table |

`HIMEM`, the two tables and the transfer area are where kernel 2.20 has them on the same machine
([dos2k_devices_220.out](../../evidence/dos2k_devices_220.out), [dos2k_map_220_zb.out](../../evidence/dos2k_map_220_zb.out)). What lies between is seen by no program.

## During a call

`$F37D` keeps the caller's slots, puts the two kernel segments in pages 0 and 2 and runs the kernel on its own stack. Every BIOS call, every interrupt and every copy from or to
the caller's memory first puts the caller's slots and segments back, so a program's interrupt hook sees its own memory. IX and IY are kept, the alternate registers too.
