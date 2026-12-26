; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; raise.asm -- how the statements in this ROM's page 1 end: with the program going on. An error is raised by a jump to main's
; low region (err_syntax and the others, basic/island-font.asm).
; CLEAN-ROOM: own code. No disassembly.

ls_pop_exec:                                ; the text from the stack
                pop     hl
ls_exec:                                    ; HL = the text: DE = where main goes on
                ld      de,p0_stmt_ret
                ret
