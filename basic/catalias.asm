; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, no disassembly.
; catalias.asm -- small routines of main page 1, reached by `call` only, included from
; basic/main.asm in front of the $6CF3 pin: set_errflg (calls the error hook H.ERRO, then
; stores ERR), brk_release (waits for Ctrl-STOP to be released), scr_mode (the
; MSX1's SCREEN and WIDTH).

; inp_prompt -- the optional prompt literal and its `;`. Out: HL behind them.
; The separator is checked BEFORE the prompt is shown: a `,` after the literal is a Syntax error, with nothing
; printed first.
; Evidence: evidence/inputcomma_measure.out.
inp_prompt:
                dec     hl
                rst     $10
                cp      '"'
                ret     nz
                call    str_eval_lit
                dec     hl
                rst     $10
                rst     $08
                db      ';'                 ; an unterminated literal has none either
                push    hl
                call    print_strval
                pop     hl
                ret

; dl_crunch -- the line in LINEBUF becomes the direct one, crunched in TOKBUF.
dl_crunch:
                call    curlin_direct
                ld      hl,LINEBUF
                ld      de,0                ; H.CRUN's line number
                jp      tokenise

; --- new_prog: clear the stored program (NEW) --------------------------------
; Empty program = a $0000 link word at the text base. Clobbers A, HL.
; (new_prog's body is in basic/files.asm.) NEW is the only thing that clears TRON;
; the tail `jp vars_reset` rebases both the scalar region (ARYTAB = VARTAB) and the
; array area's "no arrays" sentinel (docs/concepts/variables.md;
; docs/spec-basic-arrays-slice4b-scalar-reloc.md §3b).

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
                ret     nz
                call    lref_bc
                call    skip_comma
                ret     nz
                dec     hl
                jr      eon_list
eon_jump:
                ld      a,d
                jp      es_word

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

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    7
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    11
                include "basic/circle.asm"
    ENDIF
; brk_release -- return once Ctrl-STOP is up, the whole hold consumed: BREAKX marks the
; press seen, and a key auto-repeat that latched INTFLG while the key was held is
; dropped (the VG-8020 runs a handler entered under a long hold to its end). Changes AF.
brk_release:
                call    BREAKX
                jr      c,brk_release
                ; BREAKX goes false as soon as CTRL is up, so also wait until STOP itself is up:
                ; a STOP still held would latch a repeat after the INTFLG drop below.
                ; Evidence: evidence/tapleadn_phold1.out.
                ld      a,7
                call    SNSMAT              ; row 7: bit 4 = STOP, 0 = down
                and     $10
                jr      z,brk_release
                xor     a
                ld      (INTFLG),a
                ret
; ---------------------------------------------------------------------------------------
; scr_mode: SCREEN and WIDTH: the screen mode A. The sprites' size stays, in RG1SAV. CLMLST := 14 less than the last multiple of 14
; in LINLEN; -14 below 14 columns. Evidence: evidence/scrstmt2_probe.out; the VG-8020 too.
    IF NOT DEFINED MSX2_BASIC
scr_mode:
                call    CHGMOD
scr_zones:
                ld      a,(LINLEN)
                ld      b,a
scl_zone:
                sub     14
                jr      nc,scl_zone
                cpl
                add     a,b
                sub     27
                ld      (CLMLST),a
                ret
    ENDIF                                   ; (the MSX2's sub-ROM sets it)
