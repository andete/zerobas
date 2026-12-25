; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; =============================================================================
; mathfn.asm -- SQR ATN EXP LOG ^ SIN COS TAN, on + - * / in main
; =============================================================================
; CLEAN-ROOM: own design. That every function is a short row of + - * / with one way of working out a polynomial, and that SIN, COS and
; TAN use one polynomial, is what the references' calls of their published math-pack entries show (evidence/mathcalls_probe.out).
; The constants are our own fits (tools/gen_math_coeffs.py).
;
; A function is a row of steps of one byte behind `call math_steps`, up to a 0; the code goes on behind that. Each step works on DAC
; and a number: one of the three passing doubles, or a constant below 32 (K_*, math-coeffs.inc):
;   LD x  DAC := x     ST x  x := DAC     ADD SUB MUL DIV x  DAC := DAC op x     POLY n,c  DAC := the polynomial of T with the n
;   coefficients from constant c on, the highest first
; An error in + - * / is raised in main and does not come back here.

M_LD            equ     $20
M_ST            equ     $40
M_ADD           equ     $60
M_SUB           equ     $80
M_MUL           equ     $A0
M_DIV           equ     $C0
M_POLY          equ     $E0
M_T             equ     0                   ; MATH_T, MATH_A, MATH_X
M_A             equ     1
M_X             equ     2

; --- math_wrap: C = the function, its row in ev_optab (basic/str-engine.asm), or EV_MATH_POW for `^` -----
; It turns interrupts on for the whole function: ovf_call enters under DI, and a long `^`
; held it 165 ms, losing frames, keys and TIME. The interrupt's work is the BIOS's own, in
; page 0, so this ROM owning page 1 does not starve it (play-trace-acceptance di_safety).
;
; The scratch (MATH_*, basic/sysvars.inc) lies in the number formatter's buffer and
; behind fp_div's count, which nothing keeps while an expression runs: a function
; inside an FN call or a PRINT USING needs nothing saved.
math_wrap:
                ei
                ld      hl,mw_back
                push    hl
                ld      l,c
                ld      h,0
                add     hl,hl
                ld      de,math_table - 2*EV_MATH_SQR
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                push    de
                ; z80flow: table math_table 9
                ret                         ; to the function; its result is in DAC
mw_back:
                di                          ; DI before ret (trampoline contract)
                ret
math_table:                                 ; in the order of the tokens, and `^`
                dw      fp_sqrt
                dw      fp_rnd
                dw      fp_sin
                dw      fp_log
                dw      fp_exp
                dw      fp_cos
                dw      fp_tan
                dw      fp_atan
                dw      fp_pow

; --- math_steps ------------------------------------------------------------------
math_steps:
                pop     hl
ms_next:
                ld      a,(hl)
                inc     hl
                or      a
                jr      z,mw_jphl
                push    hl
                ld      c,a
                and     $1F
                call    math_const
                ld      a,c
                and     $E0
                cp      M_ST
                jr      z,ms_st
                jr      c,ms_ld
                cp      M_POLY
                jr      z,ms_poly
                push    af
                call    ld_arg
                pop     af
                ld      hl,ms_done
                push    hl
                cp      M_SUB
                jp      c,fp_add
                jp      z,fp_sub
                cp      M_MUL
                jp      z,fp_mul
                jp      fp_div
ms_st:
                ex      de,hl
                ld      hl,DAC
                call    cpy8
                jr      ms_done
ms_poly:
                ld      a,c
                and     $1F
                ld      b,a                 ; the coefficients
                pop     hl
                ld      a,(hl)
                inc     hl
                push    hl
                push    bc
                call    math_const
                call    ld_dac
                pop     bc
                jr      msp_test
msp_loop:
                push    bc
                push    hl
                ld      hl,MATH_T
                call    ld_arg
                call    fp_mul
                pop     hl
                call    ld_arg
                push    hl
                call    fp_add
                pop     hl
                pop     bc
msp_test:
                djnz    msp_loop
                jr      ms_done
ms_ld:
                call    ld_dac
ms_done:
                pop     hl
                jr      ms_next
mw_jphl:        jp      (hl)

; math_const: HL := the address of number A; 0..2 are the passing doubles. Clobbers DE.
math_const:
                ld      l,a
                ld      h,0
                add     hl,hl
                add     hl,hl
                add     hl,hl
                ld      de,MATH_T
                cp      M_X+1
                jr      c,mc_add
                ld      de,MATH_K - 8*(M_X+1)
