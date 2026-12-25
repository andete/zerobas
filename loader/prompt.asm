; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; CLEAN-ROOM: own design; see docs/clean-room-policy.md.
;
; loader/prompt.asm -- the routines the small BASIC with a prompt has on top of loader/pieces.asm, in the
; same form (tools/loader_rom.py --prompt).

; --- a line from the keyboard: C-BIOS's line editor reads it ----------------------
; Out: the line at LINEBUF. Carry: CTRL+STOP or CTRL+C ended it, and the cursor is on a new line.
read_line:
                call    BREAKX              ; a CTRL+STOP that ended a program is let go first
                jr      c,read_line
                xor     a
                ld      (INTFLG),a
                call    $00B1               ; INLIN
                ld      a,0
                ld      (TTYPOS),a          ; Enter has started a new line
                ld      a,2                 ; as the full BASIC's
                ret
repl_abort:
                xor     a
                ld      (INTFLG),a
                jp      repl_read
