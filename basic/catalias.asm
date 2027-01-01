; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, no disassembly.
; catalias.asm -- small routines of main page 1, reached by `call` only, included from
; basic/main.asm in front of the $6CF3 pin: set_errflg (calls the error hook H.ERRO, then
; stores ERR), brk_release (waits for Ctrl-STOP to be released), scr_mode (the
; MSX1's SCREEN and WIDTH).

; Placed here to fill the pad ahead of the $3297 pin: a self-contained wrapper
; entered only by `call`; basic/float-arith.asm has the other copy in its ELSE arm.
; Evidence: tools/pin_plan.py.
eval_addr:
                call    eval_any            ; a string is refused after H.FRQI, as on the references
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret

et_words:       db      0
                db      " ",EW_ER,"ror",0                       ; ' error'
                db      "Ou",EW_T,"of ",0                       ; 'Out of '
                db      " withou",EW_T,0                        ; ' without '
                db      "v",EW_ER,"flow",0                      ; 'verflow'
                db      "i",EW_LE," ",0                         ; 'ile '
                db      "tr",EW_IN,"g ",0                       ; 'tring '
                db      "Undef",EW_IN,"ed ",0                   ; 'Undefined '
                db      " function",0                           ; ' function'
                db      "Bad f",EW_ILE,"n",0                    ; 'Bad file n'
                db      "F",EW_ILE,"no",EW_T,0                  ; 'File not '
                db      "irect",0                               ; 'irect'
                db      "umb",EW_ER,0                           ; 'umber'
                db      "er",0                                  ; 'er'
                db      "t ",0                                  ; 't '
                db      "in",0                                  ; 'in'
                db      "al",0                                  ; 'al'
                db      "le",0                                  ; 'le'
                db      "Il",EW_LE,"g",EW_AL,0                  ; 'Illegal'

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    5
                include "basic/circle.asm"
MCL_PART        defl    44
                include "basic/mcl.asm"
MCL_PART        defl    5
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    15
                include "basic/mcl.asm"
MCL_PART        defl    26
                include "basic/mcl.asm"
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
