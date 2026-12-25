; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; =============================================================================
; fp_log -- LOG(x) (natural logarithm) primitive. Current design:
; docs/mathpack.md §4; the bare § numbers below are
; docs/archive/spec-basic-mathpack-slice2.md's (§12.5). Split plus breakpoint-table
; reduction: x = m*10^e' with m in [1,10) (e'=dexp-1, exact). An 8-way
; ascending breakpoint scan (LOG_BP[1..8]) picks the nearest tabulated
; K-hat[j]=round14(10^(j/8)) so that s=(m-K-hat)/(m+K-hat) is small
; (ln(m/K-hat) = 2*atanh(s)). A degree-5 minimax poly in g=s*s (own decimal
; Remez fit, tools/gen_math_coeffs.py; never the MSX ROM's binary-format
; coefficients, §4/§12.3) gives r = s*Q(g) = ln(m/K-hat). Reconstruction adds
; e'*ln10 (hi/lo split for exactness) and ln(K-hat[j]) (pre-tabulated,
; LNK_TBL, which absorbs K-hat's own rounding). The e'=-1 decade uses ONE
; merged additive (NEGLNK_TBL) instead, because the split path cancels a full
; decade above the result there and would cost up to 10 ulp (§12.3).
;
; Accuracy (§12.1, proven by tools/sim_math_chain.py before this code was
; written): worst case 4 ulp, 87.3% correctly rounded against host `Decimal`
; truth (not against the reference). All the >2-ulp cases are in the j=8 fold
; path (x in [0.866,1)), where den=m'+1 spans 15 digits and d(r)/d(s)=2
; doubles the division's rounding -- the same clean-room extended-precision wall as the
; division deviation (§10.3.1) and the SQR floor (§10.4). A documented bounded
; deviation, not a never-worse-than-reference invariant (§12.1).
;
; Home: the overflow ROM's page 1 (overflow/overflow.asm), reached from evmc_log (basic/expr.asm)
; through OVF_IDX_LOG, and from fp_pow. Total over x > 0, which its callers see to.
;
; Algorithm (§12.5):
;   1. e' := x's exponent - 1 (MATH_N); m := x's digits in [1,10) (MATH_A).
;   2. j := how many of LOG_BP[1..8] m is above (MATH_J). j = 8 folds: m := m/10,
;      e' += 1, j := 0.
;   3. s := (m - K-hat[j]) / (m + K-hat[j]) (MATH_A); K-hat[0] is 1.
;   4. r := s * Q(s*s), Q = LOG_COEF.
;   5. e' = -1: r + NEGLNK_TBL[j]. Else, smallest first: r += e'*LN10_C2,
;      r += LNK_TBL[j-1] (j <> 0), r += e'*LN10_C1. LOG(1) is an exact 0.
; =============================================================================

; --- fp_log: DAC (a double, x > 0) := LOG(x) ------------------------------------
; Clobbers A, B, C, D, E, H, L, ARG. DE and FACTYP are evmc_dispatch's.
fp_log:
                ld      hl,DAC
                ld      a,(hl)
                ld      (hl),65
                sub     65
                ld      (MATH_N),a
                xor     a
                ld      (MATH_J),a
flog_jscan:
                ld      a,(MATH_J)
                cp      8
                jr      z,flog_fold
                ld      hl,LOG_BP
                call    tbl_arg
                call    fp_cmp              ; DAC is kept
                cp      4
                jr      nz,flog_have_j
                ld      hl,MATH_J
                inc     (hl)
                jr      flog_jscan
flog_fold:
                ld      hl,DAC
                dec     (hl)
                ld      hl,MATH_N
                inc     (hl)
                xor     a
                ld      (MATH_J),a
flog_have_j:
                call    dac_to_a            ; m
                call    fexp_pow8
                call    fp_sub
                call    dac_to_t
                call    a_to_dac
                call    fexp_pow8
                call    fp_add
                call    dac_to_arg
                call    t_to_dac
                call    fp_div
                call    dac_to_a            ; s
                call    dac_sq
                call    dac_to_t
                ld      hl,LOG_COEF
                call    fp_poly_horner
                call    a_to_arg
                call    fp_mul              ; r
                ld      a,(MATH_N)
                or      a
                jr      z,flog_no_e1
                inc     a
                jr      nz,flog_e1
                ld      a,(MATH_J)          ; e' = -1
                ld      hl,NEGLNK_TBL
                call    tbl_arg
                jp      fp_add
flog_e1:
                ld      hl,LN10_C2
                call    flog_add_e
flog_no_e1:
                ld      a,(MATH_J)
                or      a
                jr      z,flog_no_j
                dec     a
                ld      hl,LNK_TBL
                call    tbl_arg
                call    fp_add
flog_no_j:
                ld      a,(MATH_N)
                or      a
                ret     z
                ld      hl,LN10_C1
; flog_add_e: DAC := DAC + e' * the double at HL.
flog_add_e:
                push    hl
                call    dac_to_a
                ld      a,(MATH_N)
                ld      e,a
                rla
                sbc     a,a
                ld      d,a
                ld      hl,DAC
                call    dbl_int
                pop     hl
                call    mul_k
                call    a_to_arg
                jp      fp_add
