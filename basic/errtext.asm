; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; errtext.asm -- the texts of the errors, one list, and the walk that finds one.
; The list, its order and the hook are as on the reference machines: a code past the list, 26 to 49 and 60 up, has
; the text of 23. The disk ROM's codes, 60 to 71, print through H.ERRP. Without a disk ROM the MSX2 has texts for six of them.
; CLEAN-ROOM: our own code. The texts were read off the reference's screen (`ERROR n`), the hook's registers
; measured at the hook. Evidence: evidence/errtext_probe.py, docs/msgexact-msx1-characterization.md.

; The words that come back in the texts, by their place in et_words.
EW_ERROR        equ     1
EW_OUTOF        equ     2
EW_WITHOUT      equ     3
EW_VERFLOW      equ     4
EW_ILE          equ     5
EW_TRING        equ     6
EW_UNDEFINED    equ     7
EW_FUNCTION     equ     8
EW_BADFILE      equ     9
EW_FILENOT      equ     10
EW_IRECT        equ     11
EW_UMBER        equ     12
EW_ER           equ     13
EW_T            equ     14
EW_IN           equ     15
EW_AL           equ     16
EW_LE           equ     17
EW_ILLEGAL      equ     18

ex_on_expr:                                 ; ON <expr> GOTO/GOSUB -- the ordinary form
                call    eval_byte_arg       ; ON's selector is a byte 0..255 (>int16: ERR 6,
                                            ; 256..: ERR 5); E = N.
                                            ; ON 0 is a valid no-branch (falls through).
                ld      a,(hl)
                ld      d,a
                cp      GOTO_TOKEN
                jr      z,eon_list
                cp      GOSUB_TOKEN
                jp      nz,err_syntax
; The Nth line of the list is GOTO's or GOSUB's own operand, and that is a statement of its own, for H.GONE too, as on the references. A
; list that is too short, or N = 0 (which counts on from 255), goes on with the next statement; so does one that breaks off before the Nth.
eon_list:                                   ; HL on GOTO or GOSUB, and then on each comma
                dec     e
                jr      z,eon_jump
                rst     $10
                call    is_lref
                call    z,lref_bc           ; an empty place counts too
                call    skip_comma
                ret     nz
                dec     hl
                jr      eon_list
eon_jump:
                ld      a,d
                jp      es_word

; A field takes the next value. [the format][state][cursor][2 words]
pu_field:
                pop     af
                pop     af
                pop     hl
                dec     hl
                rst     $10                 ; Z: the statement ends here
                jr      z,pu_last
                pop     af
                ld      a,c
                ld      c,d
                ld      d,e
                ld      e,a
                push    bc                      ; [the format][what is left, num_fmt's format]
                push    de
                call    eval_any                ; (an integer is in DE)
                pop     bc                      ; the columns and the places
                ex      (sp),hl
                push    hl                      ; [the format][cursor][what is left, num_fmt's format]
                ld      a,l
                or      a
                jr      z,pu_strval             ; a string field: any width
                ld      a,b
                add     a,c
                cp      25
                jp      nc,err_illegal          ; the value is worked out by now. Evidence: probes/basic/answers/usingwide.out
                ld      a,l                     ; num_fmt's format
                call    num_fmt
                call    print_string
                jr      pu_sep
pu_strval:
                call    str_only
                ld      e,b
                ld      hl,(STRPTR)
                ld      b,(hl)
                call    pu_deref_body
                ld      a,e
                or      a
                jr      nz,pu_strlp
                ld      e,b
                or      b
                jr      z,pu_strend
pu_strlp:                                       ; E columns, B characters
                ld      a,b
                or      a
                ld      a,' '
                jr      z,pu_strput
                ld      a,(hl)
                inc     hl
                dec     b
pu_strput:
                rst     $18
                cp      13
                call    z,cr_col
                dec     e
                jr      nz,pu_strlp
pu_strend:
                call    str_release_top
pu_sep:
                pop     bc
                pop     hl
                dec     hl
                rst     $10                 ; Z: the statement ends here
                ld      c,1
                jr      z,pu_state
                inc     c
                cp      ';'
                jr      z,pu_sepok
                cp      ','
                jp      nz,err_syntax
pu_sepok:
                inc     hl
pu_state:
                ld      a,c
                push    af
                push    hl                      ; [the format][state][cursor]
                ld      a,b
                or      a
                jp      nz,pu_resume
pu_end:                                         ; the format's end
                pop     hl
                pop     af
                call    err_ill_0
                push    af
                dec     hl
                rst     $10                 ; Z: the statement ends here
                jp      nz,pu_again
pu_last:                                        ; no value left: [the format][state]
                pop     af
                or      a
                jp      z,req_operand           ; there was none at all
                dec     a
                call    z,print_crlf
                ex      (sp),hl
                call    str_drop                ; the format's temporary goes
                pop     hl
                jp      exp_done

; Z: the statement ends at HL.

pu_next:
                inc     hl
                dec     b
; A = the character at HL, 0 when the format is at its end (B = 0).
pu_char:
                ld      a,b
                or      a
                ret     z
                ld      a,(hl)
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    10
                include "basic/circle.asm"
CIRCLE_PART     defl    11
                include "basic/circle.asm"
MCL_PART        defl    1
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    7
                include "basic/circle.asm"
MCL_PART        defl    18
                include "basic/mcl.asm"
MCL_PART        defl    4
                include "basic/mcl.asm"
    ENDIF
