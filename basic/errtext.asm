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

; Evidence: evidence/uplus_probe.py@75c35e018.
ev_f_neg:
                inc     hl
                call    ev_pw               ; DE = operand (`^` binds tighter
                                            ; than unary minus: -2^2=-4 and
                                            ; 2^-3^2=2^-(3^2) fall out)
                push    hl
                ld      bc,fn_back
                push    bc                  ; HL comes back there
                call    neg_de_hl           ; HL = 0 - operand. P/V is set only for
                                            ; the int16 operand $8000, which is its
                                            ; own negation: 0-(-32768) = +32768 is
                                            ; out of range
                push    af                  ; carry P/V across the FACTYP read --
                                            ; `cp 2` overwrites it with parity
                ex      de,hl
                rst     $28
                jp      z,err_type
                jp      p,evfn_flt
                pop     af
                ret     po                  ; int, no overflow -> DE is the answer
                jp      sng_32768           ; int $8000: the true value is +32768,
                                            ; which fits no int16: a single
                                            ; (measured: docs/fixpoint8000-msx1-sweep.md §4.6)

; --- inp_console: INPUT from the keyboard. HL -> a '"' prompt or the first variable --------
inp_console:
                push    hl
                call    txt_mode            ; INPUT leaves a graphics mode, LINE INPUT does not
                pop     hl
                call    inp_prompt
                push    hl
                call    inp_question
                ex      de,hl               ; DE = the comma in front of the line
                pop     hl
                jr      z,inp_blank
                xor     a
                jp      rdi_start
; inp_more -- the typed line is used up (data_item): `?? ` and another one.
inp_more:
                ld      a,'?'
                rst     $18
                call    inp_question
                jp      nz,di_item
                pop     hl                  ; data_item's return
                pop     hl                  ; the target
                pop     hl                  ; the text cursor
; Nothing but blanks typed: the statement ends, and the variables that are left keep their values.
inp_blank:
                ld      c,COLON
                jp      tok_skip_to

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

; --- ex_next: NEXT [<variable>[,<variable>]...] ----------------------------------
; A loop is found by the address of its variable, so an array element matches none, though
; its subscript is worked out: `NEXT A(99)` is Subscript out of range. A variable that does
; not exist is made, as any other target. The search goes up from SAVSTK, the newest frame,
; as long as the frames are FORs: the innermost GOSUB ends it. The loops inside the one found are closed; if none is, all stay.
; `NEXT B,A` is `NEXT B : NEXT A`; the comma is read only when B's loop has ended.
ex_next:
                jr      nz,nx_item
                call    nx_first            ; no variable: the newest loop
                jr      nx_have
nx_comma:
                dec     hl
                rst     $10
                ld      de,0                ; `NEXT B,`: matches none
                jr      z,nx_find
nx_item:
                call    ptr_named           ; DE = the variable's value
nx_find:                                    ; DE = the variable's value, HL = the cursor
                call    nx_first
nx_scan:
                push    hl
                call    pu_deref_body       ; the address of its variable's value
                rst     $20
                pop     hl
                jr      z,nx_found
                ld      bc,FOR_FRAME
                add     hl,bc
                call    nx_more
                jr      nx_scan

; nx_first: the cursor HL waits in TEMP, as on the references; HL = the newest frame, checked as nx_more does. Keeps BC, DE.
; nx_more: back if a FOR frame is at HL, else NEXT without FOR. Keeps BC, DE, HL.
nx_first:
                ld      (TEMP),hl
                ld      hl,(SAVSTK)
nx_more:
                ld      a,(hl)
                cp      FOR_TOKEN
                ret     z
                ld      a,1
                jp      raise_error

; HL = the frame. Its fields are read in their order.
nx_found:
                ld      (SAVSTK),hl
nx_have:
                ld      (hl),0              ; while the variable is counted on, the frame is no loop: after an Overflow the originals find
                inc     hl                  ; neither it nor what is under it, though it keeps its space
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the variable's value
                inc     hl
                ld      b,(hl)              ; B = what ends the loop
                inc     hl
                ld      a,(hl)              ; A = the type
                inc     hl
                push    bc                  ; [what ends it]
                cp      2
                jr      nz,nx_real
                ld      bc,FOR_INT
                add     hl,bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the step
                inc     hl
                push    hl                  ; [the limit]
                ex      de,hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ex      de,hl
                or      a
                adc     hl,bc
                jp      pe,err_overflow     ; past the integers: nothing is stored
                ex      de,hl
                ld      (hl),d
                dec     hl
                ld      (hl),e
                pop     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the limit
                inc     hl
                push    hl                  ; [the line]
                ex      de,hl
                ld      d,b
                ld      e,c
                call    cmp16_bits
                jr      nx_test
nx_real:
                push    af
                push    de
                call    ld_arg              ; ARG := the step
                pop     de
                pop     af
                push    hl                  ; [the limit]
                push    af
                push    de
                ex      de,hl
                ld      bc,DAC
                call    opd_dbl             ; DAC := the variable
                call    fp_add
                pop     de
                pop     af
                push    af
                push    de
                cp      8
                jr      z,nx_put
                ld      hl,DAC              ; a single: the digits past the sixth are cut off, not rounded, as on the originals
                call    dbl_tail
nx_put:
                pop     de
                pop     bc
                ld      c,b                 ; 4 or 8, its size too
                ld      b,0
                ld      hl,DAC
                ldir
                pop     hl
                call    ld_arg              ; ARG := the limit
                push    hl                  ; [the line]
                call    fp_cmp
nx_test:                                    ; A = 1 / 2 / 4: the variable <, =, > the limit
                pop     hl
                pop     bc
                cp      b
                jr      z,nx_end
                ex      de,hl
                ld      hl,(SAVSTK)
                ld      (hl),FOR_TOKEN
                ex      de,hl
                ld      e,(hl)              ; on with the body
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      (CURLIN),de
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                jp      go_stmt
nx_end:
                ld      de,4                ; the loop is over: its frame goes
                add     hl,de
                ld      (SAVSTK),hl
                ld      hl,(TEMP)
                call    skip_comma
                jp      z,nx_comma
                jp      go_stmt

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    31
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    37
                include "basic/mcl.asm"
MCL_PART        defl    22
                include "basic/mcl.asm"
    ENDIF
