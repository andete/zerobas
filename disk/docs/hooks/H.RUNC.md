<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.RUNC ($FECB) — the hand-over at boot

Gives the disk ROM the screen once BASIC's cold start is done, so it can print its banner and run AUTOEXEC.BAS.

**Called by:** MS-BASIC, once in the cold start after the cartridge scan, and again whenever a program changes or starts.

## Behaviour

At the cold start, when a cartridge holds a BASIC program (bit 7 of a slot's page 2 in SLTATR), the disk ROM's handler tries
the disk's boot sector, does not ask for the date and returns: BASIC runs that program. Without one the handler:
1. writes `RUN"AUTOEXEC.BAS` at BUF+10 (cut to `RUN` when the file is missing), so BASIC runs it as its first
   line;
2. makes the program empty (TXTTAB−1, (TXTTAB) and (TXTTAB+1) := 0), CURLIN := $FFFF, CNSDFG := $FF;
3. SP := STKTOP;
4. clears the screen (CHR$(12) through OUTDO), calls $7D31 through CALBAS, then prints CR LF and its banner;
5. switches the main BASIC ROM back into page 1 (ENASLT);
6. jumps to $4173 with HL = BUF+9, DE = $000C, BC = $00F3, A = 0.

The run of AUTOEXEC.BAS needs the whole LOAD chain of [file channels](../overview/file-channels.md).

The handler does this once and then puts the hook back to `ret`, so that the later calls do nothing. BASIC makes those at:

| Statement | Calls |
|---|---|
| a typed program line, DELETE, NEW, RUN | one |
| RUN "file" and LOAD "file",R of a tokenised program | one, after the file is closed |
| LOAD "file" of a tokenised program; RUN with a line number; CLEAR; MAXFILES | none |
| LOAD "file" of an ASCII program | one after the open, one for each line stored |
| RUN "file" of an ASCII program | the same, and one after the file is closed |
| MERGE | one for each line stored |

Six machines agree on each: [drivehook_probe.py](https://github.com/andete/zerobas/blob/05fe06ab2284/evidence/drivehook_probe.py).

## Errors

None.

## Our implementation

`hrunc_h` in [disk/kernel-errtext.asm](../../kernel-errtext.asm). It also starts MSX-DOS when the disk holds it.

## Evidence

Measured on the VG-8020, the CF-2000 and the NMS 8250: [the banner](https://github.com/andete/zerobas/blob/52b007d2e17e/scratchpad/AE_banner_target2_ref.out), [the hand-back state](https://github.com/andete/zerobas/blob/52b007d2e17e/scratchpad/AE_banner_handback_ref.out).


**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
