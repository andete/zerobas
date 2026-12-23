; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; =============================================================================
; mathwrap.asm -- the entries of the nine math functions
; =============================================================================
; CLEAN-ROOM: own design.
; SQR ATN EXP LOG ^ SIN COS TAN RND are entered from the sub page-1 table through
; math_wrap, which turns interrupts on for the whole function: subrom_call enters under
; DI, and a long `^` held it 165 ms, losing frames, keys and TIME (the program ladder's
; L1_loan). The interrupt's work (music, traps, keyboard) is the BIOS's own, in page 0, so
; this tenant owning page 1 does not starve it (play-trace-acceptance di_safety).
;
; Their scratch (MATH_*, basic/sysvars.inc) lies in the number formatter's buffer and
; behind fp_div's remainder, which nothing keeps while an expression runs: a function
; inside an FN call or a PRINT USING needs nothing saved.
; -----------------------------------------------------------------------------
mw_sqrt:        ld      ix,fp_sqrt          ; IX is free: CALSLT entered with IX =
                jr      math_wrap           ; this table entry, and every resident
mw_atan:        ld      ix,fp_atan          ; caller saves its own IX across
                jr      math_wrap           ; subrom_call
mw_exp:         ld      ix,fp_exp
                jr      math_wrap
mw_log:         ld      ix,fp_log
                jr      math_wrap
mw_pow:         ld      ix,fp_pow
                jr      math_wrap
mw_sin:         ld      ix,fp_sin
                jr      math_wrap
mw_cos:         ld      ix,fp_cos
                jr      math_wrap
mw_tan:         ld      ix,fp_tan
                jr      math_wrap
mw_rnd:         ld      ix,fp_rnd
math_wrap:
                ei                          ; the BIOS's interrupt runs in page 0
                call    mw_jpix             ; DE / HL are ^'s n and j; the result in DAC
                di                          ; DI before ret (trampoline contract)
                ret
mw_jpix:        jp      (ix)

; --- the doubles the functions move around ------------------------------------
; Each entry copies 8 bytes; HL ends behind the source, BC = 0, A is kept.
; ld_dac / ld_arg: HL -> the double. tbl_arg: ARG := entry A (0..) of the table at HL.
; mul_k: DAC := DAC * the double at HL. dac_sq: DAC := DAC * DAC.
dac_sq:
                call    dac_to_arg
                jp      fp_mul
mul_k:
                call    ld_arg
                jp      fp_mul
tbl_arg:
                add     a,a
                add     a,a
                add     a,a
                ld      e,a
                ld      d,0
                add     hl,de
                jr      ld_arg
t_to_arg:       ld      hl,MATH_T
                jr      ld_arg
a_to_arg:       ld      hl,MATH_A
                jr      ld_arg
dac_to_arg:     ld      hl,DAC
ld_arg:         ld      de,ARG
                jr      cpy8
dac_to_t:       ld      de,MATH_T
                jr      dac_cpy
dac_to_a:       ld      de,MATH_A
                jr      dac_cpy
dac_to_x:       ld      de,MATH_X
dac_cpy:        ld      hl,DAC
                jr      cpy8
t_to_dac:       ld      hl,MATH_T
                jr      ld_dac
a_to_dac:       ld      hl,MATH_A
                jr      ld_dac
one_to_dac:     ld      hl,K_ONE
ld_dac:         ld      de,DAC
cpy8:
                ld      bc,8
                ldir
                ret
; Quarters: SIN takes them by number, and .5 and 1 are everybody's.
K_QUARTERS:     db      $40,$25,0,0,0,0,0,0
K_HALF:         db      $40,$50,0,0,0,0,0,0
                db      $40,$75,0,0,0,0,0,0
K_ONE:          db      $41,$10,0,0,0,0,0,0
K_FOUR:         db      $41,$40,0,0,0,0,0,0

; --- fp_poly_horner: DAC := c[n-1]*g^(n-1) + .. + c[0], g in MATH_T. HL -> the table: n,
; then the n doubles, the highest power first. Every step rounds to 14 digits.
; Clobbers A, BC, DE, HL, ARG.
fp_poly_horner:
                ld      b,(hl)
                inc     hl
                push    bc
                call    ld_dac
                pop     bc
fph_loop:
                dec     b
                ret     z
                push    bc
                push    hl
                call    t_to_arg
                call    fp_mul
                pop     hl
                call    ld_arg
                push    hl
                call    fp_add
                pop     hl
                pop     bc
                jr      fph_loop
