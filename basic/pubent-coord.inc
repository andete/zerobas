; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-coord.inc -- "[STEP](x,y)", at MS-BASIC's own addresses: the MSX2's sub-ROM calls both.
; in: HL = the text; out: BC = x, DE = y, -32768..32767, HL past the ')'; the point is in GXPOS/GYPOS and is the last
; point, GRPACX/GRPACY, from here on: an error further on in the statement leaves it there.
;
; Clean-room: own code; what the two do was measured by calling them on nine machines (evidence/mainentry_probe.out).

; $579C: the first point of LINE, CIRCLE, PAINT and PUT SPRITE. An `@` in front is allowed. At a `-` it is the last point,
; and HL stays there.
; --- fn_int: INT(x) -> floor toward -infinity, same FACTYP as x ---
; fp_trunc truncates toward 0; if a fraction was dropped and x was negative, one
; more subtraction of 1 makes it a floor.
fn_int:
                call    num_only
                ret     m                   ; already int: INT(x)=x
                ld      a,(DAC)
                push    af                  ; [the sign]
                call    fix_real            ; CF set iff a fraction was dropped
                pop     bc
                ret     nc
                bit     7,b
                ret     z                   ; positive: truncate == floor already
                ld      a,(FACTYP)          ; negative and a fraction dropped: one less
                push    af
                call    math_steps
                db      M_SUB+K_ONE,0
                pop     af
                ld      (FACTYP),a          ; six digits hold a single's floor: nothing to round
                ret

lg_or:          or      e
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    38
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    17
                include "basic/mcl.asm"
    ENDIF
; cl_red_op -- + - * / ^ or a comparison of numbers is worked out (cl_red_num, basic/expr.asm): DORES := its number, 0 to 5.
; C = the operator's id: 3 to 7, or $10 on for a comparison.
cl_red_op:
                ld      a,c
                sub     PLUS_TOKEN-GT_TOKEN
                cp      5
                jr      c,cro_set
                ld      a,5
cro_set:
                ld      (DORES),a
                jp      cl_red_num
; exc_tape's CLOSE
ext_close:
                ld      a,(hl)
                dec     a
                call    nz,cas_ascii_finish ; a file that was written: Ctrl-Z and the last block
                jp      TAPIOF              ; motor off
; loc_next: parse ONE argument position.
;   out: CF=0 -> A = the argument's byte value (0..255)
;        CF=1 -> the argument was omitted and its comma has been consumed
;   Aborts directly on `Missing operand`, `Type mismatch` and either domain error.
;   HL advances.
;
; It is an ordinary call/ret: every abort resets SP from SAVSTK (raise_error_hl's
; trap arm and fre_abort_low both do), so an error raised from inside a helper
; cannot land back in the caller and error a second time (docs/spec-basic-abort-depth.md
; §4, docs/spec-basic-locarg.md §3.1). `make locarg-acceptance`
; runs every abort class untrapped and reads the whole screen tail to catch that.
loc_next:
                call    req_operand         ; A = (HL); ERR 24 if the argument position is
                                            ; empty (`LOCATE :`, `LOCATE 5,3,:`)
                cp      ','
                ; An argument position is a byte argument (docs/spec-basic-locarg.md §4).
                jp      nz,eval_byte_arg ; A = E = 0..255 and CF = 0, or raises:
                                            ; ERR 13 string, ERR 6 past int16,
                                            ; ERR 5 outside 0..255
                inc     hl                  ; consume the comma
                scf                         ; CF = 1: omitted
                ret
                ds      $579C - $, $00
coord_first:
                dec     hl
                rst     $10
                cp      '@'
                jr      nz,crf_minus
                rst     $10
crf_minus:
                cp      MINUS_TOKEN
                jr      z,crd_last
                ds      $57AB - $, $00      ; (run through)
; $57AB: the point of PSET and PRESET, and LINE's second one.
parse_coord:
                call    coord_read
                jr      crd_store
crd_last:
                ld      bc,(GRPACX)
                ld      de,(GRPACY)
crd_store:
                ld      (GXPOS),bc
                ld      (GYPOS),de
crd_ac:
                ld      (GRPACX),bc
                ld      (GRPACY),de
                ret
; The same without storing it: POINT's.
coord_read:
                                            ; raise resets SP, as for the x below)
                dec     hl
                rst     $10
                cp      STEP_TOKEN
                push    af                  ; Z: STEP, relative
                jr      nz,pc_open
                rst     $10
pc_open:
                rst     $08
                db      '('
                call    eval_int16_checked      ; DE = x, ERR 6 if > int16 (HL guarded)
                push    de
                rst     $08
                db      ','
                call    eval_int16_checked      ; DE = y
                rst     $08
                db      ')'
                pop     bc                  ; BC = x ; DE = y
                pop     af                  ; ZF = STEP (pushed at pc_flag)
                ret     nz                  ; absolute -> done
                ; --- STEP: add the last-referenced point (HL is the cursor, kept) ---
                push    hl
                ld      hl,(GRPACX)
                add     hl,bc
                ld      b,h
                ld      c,l                 ; BC = x + GRPACX
                ld      hl,(GRPACY)
                add     hl,de
                ex      de,hl               ; DE = y + GRPACY
                pop     hl
                ret
; (A raise resets SP, so what is pushed here goes with it.)
