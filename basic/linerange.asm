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
; sav_tokens -- SAVE to a disk: file 0 opened with mode $80, then H.BINS writes and closes it (it drops its return word and returns to
; the one under it). D = the device, HL = the text, which H.BINS gets as well.
sav_tokens:
                ld      e,$80
                call    file_open0
                push    hl
                ld      bc,stk_back
                push    bc
                call    H_BINS
                pop     bc                  ; unclaimed: the continuation is still stacked
stk_back:
                ei
                pop     hl
                ret
; (sav_tokens belongs with basic/filestmt.asm; it sits here for room.)

; --- ev_f_con: the number CHRGTR ($4666) has read, for an evaluator that starts at $46E6; the text goes on at CONTXT.
ev_f_con:
                ld      hl,CONTYP
                ld      a,(hl)
                inc     hl
                call    vlf_value
                ld      hl,(CONTXT)
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    40
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    22
                include "basic/mcl.asm"
    ENDIF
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
