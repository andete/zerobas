<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The calls with a file control block

Functions 0Fh to 17h, 21h to 24h and 26h to 28h, the way CP/M and MSX-DOS 1 open files. The Program Interface Specification, chapter 3, describes the block. This page has
what it leaves open, as kernel 2.20 does it ([dos2k_fcb_220.out](../../evidence/dos2k_fcb_220.out)).

A block only reaches files in the current directory of its drive. The kernel keeps no list of open blocks: everything it needs is in the block itself, so a program may copy or
drop one at any time.

## The answers

| Entry | A | L | C |
|---|---|---|---|
| `$F37D` | CP/M's code: 0, 1 or FFh | the same | not promised |
| `$F37A`, for MSXDOS2.SYS | the error | CP/M's code | the error |

- After a failed call function 65h gives the real error, also for calls that were made at `$F37D`: D7h for a file that is not there, DBh for a drive that is not. This holds for the other functions
  from CP/M as well, such as 0Eh (select a drive) and 2Bh (set the date). COMMAND2.COM relies on it for `Z:`.
- A block transfer (26h, 27h) gives the number of records in HL at `$F37D`, and in DE at `$F37A`.
- At the end of the file the error of a sequential read is 1, not C7h.

## What each call does

| Call | Not in the specification |
|---|---|
| 0Fh open | a hidden file is found, a system file is not. A space inside a name is left out |
| 10h close | nothing reaches the disk when nothing was written. The entry must still have the block's name, otherwise D7h |
| 14h sequential read | the record count at offset 15 follows one call late when the extent changes |
| 16h create | with an extent other than 0 it opens a file that exists. The new entry is on the disk when the call returns |
| 12h search for the next one | goes on with the last search, whatever block it gets |
| 28h random write with zeros | the space between the old end and the record gets zeros |

A block that was never opened has no volume id, so a read gives disk error F4h, "wrong disk for this file".

Three bugs of 2.20 are not in ours. The first two are of the rename (17h), and 2.31 has them too:

- After a directory was made, a rename right behind it leaves the renamed file empty there.
- A rename of a file that does not exist can rename the file that was made just before it, and answer 0. Ours answers FFh and changes nothing, as MSX-DOS 1 does
  ([dos2fcbmiss.out](../../evidence/dos2fcbmiss.out)).
- When a file was made, and then a search (11h) finds nothing, "search next" (12h) can give the file that was made. Ours answers FFh.

## Our implementation

[fcb.asm](../fcb.asm). A call copies the block, makes a handle's record of it, lets [files.asm](../files.asm) read or write, and puts the results back. Offsets 24 to 31 of the block are ours
to use: the drive, the place of the directory entry, the first cluster and the last one that was used. We never looked at what 2.20 keeps there.
