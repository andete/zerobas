<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# BUFIN ($0A) — read a line

Reads a line from the keyboard into a buffer, with echo and line editing, until Return.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $0A.

## In / Out

| | In | Out |
|---|---|---|
| C | $0A | — |
| DE | the buffer; byte 0 = the most characters to accept | kept |
| buffer +1 | — | the number of characters typed |
| buffer +2.. | — | the characters, then $0D |

## Behaviour

The characters are echoed as they are typed. Return ends the line: its $0D is stored after the text (not
counted), and it echoes as a carriage return alone, with no line feed.

Under MSX-DOS the editing keys are:

| Key | What happens |
|---|---|
| BS (Ctrl-H) | erases the last character (BS, space, BS on the screen) |
| Ctrl-U, ESC | erase the whole line |
| Ctrl-C | MSX-DOS's break handler (BREAKV) prints `^C` through [$535D](../fixed/535D.md) and ends the program: `A>`, or in a batch file "Terminate batch file (Y/N)?" |
| Ctrl-P / Ctrl-N | printer echo on / off (the flag at $F23B); the key is not stored |
| Ctrl-E, Ctrl-S | stored, and echoed as `^E` / `^S` (Ctrl-S does not pause here) |
| Ctrl-R | nothing |
| Ctrl-X | dropped, and the next key is dropped too |

## Errors

None.

## Our implementation

`conin_line_body` in [disk/runtime.asm](../../runtime.asm); the control keys in `cinl_ctl` and `cinl_echo`,
[disk/kernel-dskfmt.asm](../../kernel-dskfmt.asm). They act under MSX-DOS only, not for BASIC's calls through
$F37D.

**Kernel entry:** $50E0, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300 (the buffer and echo) and on the CF-3300 (each editing key). Gated:
`make bdos-acceptance` (BUFINX, BDOSXK), `make bufinctl-acceptance` (11 keys), `make dosctl-acceptance`
(Ctrl-C and Ctrl-P at the `A>` prompt).

Raw logs: one hex record per call (A, F, HL, the key buffer pointers, the cursor), the reference's line first; the cases are listed in the probe's header comment.
- "HI" + Return: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbcon1.asm)
- Started at another column: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XBCON3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbcon3.asm)
- [Each editing key on the CF-3300](https://github.com/andete/zerobas/blob/a89a93d15194/scratchpad/AE_bufinctl_keys.out): `AB`, the key, `CD`, and the line read after.
- [Each key on both machines](https://github.com/andete/zerobas/blob/4c723b2d7ba6/scratchpad/AE_bufctl_probe1.out).

## Not yet measured

- A full buffer; a maximum of 0 or 255.
- Why Ctrl-X also drops the next key.

**See also:** [CONIN](CONIN.md) · [DIRIN](DIRIN.md) · [INNOE](INNOE.md) · [DIRIO](DIRIO.md) · [BUFIN](BUFIN.md) · [CONST](CONST.md)
