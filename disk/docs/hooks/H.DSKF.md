<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.DSKF ($FE12) — DSKF(d)

Answers the free clusters on a drive.

**Called by:** MS-BASIC; a function hook: the argument is already evaluated, in DAC with its type in VALTYP. The handler leaves by the function exit or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The argument is in DAC as BASIC evaluated it, a number of any type, so the handler converts it: `D=2:PRINT DSKF(D)` hands over a double. A fraction is cut off ([numbers of all types](https://github.com/andete/zerobas/blob/971cafc59690/probes/basic/answers/dskf_numbers.bas)).

The answer is an integer: free clusters, which on a 720 KB disk are kilobytes (706 on the empty test disk). Drive 0 is the current drive, 1 is A:.

## Errors

| Situation | Error |
|---|---|
| a drive above 2 | 62 Bad drive name |
| any of these with a file open | the same error; the file stays open ([measured](https://github.com/andete/zerobas/blob/4cd99c9341b0/probes/basic/answers/fileerrors.bas)) |
| drive 2 | the "Insert diskette for drive B:" swap prompt |
| an argument below 0 or above 255 | 5 Illegal function call |
| above 32767; a string | 6 Overflow; 13 Type mismatch |
| a disk that cannot be read (an unformatted one: 69 Disk I/O error) | the disk error, as both references ([unformatted disks](https://github.com/andete/zerobas/blob/e419a0370bc7/evidence/AE_zerodisk.out)) |

## Our implementation

`hk_dskf` in [disk/kernel-errtext.asm](../../kernel-errtext.asm). After the drive checks it counts through the kernel's
[GETALLOC](../bdos/ALLOC.md), as the CF-3300's DSKF enters GETALLOC ([the kernel calls per
statement](https://github.com/andete/zerobas/blob/c7609149464b/evidence/AE_basdup.out)); when the disk cannot be read,
GETALLOC answers 0 and the handler raises the mount's error instead.

## Evidence

[the DSKF page, with its measurements](https://github.com/andete/zerobas/blob/9f6544c8f815/docs/keywords/DSKF.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