mc_add:
                add     hl,de
                ret

ld_arg:         ld      de,ARG
                jr      cpy8
ld_dac:         ld      de,DAC
cpy8:                                       ; (DE) := (HL), 8 bytes; HL and DE past them, BC = 0
                ld      bc,8
                ldir
                ret

; --- SQR: Illegal function call below 0. Five steps y := y + (x/y - y)/2 from (x + 1)/2, on x brought to .1..10; the last step adds a small part to y,
; so a square's root is exact ---------------------------------------------------------
fp_sqrt:
                ld      hl,DAC
                ld      a,(hl)
                or      a
                jp      z,fat_zero          ; the zero the reference returns
                jp      m,math_domain
                sub     64
                sra     a                   ; half the scale, down; CF: it was odd
                ld      (MATH_J),a
                ld      a,64
                adc     a,0
                ld      (hl),a
                call    math_steps
                db      M_ST+M_T,M_ADD+K_ONE,M_MUL+K_HALF,M_ST+M_A,0
                ld      b,5
fsq_lp:
                push    bc
                call    math_steps
                db      M_LD+M_T,M_DIV+M_A,M_SUB+M_A,M_MUL+K_HALF,M_ADD+M_A,M_ST+M_A,0
                pop     bc
                djnz    fsq_lp
                ld      a,(MATH_J)
                ld      hl,DAC
                add     a,(hl)
                ld      (hl),a
                ret

; --- SIN, COS, TAN: the angle in turns; a whole number of turns goes, half turns fold what is left to .26 of a turn at most,
; and SIN's polynomial does the rest ----------------------------------------------------
fp_cos:                                     ; SIN(a quarter turn - |x|)
                ld      hl,DAC
                res     7,(hl)
                call    math_steps
                db      M_MUL+K_TURN,M_ST+M_T,M_LD+K_QUARTER,M_SUB+M_T,0
                jr      fsn_turns
fp_sin:
                call    math_steps
                db      M_MUL+K_TURN,0
fsn_turns:
                call    math_steps
                db      M_ST+M_A,0
                call    fp_trunc
                call    math_steps
                db      M_ST+M_T,M_LD+M_A,M_SUB+M_T,0
fsn_fold:
                ld      a,$26
                call    dac_below           ; CF: below .26
                jr      c,fsn_poly
                ld      a,(DAC)
                and     $80
                push    af
                call    math_steps
                db      M_ST+M_T,M_LD+K_HALF,0
                pop     af
                ld      hl,DAC
                or      (hl)
                ld      (hl),a              ; half a turn, with the angle's sign
                call    math_steps
                db      M_SUB+M_T,0
                jr      fsn_fold
fsn_poly:
                call    math_steps
                db      M_ST+M_A,M_MUL+M_A,M_ST+M_T,M_POLY+8,K_SIN,M_MUL+M_A,0
                ld      a,(DAC)
                or      a
                ret     nz
                call    math_steps          ; a zero has the digits of 2 pi, as the reference's
                db      M_LD+K_SIN+7,0
                xor     a
                ld      (DAC),a
                ret
fp_tan:
                call    math_steps
                db      M_ST+M_X,0
                call    fp_cos
                or      a                   ; the lead byte, or the 0 fp_cos leaves
                jp      z,math_overflow
                ld      hl,MATH_X
                call    ld_arg              ; ARG := x, and X := COS(x)
                call    math_steps
                db      M_ST+M_X,0
                ld      hl,ARG
                call    ld_dac
                call    fp_sin
                or      a
                ret     z                   ; SIN 0, COS not: SIN's zero
                call    math_steps
                db      M_DIV+M_X,0
                ret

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

; --- fat_zero: FAC := ATN or SQR of a zero x, the double the VG-8020 returns -
; for it. DAC and FACTYP still hold the argument as evaluated. A single whose exponent
; byte is 0 keeps its three digit bytes; with the sign bit (exponent byte $80)
; it is 00 10 00 00 00 00 00 00 whatever the digits; every other zero (integer,
; double, any other single) gives 8 zero bytes (SQR never sees the signed one:
; a negative x is an error). Returns A = 0. Clobbers B, H, L.
fat_zero:
                ld      a,(FACTYP)
                cp      4
                jr      nz,fatz_clear       ; integer / double: all 8 bytes
                ld      hl,FAC
                ld      a,(hl)
                or      a
                jr      z,fatz_keep         ; exponent byte 0: keep the digits
                cp      $80
                jr      nz,fatz_clear       ; any other zero: all 8 bytes
                ld      (hl),0              ; exponent byte 0, no sign
                inc     hl
                ld      (hl),$10            ; signed: 10 00 00
                inc     hl
                ld      (hl),0
                inc     hl
                ld      (hl),0
                inc     hl
                jr      fatz_rest
