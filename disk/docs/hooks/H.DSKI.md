<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.DSKI ($FE17) — DSKI$(d,s)

Reads a sector into the disk system's sector buffer.

**Called by:** MS-BASIC; a function hook, but fired at the DSKI$ token: the handler reads `(d,s)` from the text itself.

## Behaviour

The sector goes into the buffer whose address is the word at $F351; the function's value is the **empty
string**. A program reads the bytes with PEEK, and writes them back with [DSKO$](H.DSKO.md).

## Errors

| Situation | Error |
|---|---|
| `DSKI$(0)`: no sector | 2 Syntax error |
| a string drive | 13 Type mismatch |
| drive 3 or above | 62 Bad drive name |
| drive 2 | the "Insert diskette for drive B:" swap prompt |
| an argument of five or more integer digits | 6 Overflow |
| no disk | 70 Disk offline |
| a sector the disk does not have, or a damaged one | none; past the end the buffer keeps what it held |

## Our implementation

`hk_dski` in [disk/kernel-console.asm](../../kernel-console.asm).

## Differences from the reference

A disk whose first FAT sector cannot be read: the reference raises 69 (Disk I/O error) for every sector of it, ours reads and writes the good ones. [Six machines](https://github.com/andete/zerobas/blob/main/evidence/dskierr_probe.out) agree on the rest.

## Evidence

[the DSKI$ page, with its measurements](https://github.com/andete/zerobas/blob/a9d28d1adcbe/docs/keywords/DSKI$.md) · [the arguments on three machines](https://github.com/andete/zerobas/blob/18f67abce59c/scratchpad/AE_step2_basic.out)

## Not yet measured

- Sector −1 (silent on all three machines: what it reads).

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
