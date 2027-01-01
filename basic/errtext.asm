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

; isc_slow -- ISCNTC and CKCNTC, and the run loop between two statements, with INTFLG not 0 (iscntc, basic/biosfnk.asm, is the
; front). 3 is CTRL-STOP: the break below. Anything else is STOP: the pause, which another STOP ends, and then A = 4 and INTFLG 0, or
; CTRL-STOP, and then the break. BC, DE, HL kept; interrupts on.
; Evidence: evidence/stopinput_a.out, evidence/brkcont_probe.out.
isc_slow:
                cp      3
                call    nz,stop_pause       ; A = 4 (resumed, INTFLG 0) or 3 (CTRL-STOP)
                cp      3
                ret     nz
                jp      rp_break

ms_blkptr:                                  ; PTRFIL := HL = file A's block; A = its mode, Z = closed
                call    ms_get
                ld      (PTRFIL),hl
                ret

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

; --- str_gc: FRETOP as high as it can be. Clobbers everything but IY. Runs with interrupts on, in page 0.
; BC = the lowest string that has been moved, where it was; DE = the highest one found below that, IX = its descriptor's end.
str_gc:
                ld      hl,(MEMSIZ)
                ld      (FRETOP),hl
                inc     hl
sgc_next:
                ld      b,h
                ld      c,l
                ld      hl,(TEMPPT)
                ld      (ARYTA2),hl
                ld      hl,TEMPPOOL
                ld      de,(STKTOP)
                call    sgc_run
                ld      hl,(ARYTAB)
                ld      (ARYTA2),hl
                ld      hl,(VARTAB)
                call    sgc_vars
                ; the arguments of the FN calls that run
                ld      hl,PRMSTK
sgc_fn:                                     ; HL = a call's block: [the next one:2][its length:2][the formals]
                ld      (TEMP9),hl
                inc     hl
                inc     hl
                ld      a,(hl)
                inc     hl
                inc     hl
                push    hl
                add     a,l
                ld      l,a
                jr      nc,sgc_fnend
                inc     h
sgc_fnend:
                ld      (ARYTA2),hl
                pop     hl
                call    sgc_vars
                ld      hl,(TEMP9)
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                or      h
                jr      nz,sgc_fn
                ld      hl,(ARYTAB)
sgc_array:
                push    de
                ld      de,(STREND)
                rst     $20
                jr      nc,sgc_move
                ld      a,(hl)
                inc     hl
                inc     hl
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                push    hl
                add     hl,de
                ld      (ARYTA2),hl          ; the next array
                pop     hl
                ld      e,(hl)              ; the number of dimensions, 2 bytes each
                ld      d,0
                inc     hl
                add     hl,de
                add     hl,de
                pop     de
                cp      3
                call    z,sgc_run
                ld      hl,(ARYTA2)
                jr      sgc_array
sgc_move:
                pop     de
                ld      hl,(STKTOP)
                rst     $20
                ret     z                   ; none was found: done
                push    de                  ; [the string]
                ld      c,(ix-2)
                ld      b,0
                ex      de,hl
                add     hl,bc
                dec     hl
                ld      de,(FRETOP)
                lddr
                ld      (FRETOP),de
                inc     de
                ld      (ix-1),e
                ld      (ix+0),d
                pop     hl
                jp      sgc_next

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    11
                include "basic/mcl.asm"
MCL_PART        defl    29
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    17
                include "basic/mcl.asm"
MCL_PART        defl    1
                include "basic/mcl.asm"
MCL_PART        defl    34
                include "basic/mcl.asm"
    ENDIF
