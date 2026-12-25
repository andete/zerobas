; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; raise.asm -- how the statements in this ROM's page 1 end: with an error, which main raises, or with the program going on.
; CLEAN-ROOM: own code. No disassembly.

ls_pop_exec:                                ; the text from the stack
                pop     hl
ls_exec:                                    ; HL = the text: DE = where main goes on
                ld      de,p0_stmt_ret
                ret
ls_syntax:                                  ; stmt_error, ERR 2
                ld      ix,p0_stmt_error
                jp      p1cb                ; raises; never returns
ls_illegal:                                 ; gb_illegal: ERR 5
                ld      ix,p0_gb_illegal
                jp      p1cb
ls_trsyntax:                                ; trappable ERR 2 (trap_syntax)
                ld      a,2
ls_raise:                                   ; A = the ERR code
                ld      ix,p0_raise_error
                jp      p1cb