fatz_keep:
                ld      hl,FAC+4
fatz_rest:
                ld      b,4                 ; the double's last 4 bytes
                jr      fatz_lp
fatz_clear:
                ld      hl,FAC
                ld      b,8
fatz_lp:
                ld      (hl),0
                inc     hl
                djnz    fatz_lp
                xor     a                   ; A = 0, as fsc_pack_zero leaves it
                ret

; --- ATN: 1/|x| for |x| >= 1, then (a*SQR(3) - 1)/(a + SQR(3)) from .27 on --------------
fp_atan:
                ld      hl,DAC
                ld      a,(hl)
                and     $7F
                jr      z,fat_zero          ; a signed zero is one too
                xor     (hl)
                ld      (MATH_N),a          ; the sign
                res     7,(hl)
                ld      a,(hl)
                cp      65
                push    af                  ; [CF: below 1]
                jr      c,fat_below1
                call    math_steps
                db      M_ST+M_T,M_LD+K_ONE,M_DIV+M_T,0
fat_below1:
                ld      a,$27
                call    dac_below
                push    af                  ; [CF: below .27]
                jr      c,fat_small
                call    math_steps
                db      M_ST+M_T,M_MUL+K_SQR3,M_SUB+K_ONE,M_ST+M_A,M_LD+M_T,M_ADD+K_SQR3,M_ST+M_T,M_LD+M_A,M_DIV+M_T,0
fat_small:
                call    math_steps
                db      M_ST+M_A,M_MUL+M_A,M_ST+M_T,M_POLY+8,K_ATN,M_MUL+M_A,0
                pop     af
                jr      c,fat_no30
                call    math_steps
                db      M_ADD+K_PI6,0
fat_no30:
                pop     af
                jr      c,fat_no90
                call    math_steps
                db      M_ST+M_T,M_LD+K_PI2,M_SUB+M_T,0
fat_no90:
                ld      a,(MATH_N)
                ld      hl,DAC
                or      (hl)
                ld      (hl),a
                ret

; --- LOG: Illegal function call but for x > 0. The digits as .32 .. 3.2, LOG((1 + s)/(1 - s)) of s = (m - 1)/(m + 1), and the scale times LOG(10) ---
fp_log:
                ld      hl,DAC
                ld      a,(hl)
                or      a
                jp      z,math_domain
                jp      m,math_domain
                ld      (hl),65
                inc     hl
                ld      b,a
                ld      a,(hl)
                cp      $32
                ld      a,b
                jr      c,flog_scale
                dec     hl                  ; from 3.2 on: a tenth, one scale up
                dec     (hl)
                inc     a
flog_scale:
                sub     65                  ; the scale, negated, and twice for math_scale
                neg
                push    af
                call    math_steps
                db      M_ST+M_T,M_SUB+K_ONE,M_ST+M_A,M_LD+M_T,M_ADD+K_ONE,M_ST+M_T,M_LD+M_A,M_DIV+M_T,M_ST+M_A
                db      M_MUL+M_A,M_ST+M_T,M_POLY+5,K_LOGP,M_MUL+M_A,M_ST+M_A,M_POLY+5,K_LOGQ,M_ST+M_T,M_LD+M_A,M_DIV+M_T,M_ST+M_A,0
                pop     af
                ld      l,a
                rla
                sbc     a,a
                ld      h,a
                add     hl,hl

; math_scale: DAC := MATH_A - HL * LOG(10)/2. The first of the two parts has 11 digits, so its product with HL is exact.
math_scale:
                ex      de,hl
                ld      hl,MATH_T
                call    dbl_int
                call    math_steps
                db      M_LD+M_T,M_MUL+K_LN1,M_ADD+M_A,M_ST+M_A,M_LD+M_T,M_MUL+K_LN2,M_ADD+M_A,0
                ret

