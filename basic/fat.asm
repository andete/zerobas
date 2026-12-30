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

evabs_float:
                ld      a,(FAC)
                and     $7F
                ld      (FAC),a
                ret

; ext_fn -- EOF, LOF, LOC or FPOS of file E (D = 0), C = din_len's op (4, 6, 8; 2 for FPOS). A cartridge's file: its
; answer is the function's value, and this does not return to its caller. Another one: HL = its block; AF, C, DE kept.
ext_fn:
                push    af
                ld      a,e
                call    ms_blk
                call    blk_ext
                jr      c,exf_go
                pop     af
                ret
exf_go:
                pop     af
                pop     af                  ; the caller
                ld      (DAC+2),de
                call    set_factyp2
                ld      a,18
                sub     c                   ; 14, 12, 10
                call    ext_call
                jp      usr_value           ; the value in DAC, by VALTYP

; ms_clsall: MS-BASIC's close-all ($6C1C jumps here): every open file written and closed, then PTRFIL := 0,
; HL kept. A disk ROM calls it through CALBAS: the NMS 1200's BINL, our CALL SYSTEM before MSX-DOS takes over.
; Evidence: evidence/AE_clsall.out (both references: the file closed, its data on the disk).
ms_clsall:
                call    cls_all
                jp      out_nofile          ; PTRFIL := 0, without H.FINP, as on the references

; DRAW and PLAY's parts here
    IF DEFINED MSX2_BASIC
CIRCLE_PART     defl    10
                include "basic/circle.asm"
MCL_PART        defl    22
                include "basic/mcl.asm"
MCL_PART        defl    47
                include "basic/mcl.asm"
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

