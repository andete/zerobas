; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; linerange.asm -- line numbers behind LIST, LLIST, DELETE, RENUM and AUTO; DELETE; AUTO.
;
; CLEAN-ROOM: original code from docs/listrange-msx1-characterization.md, docs/editverb-msx1-characterization.md and
; evidence/linestore_probe.out. No disassembly.

; --- prg_range: HL on the statement's token; [<first>][-[<last>]] up to the statement's end, anything else is a Syntax error. HL = the first
; line that is not below <first>, BC = <last>, 65535 when it is left out.
prg_range:
                ld      a,(hl)
                ld      de,0
                call    prg_num
                push    de                  ; [first]
                jr      c,prr_one           ; alone it is the last one too
                dec     de
prr_one:
                cp      MINUS_TOKEN
                jr      nz,prr_end
                rst     $10
                ld      de,$FFFF
                call    prg_num
prr_end:
                call    stmt_must_end
                pop     bc
                push    de
                call    find_line_bc
                pop     bc
                ret
; prg_end: HL on the statement's end, or it is a Syntax error.
stmt_must_end:                              ; HL is where the last value ended: Syntax error if the statement goes on
                dec     hl
                rst     $10
                ret     z
                jp      err_syntax
; exc_tape -- exc_hook's for the tape: B = the function, HL = the block, C = the byte to write.
exc_tape:
                ld      a,b
                cp      8
                jp      z,cas_get           ; the next byte
                cp      6
                jp      z,cas_wbyte_c
                cp      14
                jp      z,ext_eof2
                cp      2
                jp      z,ext_close
                jp      err_illegal         ; LOC, LOF, FPOS

; A statement handler: page 1 is always BASIC's when it runs, and ex_on / ex_ff_stmt reach it by `jp`.
; --- STRIG(n) ON | OFF | STOP -----------------------------------------------------
ex_strig_stmt:
                rst     $08
                db      '('
                call    eval_byte_arg
                cp      5                   ; triggers 0..4
                jp      nc,err_illegal       ; STRIG(5..255) -> ERR 5
                add     a,ZTI_STRIG0
                push    af
                rst     $08
                db      ')'
                pop     af
                call    tt_entry_paren      ; HL = the entry, DE = the cursor, A = the state
                jp      trap_state_done     ; set_state, then the rest of the line

; --- DELETE: the last line has to be there, and not in front of the first one: else ERR 5.
ex_delete:
                call    prg_range
                call    lines_to_numbers    ; (also when it is refused, as on the references)
                push    hl                  ; [the first line]
                call    find_line_bc
                jr      nc,prg_illegal
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; what comes behind the last one
                pop     hl
                rst     $20
                jr      nc,prg_illegal
                jp      del_do              ; basic/expr.asm
; prg_step: DE, the step, is behind HL's statement: it may not be 0.
prg_step:
                call    stmt_must_end
                ld      a,d
                or      e
                ret     nz
prg_illegal:
                jp      err_illegal
