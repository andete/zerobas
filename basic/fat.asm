; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fat.asm -- FOR (ex_for) and the place where CONT goes on (cont_record).
;
; CLEAN-ROOM: written from the documented behaviour of MSX BASIC and from black-box
; runs of the original machines (basic/PROVENANCE.md); no ROM was disassembled.

; --- ex_for: FOR <variable>=<start> TO <limit> [STEP <step>] ---------------------
; The variable is made before the start is worked out, as LET does. Start, limit and step become the variable's own type here,
; once: a `%` loop cuts them toward zero and raises Overflow for what it cannot hold, a single one rounds them to six digits.
; The frame has them as doubles, so NEXT has nothing to convert. It is built on the stack as the values come, as on the
; references: the text behind the statement and its line, the limit, the step, and the rest when all is well (docs/control-stack.md).
; Whatever stands behind the last value is a Syntax error when the program goes on from there. An expression keeps its end in TEMP2.
; A `(` behind the name (`FOR A(1)=`) fails the `=` test. Evidence: evidence/forbuild_probe.out, probes/basic/answers/foragain.bas.
ex_for:
                call    req_name_p           ; BC = the name, (FACTYP) = its type; an element is a Syntax error at its `(`
                push    hl                  ; the references have a word more here, which counts for Out of memory
                call    ptg_scalar          ; DE = the variable's value, A = its type
                pop     hl
                call    let_val             ; the start, as LET stores it: the references go through LET's code too
                rst     $08
                db      TO_TOKEN
                rst     $28
                jp      z,err_type          ; a string variable has its start value by now
                push    hl
                call    skip_stmt_tail
                ld      (ENDFOR),hl
                ex      de,hl               ; DE = the body
                ld      hl,(SAVSTK)
fo_scan:                                    ; a loop that this same FOR opened before goes, with all loops inside it
                ld      a,(hl)
                cp      FOR_TOKEN
                jr      nz,fo_new           ; a GOSUB, or no frame at all
                ld      bc,FOR_FRAME-2
                add     hl,bc
                ld      a,(hl)
                inc     hl
                ld      b,(hl)
                inc     hl
                sub     e
                jr      nz,fo_scan
                ld      a,b
                sub     d
                jr      nz,fo_scan
                pop     de
                pop     bc
                ld      sp,hl
                ld      (SAVSTK),hl
                push    bc
                push    de
fo_new:
                ld      de,FOR_ROOM
                call    frame_room
                jp      c,out_of_memory     ; it would reach the variables: Out of memory
                ld      hl,(ENDFOR)
                pop     de
                ex      (sp),hl             ; [the body], in the place of the way back
                ex      de,hl
                ld      de,(CURLIN)
                push    de                  ; [its line]
                push    de                  ; (the references keep the loop's type there: `FRE(0)` counts it)
                call    eval
                pop     af                  ; (DE has the value)
                call    for_push            ; [the limit]
                call    set_factyp2         ; no STEP: the integer 1
                ld      a,(hl)
                ld      de,1
                cp      STEP_TOKEN
                call    z,inc_eval
                call    for_push            ; [the step]
                jr      z,for_ends          ; A = 0: `STEP 0` ends never
                rlca
                ld      a,4                 ; a positive step: when the variable is greater
                jr      nc,for_ends
                ld      a,1                 ; a negative one: when it is less
for_ends:
                ld      c,a
                call    for_type
                ld      (FACTYP),a
                ld      b,a
                cp      2
                jr      nz,for_real
                ld      a,6                 ; the rest of an integer loop's 16 bytes
for_pad:
                push    hl
                dec     a
                jr      nz,for_pad
for_real:
                push    bc                  ; [what ends it, the type]
                ld      hl,(TEMP)           ; the variable's value: let_val put it there
                push    hl
                ld      a,FOR_TOKEN
                push    af
                inc     sp
                ld      (SAVSTK),sp
                ld      hl,(TEMP2)
                jp      exec_stmt

; --- err_text: HL = the text of the error, which ends in a 0. In: E and HL as H.ERRP leaves them ---
; H.ERRP gets A = 0, DE = the code and HL = the 0 in front of the list. Its handler may change E and HL: the text printed is
; then number E, from 1, behind the 0 it leaves HL at; a text in RAM is printed as it is. The list is packed (et_put), and the text
; comes back written out in the line buffer, where the disk ROM puts its own. Clobbers A, B, DE.
err_text:
                ld      a,e
                cp      26
                jr      c,et_go
                cp      60
                jr      nc,et_none
                cp      50
                jr      nc,et_files
et_none:
    IF DEFINED MSX2_BASIC
                ld      ix,SUB_ERRTEXT      ; the RAM disk's texts are the sub-ROM's: CF = 1, HL = a copy of one in BUF
                call    $015F               ; EXTROM; else HL and E are kept
                ret     c
    ENDIF
                ld      a,23 + 24
et_files:
                sub     24                  ; 50 follows 25
et_go:
                call    et_find
                bit     7,h
                ret     nz                  ; a handler's own text, in RAM: as it is
                ld      de,BUF+$A6
                push    de
                call    et_put              ; A = 0
                ld      (de),a
                pop     hl
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    16
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    10
                include "basic/mcl.asm"
MCL_PART        defl    42
                include "basic/mcl.asm"
CIRCLE_PART     defl    3
                include "basic/circle.asm"
    ENDIF
; cont_record sits here, at the hole before the $6CF3 pin, so
; the `jr`s that span the hole keep their reach. program.asm holds the copies
; assembled when the pins are off.
; Evidence: tools/pin_plan.py.
cont_record:
                ld      de,(CURLIN)
                ld      a,d
                and     e
                inc     a
                ret     z                   ; a typed line: leave the resume point alone
                ld      (OLDTXT),hl
                ld      (OLDLIN),de
                ret