; --- EXP: from 1000 on it is Overflow, from -1000 down 0; the references answer Overflow for EXP(-200) too, where the true
; answer is 0: a difference kept on purpose (docs/mathpack.md §4; evidence/ngram14_probe.py). x less n times LOG(10)/2, n the nearest whole number, gives r; EXP(r) = 1 + 2a/(Q - a), a = r*P of r*r;
; then times SQR(10) for an odd n, and n/2 on the scale ------------------------------------
fp_exp:
                ld      a,(DAC)
                ld      h,a
                and     $7F                 ; 64 + the digits before the point
                cp      68
                jr      c,fexp_go
                add     hl,hl               ; CF = the sign
                jp      nc,math_overflow
                jp      raf_zero_ok
fexp_go:
                call    math_steps
                db      M_ST+M_A,M_MUL+K_EXPN,M_ADD+K_1000,0
                call    flt_to_int16        ; DE = n + 1000: 1000.5 was added
                ld      hl,-1000
                add     hl,de
                push    hl                  ; [n]
                call    math_scale
                call    math_steps
                db      M_ST+M_A,M_MUL+M_A,M_ST+M_T,M_POLY+3,K_EXPP,M_MUL+M_A,M_ST+M_A,M_POLY+3,K_EXPQ,M_SUB+M_A,M_ST+M_T
                db      M_LD+M_A,M_ADD+M_A,M_DIV+M_T,0
                pop     hl
                sra     h
                rr      l
                push    hl                  ; [n/2, down; CF: n was odd]
                jr      c,fexp_odd
                call    math_steps
                db      M_ADD+K_ONE,0
                jr      fexp_scale
fexp_odd:
                call    math_steps
                db      M_MUL+K_SQR10,M_ADD+K_SQR10,0
fexp_scale:
                pop     hl
                ld      a,(DAC)
                ld      e,a
                ld      d,0
                add     hl,de
                bit     7,h
                jp      nz,raf_zero_ok
                ld      a,h
                or      a
                jp      nz,math_overflow
                or      l
                jp      m,math_overflow
                ld      (DAC),a             ; 0, one scale too low: a zero with the digits behind it, as the reference's
                ret

; --- ^: x in DAC, y in ARG, DE = |y| and L = 1 for a negative y; or bit 7 of L: y has a fraction, or is beyond an integer, and x > 0.
; A whole y squares and multiplies from the lowest bit on, as the reference does, and takes 1/x last ---------------------
fp_pow:
                ld      hl,ARG
                ld      de,MATH_X
                call    cpy8
                call    math_steps
                db      M_ST+M_T,M_LD+M_X,0 ; x to T, y in hand
                ld      a,(DAC)
                or      a
                jr      z,fpw_whole         ; y = 0: 1, for x = 0 too
                ld      c,a
                ld      a,(MATH_T)
                or      a
                jr      nz,fpw_whole
                or      c
                jp      p,raf_zero_ok       ; x = 0, y > 0: 0
                ld      a,11
                jp      raise_now           ; Division by zero
fpw_whole:
                call    fp_trunc
                jr      c,fpw_frac
                ld      c,0
                call    domain_convert_core
                jr      c,fpw_frac
                ld      a,d
                ld      (MATH_J),a
                rla
                call    c,neg_de
                ld      (MATH_N),de
                call    math_steps
                db      M_LD+K_ONE,0        ; a real 1: 1D62^1 is 1*x
fpw_lp:
                ld      hl,MATH_N+1
                srl     (hl)
                dec     hl
                rr      (hl)
                jr      nc,fpw_no_mul
                call    math_steps
                db      M_MUL+M_T,0
fpw_no_mul:
                ld      hl,(MATH_N)
                ld      a,h
                or      l
                jr      z,fpw_done
                call    math_steps
                db      M_ST+M_A,M_LD+M_T,M_MUL+M_T,M_ST+M_T,M_LD+M_A,0
                jr      fpw_lp
fpw_done:
                ld      a,(MATH_J)
                rla
                ret     nc
                ld      a,(DAC)             ; y < 0: 1/x
                or      a
                jr      z,math_overflow     ; of an underflowed 0 (.5^-2000)
                call    math_steps
                db      M_ST+M_T,M_LD+K_ONE,M_DIV+M_T,0
                ret
fpw_frac:
                call    math_steps
                db      M_LD+M_T,0
                call    fp_log              ; (-x)^frac: Illegal function call
                call    math_steps
                db      M_MUL+M_X,0
                call    fp_exp
                ld      a,(DAC)
                or      a
                ret     nz
                jp      raf_zero_ok         ; ^'s zero has no digits
math_domain:
                ld      a,5
                jp      raise_now8          ; VALTYP 8, as the references have it
math_overflow:
                ld      a,6
                jp      raise_now
