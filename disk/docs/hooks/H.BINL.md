<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.BINL ($FE76) — LOAD a tokenised program

Loads a tokenised program from the file NULO opened.

**Called by:** MS-BASIC, for LOAD of a file NULO marked tokenised (+7 = $80).

## In / Out

| | In | Out |
|---|---|---|
| PTRFIL | the block | — |
| FILNAM+0 ($F866) | $00 for LOAD, $FF for LOAD ,R | — |

## Behaviour

The handler loads the program at TXTTAB and sets VARTAB to its end. Then:

- **LOAD:** it does not return. It closes the file itself and ends in direct mode with "Ok". Every open file is
  closed and the variables cleared, as CLEAR does.
- **LOAD ,R:** on the NMS 1200 it returns with 2 bytes of BASIC's stack dropped (A = $FF, HL = VARTAB − 1);
  BASIC closes the file, fires H.RUNC and runs the program, keeping other open files open.

## Errors

A tokenised file with BINL unclaimed is "Bad file name".

## Our implementation

`ms_binl` in [disk/kernel-hooks.asm](../../kernel-hooks.asm). As the CF-3300's Disk BASIC, it reads the program
past the $FF marker with ONE call of the kernel's [RDBLK](../bdos/RDBLK.md), straight into TXTTAB; RDBLK reads its
whole sectors in place, several to a DSKIO call ([the kernel calls of LOAD and
BLOAD](https://github.com/andete/zerobas/blob/5379f3899cd6/evidence/AE_loadregs.out); [the times](https://github.com/andete/zerobas/blob/5379f3899cd6/evidence/AE_loadspeed.out)). It ends both forms by having
BASIC run a one-statement direct line: `:CLEAR` for LOAD, `:RUN` for LOAD ,R.

## Differences from the reference

For LOAD ,R ours goes through RUN, which closes the other open files; the NMS 1200 keeps them open. The word the
reference returns through is not one BASIC pushed, and no word of BASIC's stack runs the program, so ours cannot
copy that path.

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [BINL](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_binl_ref.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
