; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; =============================================================================
; Clean-room: own design. The reduction and the polynomial shape are this
; project's own (docs/archive/spec-basic-mathpack-slice2.md); the coefficients come from
; our own decimal minimax fitter, tools/gen_math_coeffs.py -- never the
; reference ROM's constants. Agreement with the reference is a black-box
; characterization result, not a copied one.
; ---------------------------------------------------------------------------
; fp_exp -- EXP(x) primitive. Current design: docs/mathpack.md §4; the bare §
; numbers below are docs/archive/spec-basic-mathpack-slice2.md's (§12.4).
; Table-assisted range reduction: n8 := nearest-int(x*8/ln10) splits x into a
; decade part n (n8>>3) and an eighth-of-a-decade part m (n8&7, 0..7); the
; remainder r = x - n8*(ln10/8) (split hi/lo for exactness) feeds a degree-9
; minimax poly E(r)=(exp(r)-1)/r (own decimal fit, §4/§12.3). The implicit
; leading 1 of exp(r)=1+r*E(r) keeps the reconstruction's error amplification
; to ~1.1x (a direct exp-poly form would cost ~7.5x, §12.3). Table
; T-hat[m]=round14(10^(m/8)) folds the eighth-decade part back in; the final
; *10^n scale is an exact decimal shift (no digit rounding).
;
; Accuracy (§12.1, pre-proven by tools/sim_math_chain.py): worst case 1 ulp,
; 92.0% correctly rounded against host `Decimal` truth (not the reference). The
; gate asserts |zerobas-truth| <= 2 ulp plus a battery-wide exact-count floor.
; Per-input never-worse-than-reference is not asserted (§12.1: the reference is
; 3-45 ulp off truth here).
;
; Lives in the overflow ROM's page 1 (overflow/overflow.asm), reached from evmc_exp (basic/expr.asm)
; through OVF_IDX_EXP, and from fp_pow. Total over |x| < 1000, which its callers see to:
; it leaves DAC correct (0 on underflow) or raises Overflow.
;
; Algorithm (§12.4):
;   1. q := x*EXP_RC (= x*8/ln10); n8 := q to the nearest integer, a half away from 0.
;   2. n8 > 552 -> Overflow; n8 < -552 -> 0. That keeps every step inside the range.
;   3. m := n8 & 7 (MATH_J); n := n8 >> 3 (MATH_N).
;   4. r := x - n8*EXP_C1 - n8*EXP_C2 [- EXP_TCOR[m-1] if m <> 0].
;   5. w := r * E(r), E = EXP_COEF.
;   6. p := T-hat[m] + T-hat[m]*w (T-hat[0] is 1).
;   7. p's decimal exponent += n: exact.
; MATH_A holds x and then the partial difference, MATH_T n8 and then r.
; =============================================================================

; --- fp_exp: DAC (a double, |x| < 1000) := e^x --------------------------------
; Clobbers A, B, C, D, E, H, L, ARG. DE and FACTYP are evmc_dispatch's.
fp_exp:
                call    dac_to_a
                ld      hl,EXP_RC
                call    mul_k               ; q
                ld      hl,K_HALF
                call    ld_arg
                ld      a,(DAC)
                and     $80
                ld      hl,ARG
                or      (hl)
                ld      (hl),a              ; a half, with q's sign
                call    fp_add
                call    flt_to_int16        ; DE = n8, the integer part
                ld      hl,552
                add     hl,de
                bit     7,h
                jp      nz,raf_zero_ok      ; n8 < -552
                ld      bc,-1105
                add     hl,bc
                jp      c,fexp_overflow     ; n8 > 552
                ld      a,e
                and     7
                ld      (MATH_J),a
                ld      l,e
                ld      h,d
                sra     h
                rr      l
                sra     h
                rr      l
                sra     h
                rr      l
                ld      (MATH_N),hl
                ld      hl,MATH_T
                call    dbl_int             ; n8 as a double
                call    t_to_dac
                ld      hl,EXP_C1
                call    fexp_less
                call    dac_to_a
                call    t_to_dac
                ld      hl,EXP_C2
                call    fexp_less
                ld      a,(MATH_J)
                or      a
                jr      z,fexp_no_tcor
                dec     a
                ld      hl,EXP_TCOR
                call    tbl_arg
                call    fp_sub
fexp_no_tcor:
                call    dac_to_t            ; r
                ld      hl,EXP_COEF
                call    fp_poly_horner
                call    t_to_arg
                call    fp_mul              ; w
                ld      a,(MATH_J)
                or      a
                jr      z,fexp_p            ; T-hat[0] = 1
                call    fexp_pow8
                call    fp_mul
fexp_p:
                call    fexp_pow8
                call    fp_add              ; p > 0
                ; A lead byte that comes out 0 (e^x in [1E-65, 1E-64)) is a zero to every
                ; reader, with e^x's digits behind it, as on the VG-8020. Below that all 8
                ; bytes are 0.
                ld      a,(DAC)
                ld      l,a
                ld      h,0
                ld      de,(MATH_N)
                add     hl,de
                bit     7,h
                jp      nz,raf_zero_ok
                ld      a,h
                or      a
                jr      nz,fexp_overflow
                ld      a,l
                or      a
                jp      m,fexp_overflow
                ld      (DAC),a
                ret
; Underflow is silent on purpose: the true answer underflows to 0 and we return
; it, where the references throw `Overflow` in a band only: x in
; (-297.033, -149.668], results in [1E-129, 1E-65) (both edges bracketed to
; <0.02 in x on both references). Outside it they return 0 as we do (results
; >= 1E-64, [1E-65,1E-64), and < 1E-129). Returning 0 throughout is the
; consistent reading, so the references' band is a deliberate deviation
; (docs/archive/spec-basic-mathpack-slice2.md §12.9; docs/spec-basic-ngram14.md §7). The
; band edges are gate rows in probes/basic/basic_probe_math_conv.py. Folding
; underflow into `fexp_overflow` to match the references was tried and reverted.
fexp_overflow:
                ld      a,6
                jp      raise_now

; fexp_less: DAC := MATH_A - DAC * the double at HL.
fexp_less:
                call    mul_k
                call    dac_to_arg
                call    a_to_dac
                jp      fp_sub
; fexp_pow8: ARG := T-hat[MATH_J].
fexp_pow8:
                ld      a,(MATH_J)
                ld      hl,POW8_TBL
                jp      tbl_arg
