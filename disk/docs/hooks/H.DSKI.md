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

The sector number is taken as 16 bits without a sign, and the track that comes out of it modulo 128. So some numbers past the end of the
disk do read a sector: on a 720 KB disk -1 reads sector 1023, 2880 reads 576. All six machines do this ([diskphys_probe.py](https://github.com/andete/zerobas/blob/05fe06ab2284/evidence/diskphys_probe.py)).

## Errors

The arguments and the closing bracket are read before the drive is looked for: `DSKI$(9)` is error 2, not 62.

| Situation | Error |
|---|---|
| `DSKI$(0)`: no sector | 2 Syntax error |
| a string drive | 13 Type mismatch |
| a drive below 0 or above 255 | 5 Illegal function call |
| drive 3 to 255 | 62 Bad drive name |
| drive 2 | the "Insert diskette for drive B:" swap prompt |
| a drive above 32767, or a sector above 65535 | 6 Overflow |
| no disk | 70 Disk offline |
| a disk without a format, or whose first FAT sector cannot be read (looked at after 60 interrupts without a transfer) | 69 Disk I/O error |
| a sector the disk does not have, or a damaged one | none; past the end the buffer keeps what it held |

## Our implementation

`hk_dski` in [disk/kernel-console.asm](../../kernel-console.asm).

## Differences from the reference

None known. [Six machines](https://github.com/andete/zerobas/blob/main/evidence/dskierr_probe.out) agree.

## Evidence

[the DSKI$ page, with its measurements](https://github.com/andete/zerobas/blob/c7b6cc4a48ad/docs/keywords/DSKI$.md) · [the arguments on three machines](https://github.com/andete/zerobas/blob/18f67abce59c/scratchpad/AE_step2_basic.out)


**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
