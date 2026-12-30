<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Console, line editor, processes and environment

## The character functions

01h to 0Bh use the standard handles 0 and 1, so they follow a redirection; 03h and 04h use handle 3, 05h handle 4. Source: [console.asm](../console.asm). All answers
below are kernel 2.20's: [dos2k_console_220.out](../../evidence/dos2k_console_220.out), `python3 probes/dos2/dos2calls.py --console`.

| | |
|---|---|
| Tab | becomes blanks, to the next multiple of 8 of the characters counted since the last CR. ESC sequences count too. WRITE (49h) to CON does the same, with the same count |
| 01h | shows what it reads, of the control characters only BS, TAB, LF and CR |
| 06h | output gives A = 0; as input it takes Ctrl-C and the like as plain characters, as does 07h |
| Ctrl-C, CTRL+STOP | end the program with error 9Eh or 9Fh, in every other character function |
| Ctrl-S, Ctrl-P, Ctrl-N | a pause until the next key; the printer follows; it no longer does |
| "No key" | stays the answer until the next timer interrupt |
| 0Bh | tells about the keyboard, also when the input comes from a file |
| Nothing to read at the redirected input | error 9Bh, with C7h (end of file) as the second code |

## The line editor

Used by 0Ah and by reading CON in ASCII mode ([lineedit.asm](../lineedit.asm)). It sends the same characters as 2.20: every change is drawn with BS, the rest of the line, blanks
and `ESC K`; the cursor's shape with `ESC x4` and `ESC y4`.

| Key | What it does |
|---|---|
| left, right, HOME | move. Right shows the character again |
| INS | typing inserts instead of overwriting, until Return |
| DEL, BS | the character under the cursor, the one before it |
| ESC, Ctrl-U, Ctrl-X | empty the line |
| up, down | an earlier line, a later one |

The lines typed before are kept in 256 bytes. After a line from that list is used unchanged, up gives that line again and down the one behind it. A changed or new line goes to the end.

## Processes

60h (fork) and 61h (join) follow the Function Specification ([process.asm](../process.asm)). A child gets copies of the open handles that are not marked private. Its handles and its mapper
segments end with the join. The environment is one for all.

One difference: ours has 63 places for open files and devices, for all processes together. When the ones that wait hold all of them, a child's OPEN gives DEh. 2.20 still has room.

## Environment

6Bh to 6Dh: names in capitals; an item that is set again becomes the first one of the list. There is room for 4 KB.

When a new value does not fit, the error is DEh and the old value stays. The old value's own room does not count: in a full environment an item cannot be replaced by one of the same length.

## Error texts

66h gives the texts of 2.20 for all 256 codes ([messages.asm](../messages.asm)). For code 0, which is no error, 2.20 leaves 64 meaningless bytes and ours says `User error 0`.
