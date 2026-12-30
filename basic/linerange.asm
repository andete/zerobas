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
; dac_below: CF := |DAC| < .nn, A = nn packed
dac_below:
                ld      hl,(DAC)            ; L = the lead byte, H = two digits
                ld      b,a
                ld      a,l
                and     $7F
                cp      64
                ret     nz                  ; another scale tells
                ld      a,h
                cp      b
                ret

; --- nr_char: HL to the next character that is not a blank; A = it, a capital. nr_blank: Z = A is a blank.
nr_skip:
                inc     hl
nr_char:
                ld      a,(hl)
                call    nr_blank
                jr      z,nr_skip
                jp      upcase

; --- auto_num: the number of the next line, for AUTO --------------------------
; docs/spec-basic-editverb.md §3.3. AUTFLG becomes the character behind the number: a space, or `*` when
; the line exists. The line is read from column 1 on, so the number is part of it; dispatch_line drops the
; `*`. Clobbers all.
auto_num:
                ld      de,(AUTLIN)
                push    de
                call    list_num
                pop     bc
                call    find_line_bc        ; CF set = that line exists
                ld      a,' '
                jr      nc,an_mark
                ld      a,'*'
an_mark:
                ld      (AUTFLG),a
                rst     $18
                ret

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
