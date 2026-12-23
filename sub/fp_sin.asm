; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; =============================================================================
; Clean-room: own design. The range reduction and both polynomials are this
; project's own (docs/archive/spec-basic-mathpack-slice2.md §14); the coefficients come
; from our own decimal minimax fitter, tools/gen_math_coeffs.py -- never the
; reference ROM's own coefficients. Agreement with the reference is a black-box
; characterization result, not a copied one.
; ---------------------------------------------------------------------------
; fp_sin -- SIN(x)/COS(x)/TAN(x). Current design: docs/mathpack.md §6. Both polynomials are this project's own
; (tools/gen_math_coeffs.py); the range reduction follows the reference as
; measured black-box:
;
;   t   := round14(|x| * INV_TWO_PI)          INV_TWO_PI = round14(1/(2pi))
;   SIN := sin(2pi * frac(t)), x's sign       (SIN odd)
;   COS := sin(2pi * frac(round14(0.25 - t))) (COS even; the 0.25 - t is
;                                              rounded before the fraction)
;   TAN := SIN / COS, and a COS of exactly 0 is Overflow
;
; This fits all 19 measured VG-8020 rows (1E10..1E38, the 5E13/7E13 TAN-Overflow
; edge, both signs, SIN(1000), COS(pi/2)'s -6.2831853071796E-14). The rest is
; the polynomials: within 1.5 units of the 14th digit of sin(2pi * frac(t)),
; the reference's own error bound being 1.86 (docs/keywords/SIN.md).
;
; sn_kernel turns a turns value s into sin(2pi*s): f := frac|s|, n := round(4f),
; d := f - n/4 in turns (exact: no digit of f is lost, so a result near a half or
; whole turn keeps f's last digits as the reference does), |d| <= 1/8. An even
; quadrant takes d*S(d^2), S a polynomial in turns (no rounded angle in radians
; between d and the result); an odd one C(r^2), r := 4d*HALF_PI; quadrants 2 and
; 3 (a negative s adds 2) negate. Both polynomials are own deg-6 decimal fits.
; A |s| >= 1E13 has no fraction digit left -> 0 directly.
; SIN and COS each run it once; TAN runs it twice (x waits on the stack).
;
; Reached from basic/expr.asm (evmc_sin / evmc_cos / evmc_tan) through subrom_call.
; MATH_J holds the quadrant, MATH_N x's sign, MATH_X TAN's x and then its cosine; MATH_A
; and MATH_T are the kernel's.
; =============================================================================

; --- fsc_trig_pack: a result of 0 becomes the trig zero: the zero SIN, COS and TAN
; return when the reduced angle is a whole or half turn. As measured on the VG-8020, it
; is exponent byte 0 (no sign) with 2 pi's 14 digits in the digit bytes: the value is 0 to
; every reader, the bytes are what VARPTR / PEEK and a USR routine see.
fsc_trig_pack:
                ld      a,(DAC)
                or      a
                ret     nz
fsc_trig_zero:
                ld      hl,fsc_zero
                jp      ld_dac
fsc_zero:       db      000h, 062h, 083h, 018h, 053h, 007h, 017h, 096h

; --- tn_turns: DAC (x) := t = |x|*INV_TWO_PI ------------------------------------
; The product is rounded to 14 digits; the later quantisation (SIN 0 from 1E13, COS 0
; from 7E13) is this product losing its fraction digits.
tn_turns:
                ld      hl,DAC
                res     7,(hl)
                ld      hl,INV_TWO_PI
                jp      mul_k

; --- cs_turns: DAC (x) := 0.25 - t ------------------------------------------------
; COS(x) = sin(2pi*(0.25 - t)), the 14-digit difference taken before the
; fraction (that rounding makes COS(1E13) .951 and COS(7E13) 0 on the reference).
cs_turns:
                call    tn_turns
                call    dac_to_arg
                ld      hl,K_QUARTERS
                call    ld_dac
                jp      fp_sub

; --- sn_kernel: DAC (turns s, either sign) := sin(2pi*s) ----------------------------
;   1. quad := 2 if s<0 (sin(-2pi*a) = sin(2pi*a + pi)); a := |s|.
;   2. a >= 1E13: every digit is an integer digit -> 0.
;   3. f := a - int(a).
;   4. q := 4f in [0,4), rounded; n := int(q+0.5) in 0..4; quad := (quad+n)&3.
;   5. d := f - n/4, exact.
;   6. even quad: d*S(d^2); odd: C(r^2), r := 4d*HALF_PI; quad & 2: negate.
sn_kernel:
                ld      hl,DAC
                ld      a,(hl)
                res     7,(hl)
                rlca
                and     1
                add     a,a
                ld      (MATH_J),a
                call    dac_to_a
                ld      a,(DAC)
                cp      65
                jr      c,snk_have_f        ; a < 1: f = a
                cp      64+14
                jp      nc,raf_zero_ok      ; a >= 1E13: an integer
                call    fp_trunc
                call    dac_to_arg
                call    a_to_dac
                call    fp_sub
                call    dac_to_a            ; f
snk_have_f:
                ld      hl,K_FOUR
                call    mul_k               ; q, rounded: it only picks n
                ld      hl,K_HALF
                call    ld_arg
                call    fp_add
                call    flt_to_int16        ; E = n, the integer part
                ld      a,e
                ld      hl,MATH_J
                add     a,(hl)
                and     3
                ld      (hl),a
                ld      a,e
                call    a_to_dac            ; (keeps A)
                or      a
                jr      z,snk_d             ; n = 0: d = f
                dec     a
                ld      hl,K_QUARTERS
                call    tbl_arg
                call    fp_sub
snk_d:
                ; d = f - n/4, the reduced angle in turns, |d| <= 1/8.
                ; sin(2pi*f) = sin(n*pi/2 + 2pi*d): an even quad takes the sine
                ; branch, an odd one the cosine; quad's bit 1 negates.
                ld      a,(MATH_J)
                rra
                jr      c,snk_cos
                ; d is exact, so no rounded 14-digit angle stands between f and
                ; the result (SIN(.01): r and sin(r) in different decades).
                call    dac_to_a
                call    dac_sq
                call    dac_to_t
                ld      hl,SIN_COEF
                call    fp_poly_horner
                call    a_to_arg
                call    fp_mul
                jr      snk_sign
snk_cos:
                ld      hl,K_FOUR
                call    mul_k
                ld      hl,HALF_PI
                call    mul_k               ; r
                call    dac_sq
                call    dac_to_t
                ld      hl,COS_COEF
                call    fp_poly_horner
snk_sign:
                ld      a,(MATH_J)
                and     2
                ret     z
                ld      a,$80
; dac_sign: DAC's sign the other way if A = $80 (A = 0 keeps it). 0 has none.
dac_sign:
                ld      hl,DAC
                inc     (hl)
                dec     (hl)
                ret     z
                xor     (hl)
                ld      (hl),a
                ret

; --- fp_sin / fp_cos / fp_tan: DAC (a double) := the function. SIN is odd: the kernel
; sees |x|, and x's sign goes back on. TAN(x) = SIN(x)/COS(x), each by its own reduction as
; the reference computes them; a COS of exactly 0 is Overflow, as on the VG-8020
; (TAN(1E38): SIN 0, COS 0, ERR 6). Clobber A, B, C, D, E, H, L, ARG.
fp_sin:
                call    sin_x
                jp      fsc_trig_pack
fp_cos:
                call    cs_turns
                call    sn_kernel
                jp      fsc_trig_pack
sin_x:
                ld      a,(DAC)
                and     $80
                ld      (MATH_N),a
                call    tn_turns
                call    sn_kernel
                ld      a,(MATH_N)
                jr      dac_sign
fp_tan:
                call    dac_to_x
                call    cs_turns
                call    sn_kernel           ; COS(x)
                ld      a,(DAC)
                or      a
                jr      z,ftn_ovf
                ld      hl,MATH_X
                call    ld_arg
                call    dac_to_x
                ld      hl,ARG
                call    ld_dac
                call    sin_x
                ld      a,(DAC)
                or      a
                jp      z,fsc_trig_zero     ; SIN 0, COS not: SIN's zero
                ld      hl,MATH_X
                call    ld_arg
                jp      fp_div
ftn_ovf:
                ld      a,6
                jp      raise_now
