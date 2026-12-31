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

; fn_fpos -- FPOS(n), DE = n. Only a cartridge's file has an answer: a built-in device is Illegal function call, and
; a disk's file, a closed one and file 0 are Internal error, after the hook. Evidence: evidence/devcart_probe.py.
fn_fpos:
                add     a,a
                call    H_SAVD
                call    get_byte2
                ld      a,d
                or      e
                call    nz,fch_check        ; 5 / 52
                ld      a,e
                call    ms_blk              ; HL = the block, Z = closed
                jr      z,fps_hook
                ld      c,2                 ; ext_fn asks 18 - C
                call    ext_fn
fps_hook:
                ld      (DAC+2),de          ; the number in DAC, as LOF and LOC have it
                call    set_factyp2
                call    H_FPOS
                ld      a,51                ; Internal error
                jp      raise_error

; --- num_base: the digits behind `&H`, `&O` or `&B`, HL on the `&`. out: as val_read, always an integer.
num_base:
                inc     hl
                call    nr_char             ; blanks may stand before the letter
                inc     hl
                ld      bc,$0410            ; B = the bits of a digit, C = the base
                cp      'H'
                jr      z,nb_go
                ld      bc,$0308
                cp      'O'
                jr      z,nb_go
                ld      bc,$0102
                cp      'B'
                jr      z,nb_go
                ld      a,2
                scf
                ret
nb_go:
                ld      de,0
nb_digit:
                ld      a,(hl)
                call    upcase
                sub     '0'
                jr      c,nb_end
                cp      10
                jr      c,nb_value
                sub     'A'-'0'-10
                cp      10
                jr      c,nb_end
nb_value:
                cp      c
                jr      nc,nb_end
                push    bc
                ex      de,hl
nb_shift:
                add     hl,hl
                jr      c,nb_over
                djnz    nb_shift
                or      l
                ld      l,a
                ex      de,hl
                pop     bc
                inc     hl
                jr      nb_digit
nb_over:
                pop     bc
                ld      a,6
                ret                         ; CF set
nb_end:
                ld      a,2
                ld      (FACTYP),a
                or      a
                ret

; --- num_read: a number without a sign at HL. out: as val_read. Blanks between its characters are passed over, those
; behind it are not. DE = where the point stands: the value is 0.<digits> times 10^DE; B = how many digits, from the
; first that is not 0; C = what was seen:
NRF_POINT       equ     0                   ; a `.`
NRF_INTEGER     equ     1                   ; `%`: bits 1 to 3 are the type's own number, 2, 4 or 8
NRF_SINGLE      equ     2                   ; `!`
NRF_DOUBLE      equ     3                   ; `#` or a D exponent
NRF_EXP         equ     4                   ; an exponent
NRF_MINUS       equ     7                   ; the exponent's sign

; --- gosub_push: a GOSUB frame, for GOSUB and for a trap -----------------------
; As on the references (docs/control-stack.md): [GOSUB token][trap entry:2][CURLIN:2][where to go on:2], 7 bytes right
; under the frame before it, on the machine stack.
;   IN:  HL = where to go on, a `:` or an end byte; CURLIN = the line; DE = the entry of the trap, 0 for GOSUB.
;   OUT: CF set = no room, nothing done. CF clear = pushed, and the stack starts anew under the frame.
;        BC kept. Clobbers A, DE, HL, IX.
gosub_push:
                push    hl
                push    de
                ld      de,GOSUB_ROOM
                call    frame_room
                pop     de
                pop     hl
                ret     c
                pop     ix                  ; the way back
                ld      sp,(SAVSTK)
                push    hl
                ld      hl,(CURLIN)
                push    hl
                push    de
                ld      a,GOSUB_TOKEN
                push    af
                inc     sp
                ld      (SAVSTK),sp         ; (CF is still clear)
                jp      (ix)

; --- cxt: CHRGTR for code outside BASIC, docs/bios/CHRGTR.md. A number in the text is read as a whole, as on the originals: CONSAV := the
; token, CONTYP := the type, CONLO := the value, CONTXT := the text behind it, A = the token and HL = $46E6. The ROM holds two marks there:
; CON_TOKEN gives CONSAV again, and CONX_TOKEN behind it goes on at CONTXT. BASIC's own RST $10 leaves HL on the token in the text.
cxt:
                rst     $10
                push    af
                cp      CON_TOKEN
                jr      z,cxt_con
                cp      CONX_TOKEN
                jr      z,cxt_on
                sub     OCT_TOKEN
                cp      ' '-OCT_TOKEN
                jr      c,cxt_num
                pop     af
                ret
cxt_on:
                pop     af
                ld      hl,(CONTXT)
                dec     hl
                jr      cxt
cxt_num:
                push    de
                push    bc
                ld      a,(hl)
                ld      (CONSAV),a
                push    hl
                inc     hl
                call    tsk_low
                ld      (CONTXT),hl
                pop     de
                or      a
                sbc     hl,de
                dec     hl                  ; the value's bytes: 0 for a digit, else 1, 2, 4 or 8
                ld      b,h
                ld      c,l
                ex      de,hl
                inc     hl
                ld      a,(CONSAV)
                sub     INT_DIGIT_BASE      ; a digit's value; the others write over it
                ld      de,CONLO
                ld      (de),a
                ld      a,c
                or      a
                jr      z,cxt_int
                ldir
                cp      2
                jr      nc,cxt_type
cxt_int:
                xor     a
                ld      (CONLO+1),a
                ld      a,2
cxt_type:
                ld      (CONTYP),a
                pop     bc
                pop     de
                ld      hl,con_marks
cxt_con:
                pop     af
                ld      a,(CONSAV)
                or      a
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    45
                include "basic/mcl.asm"
MCL_PART        defl    44
                include "basic/mcl.asm"
MCL_PART        defl    5
                include "basic/mcl.asm"
SCREEN_PART     defl    5
                include "basic/screenmsx1.asm"
    ELSE
CIRCLE_PART     defl    10
                include "basic/circle.asm"
MCL_PART        defl    38
                include "basic/mcl.asm"
    ENDIF
