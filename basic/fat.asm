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
; A `(` behind the name (`FOR A(1)=`) fails the `=` test. Evidence: evidence/forbuild_probe.out.
ex_for:
                call    req_letter
                call    vnk_paren           ; BC = the name, (FACTYP) = its type; an element is a Syntax error at its `(`
                push    hl                  ; the references have a word more here, which counts for Out of memory
                call    ptg_scalar          ; DE = the variable's value, A = its type
                pop     hl
                cp      DEFTBL_STR
                jp      z,err_type
                call    let_val             ; the start, as LET stores it: the references go through LET's code too
                rst     $08
                db      TO_TOKEN
                push    hl
                ld      de,FOR_ROOM
                call    frame_room
                jp      c,out_of_memory     ; it would reach the variables: Out of memory
                pop     hl
                pop     de                  ; the way back: the frame stands in its place
                push    hl
                call    skip_stmt_tail
                ld      (ENDFOR),hl
                ex      (sp),hl             ; [the body]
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

; --- print_comma_zone: pad with spaces to the next 14-column tab zone -------
; From a column on, a new line comes instead: CLMLST on the screen (the last zone that fits; 242 below WIDTH 14), 238 on the printer. A file has
; no limit, whatever the width. Clobbers A, B, C.
; Evidence: probes/basic/answers/comma.out; docs/cursor-vg8020-characterization.md §5.
print_comma_zone:
                call    sink_col            ; A = the sink's column, B = its limit
                jr      nc,pcz_mod          ; a file
                cp      b
                jp      nc,print_crlf
pcz_mod:
                sub     14
                jr      nc,pcz_mod
                neg                         ; spaces to the next zone (1..14)
                ld      b,a
pcz_pad:
                ld      a,' '
                rst     $18                 ; screen, printer or file; preserves BC
                djnz    pcz_pad
                ret

; --- is_lref: Z iff A is a line reference token, $0E (a number) or $0D (a
; pointer); A preserved.
is_lref:
                cp      LINENO_TOKEN
                ret     z
                cp      LINEADDR_TOKEN
                ret

; --- req_operand: a value is required at the cursor -------------------------
; PLAY's strings, PRINT USING's format and values, and SCREEN's arguments ask with it.
;   in:  HL = cursor.
;   out: A = the token, HL on it, so every caller's following `cp ','` reads the
;        same byte and re-sets its own flags. Does not return when the slot is
;        empty: err_missop owns that exit (ERR 24).
; Evidence: tools/ngram_sweep.py.
req_operand:
                dec     hl
                rst     $10
                ret     nz
                jp      err_missop

; DRAW and PLAY's parts here
    IF DEFINED MSX2_BASIC
CIRCLE_PART     defl    2
                include "basic/circle.asm"
CIRCLE_PART     defl    11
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

