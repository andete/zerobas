<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# File handles on devices

`$F37D` with C = the function. A = the error, 0 for none. A handle is 0 to 62; 63 and up give `$C3`, one that is not open `$C2`. A new handle is always the lowest free one;
with all 63 in use the error is `$C4`.

| Handle | Device at the start |
|---|---|
| 0, 1, 2 | CON: the keyboard and the screen |
| 3 | AUX: no driver, it behaves as NUL |
| 4 | PRN |

## Names

CON, NUL, AUX, PRN and LST (the printer too), in capitals or not. A drive, a `\` in front and anything behind a dot do not matter: `Z:NUL`, `\NUL` and `NUL.TXT` are NUL. A
name with a character that cannot be in one gives `$D9`. Every other name gives `$DB`, as there are no drives yet.

## The calls

| C | Call | On a device |
|---|---|---|
| 43h | OPEN | B = the handle; the open mode has no effect |
| 44h | CREATE | as OPEN; `$C1` when B asks for a directory |
| 45h, 52h | CLOSE, HDELETE | the handle is free again |
| 46h, 53h, 54h | ENSURE, HRENAME, HMOVE | nothing |
| 47h | DUP | B = a second handle on the same device: mode and state are shared |
| 48h | READ | see below; HL = the bytes read |
| 49h | WRITE | HL = the bytes written. In ASCII mode a Ctrl-Z ends it: counted, not written |
| 4Ah | SEEK | DE:HL = the new position, which nothing uses; the end is 0 |
| 4Bh | IOCTL | see below |
| 4Ch | HTEST | B = 0; the handle is not looked at |
| 55h | HATTR | L = `$80` |
| 56h | HFTIME | DE = the time, HL = the date, of the clock |

**READ in ASCII mode.** CON: one line, with CR and LF; what does not fit is given by the next READ. A line that starts with Ctrl-Z is the end of the file. NUL, AUX and PRN:
always the end of the file. The end of the file is error `$C7`, with a `$1A` in the buffer and HL = 0.

**READ in binary mode.** CON: as many keys as asked, without echo. The others: as many `$1A` as asked.

## IOCTL

| A | In | Out |
|---|---|---|
| 0 | | E = the state: bit 7 device, 6 end of file, 5 ASCII mode, 1 screen, 0 keyboard |
| 1 | bit 5 of E: ASCII mode | E = the new state |
| 2 | | E = `$FF`: a character is waiting. After a "no" on CON it stays "no" until the next timer interrupt |
| 3 | | E = `$FF`: it can take a character; PRN asks the printer |
| 4 | | D = lines, E = columns of CON; 0 for the others |
| other | | error `$B8` |

## Our implementation

[handles.asm](../handles.asm), [device.asm](../device.asm), [path.asm](../path.asm) and [clock.asm](../clock.asm). The input line of CON knows backspace; the other editing keys
and Ctrl-C, Ctrl-S and Ctrl-P are not there yet.

Evidence: 293 calls, [dos2k_devices_220.out](../../evidence/dos2k_devices_220.out), compared by `probes/dos2/dos2calls.py --devices --rom`.
