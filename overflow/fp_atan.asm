; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; =============================================================================
; fp_atan -- ATN(x) primitive. Current design: docs/mathpack.md §3; the bare §
; numbers below are docs/archive/spec-basic-mathpack-slice2.md's (§11).
; Two-stage argument reduction (|x|>1 -> 1/x; a>2-sqrt(3) -> the tan-half-angle
; substitution) and one degree-8 minimax polynomial in g=a^2. The fit is an
; own decimal Remez fit (tools/gen_math_coeffs.py), cross-checked against
; Cody & Waite's ATAN structure; the MSX ROM's own coefficients were never
; used (clean-room, §4/§11.3 point 3). Not a bit-exact match of the reference
; polynomial (§1.1).
;
; Accuracy (§11.10, documented bounded deviation): gated against host
; `Decimal` truth, not the reference. Not strictly correctly rounded: the
; 14-digit reduction + Horner + reconstruction chain (~15 fp_* ops)
; accumulates up to ~2 ulp, and correct rounding would need an extended-
; precision layer the resident 14-digit BCD primitives lack. The gate asserts
; |zerobas - truth| <= 2 ulp plus a battery-wide correctly-rounded floor
; (§2/§11.10). Result: 44/61 correctly rounded, worst 2 ulp.
;
; Lives in the overflow ROM's page 1 (overflow/overflow.asm), reached from evmc_atn (basic/expr.asm)
; through OVF_IDX_ATN. Total: no domain error, every path a plain `ret`.
;
; Algorithm (§11.2):
;   0. x = 0 -> fat_zero.
;   1. s := sign(x); a := |x| (atan is odd); s goes back on the result.
;   2. a > 1 -> a := 1/a, MATH_J bit 0 (now a in [0,1]).
;   3. a > BREAK (= 2-sqrt(3) ~= 0.267949) -> a := (a*SQRT3-1)/(a+SQRT3),
;      MATH_J bit 1 (now a <= 0.268, the polynomial's domain).
;   4. r := a * P(a*a), P = ATAN_COEF (fit of atan(a)/a in g).
;   5. bit 1: r := r + PI_6; bit 0: r := PI_2 - r; then s.
; MATH_A holds a, MATH_T the numerator and then g.
; =============================================================================

; --- fat_zero: FAC := ATN or SQR of a zero x, the double the VG-8020 returns -
; for it. DAC and FACTYP still hold the argument as evaluated. A single whose exponent
; byte is 0 keeps its three digit bytes; with the sign bit (exponent byte $80)
; it is 00 10 00 00 00 00 00 00 whatever the digits; every other zero (integer,
; double, any other single) gives 8 zero bytes (SQR never sees the signed one:
; a negative x is its caller's error). Returns A = 0. Clobbers B, H, L.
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

; --- fp_atan: DAC (a double; FACTYP the argument's own type) := its arctangent ------
; Does not set FACTYP or DE: evmc_dispatch does. Clobbers A, B, C, D, E, H, L, ARG.
fp_atan:
                ld      hl,DAC
                ld      a,(hl)
                and     $7F
                jr      z,fat_zero          ; a signed zero is one too
                xor     (hl)
                ld      (MATH_N),a          ; s
                res     7,(hl)
                xor     a
                ld      (MATH_J),a
                ld      hl,K_ONE
                call    ld_arg
                call    fp_cmp
                cp      4
                jr      nz,fat_r1_done      ; a <= 1
                ld      a,1
                ld      (MATH_J),a
                call    dac_to_arg
                call    one_to_dac
                call    fp_div              ; 1/a
fat_r1_done:
                ld      hl,BREAK
                call    ld_arg
                call    fp_cmp              ; DAC is kept
                push    af
                call    dac_to_a
                pop     af
                cp      4
                jr      nz,fat_r2_done      ; a <= BREAK
                ld      hl,MATH_J
                set     1,(hl)
                ld      hl,SQRT3
                call    mul_k
                ld      hl,K_ONE
                call    ld_arg
                call    fp_sub
                call    dac_to_t            ; a*SQRT3 - 1
                call    a_to_dac
                ld      hl,SQRT3
                call    ld_arg
                call    fp_add
                call    dac_to_arg
                call    t_to_dac
                call    fp_div
                call    dac_to_a
fat_r2_done:
                call    dac_sq
                call    dac_to_t            ; g
                ld      hl,ATAN_COEF
                call    fp_poly_horner
                call    a_to_arg
                call    fp_mul              ; r
                ld      hl,MATH_J
                bit     1,(hl)
                jr      z,fat_no_break
                ld      hl,PI_6
                call    ld_arg
                call    fp_add
fat_no_break:
                ld      hl,MATH_J
                bit     0,(hl)
                jr      z,fat_no_recip
                call    dac_to_arg
                ld      hl,PI_2
                call    ld_dac
                call    fp_sub
fat_no_recip:
                ld      a,(MATH_N)          ; r > 0: the sign goes straight on
                ld      hl,DAC
                or      (hl)
                ld      (hl),a
                ret
