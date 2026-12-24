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
                ds      $579C - $, $00
coord_first:
                call    skip_spaces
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
                ld      (GRPACX),bc
                ld      (GYPOS),de
                ld      (GRPACY),de
                ret
; The same without storing it: POINT's.
coord_read:
                call    skip_spaces
                sub     STEP_TOKEN          ; $DC -> relative: A = 0, ZF = 1
                jr      nz,pc_flag
                inc     hl                  ; consume STEP
pc_flag:
                push    af                  ; ZF = STEP, kept across both evals (a
                                            ; raise resets SP, as for the x below)
                call    skip_spaces
                cp      '('
                jp      nz,pl_syntax
                inc     hl
                call    gfx_eval_int16      ; DE = x, ERR 6 if > int16 (HL guarded)
                push    de                  ; save x across the y eval
                call    skip_comma
                jp      nz,pl_syntax
                inc     hl
                call    gfx_eval_int16      ; DE = value; ERR 6 if > int16
                call    close_paren         ; skip, `)` or ERR 2, past it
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
