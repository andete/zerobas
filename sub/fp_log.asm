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
; Home: the sub-ROM page-1 island (sub/sub.asm), dispatched from evmc_log
; (basic/expr.asm) via subrom_call/SUBROM_ENTRY_BASE_P1+SUBROM_IDX_LOG.
; Reuses fp_sqrt.asm's record copy (fat_copy18 and the cpy_* entries),
; fp_atan.asm's fp_poly_horner and fp_exp.asm's fexp_tbl18addr directly (same
; assembly unit: sub/sub.asm includes fp_atan.asm then fp_exp.asm before this
; file). Uses the same resident-ABI subset as fp_sqrt/fp_atan/fp_exp (§12.8).
;
; Total over the domain x>0 that evmc_log's sign-or-zero check guarantees
; (§12.6): every path ends in a plain `ret`. Compute-only: leaves FAC correct,
; never touches FACTYP/DE (evmc_log's job).
;
; Algorithm (§12.5):
;   1. Split: e' := dexp-1 -> MATH_N. MATH_A := x with dexp forced to 1, so
;      its digit array reads as a mantissa m in [1,10).
;   2. j-scan: j := #{k in 1..8 : m > LOG_BP[k]}, an ascending fp_cmp loop
;      with early exit on the first not-greater (A==4 <=> greater, the
;      fp_atan `cp 4` idiom). The loop counter/pointer live in HORNER_CNT/
;      HORNER_PTR. j==8 (m above every breakpoint) folds: m's dexp := 0
;      (m/10, exact, only the dexp field changes), e' += 1, j := 0. Final j
;      is stored in MATH_J.
;   3. s := (m - K-hat[j]) / (m + K-hat[j]) -> MATH_A (m retired). K-hat[j]
;      = POW8_TBL[j] (0-based; POW8_TBL[0] is exactly 1.0, so j==0 needs no
;      special case).
;   4. g := s*s -> HORNER_G; Q := fp_poly_horner(g, LOG_COEF); r := s*Q
;      (s re-read from MATH_A, replaced there by r).
;   5. Reconstruct in ascending magnitude:
;        e'==-1  -> FAC := r + NEGLNK_TBL[j] (one scale-matched add), ret.
;        else: if e'<>0: e'fp := widen(|e'|)+sign -> MATH_T;
;              r += e'fp*LN10_C2. If j<>0: r += LNK_TBL[j-1]. If e'<>0:
;              r += e'fp*LN10_C1 (last, so the largest addend rounds at the
;              true result scale). FAC := r, ret.
;      LOG(1): j=0, num=m-1=0 -> s=0 -> r=0, and e'=0, j=0 skip every add, so
;      FAC stays the exact 0 that step 4's fp_mul left.
;
; RAM (§12.6; no new claims beyond the MATH_*/HORNER_* aliases in
; basic/sysvars.inc): MATH_A (=SQRT_Y) holds m (steps 1-2), then s (step 3),
; then r (step 4 on, updated in place by each reconstruction add). MATH_T/
; HORNER_G (=SQRT_X) is free until step 4's g; once the Horner call is past
; and Q has been copied out, step 5 reuses it for e'fp. MATH_R/HORNER_ACC
; (=SQRT_R) is fp_poly_horner's accumulator during step 4; this file never
; uses it. HORNER_CNT/HORNER_PTR serve the j-scan and are dead before the
; Horner call. MATH_N (2B) holds e' and MATH_J (1B) holds the post-fold j for
; the whole routine.
;
; Operands: as in fp_exp.asm/fp_atan.asm, every fp_add/fp_sub/fp_mul/fp_div
; operand is a raw copy of an already-canonical record or a fresh widen_fac_to
; of the previous op's FAC result, never raw post-op ARGA guard bytes.
;
; Resident-ABI surface: fp_add/fp_sub/fp_mul/fp_div/fp_cmp/dig15_iszero/
; arga_pack_fac/widen_fac_to/widen_uint_to (sub/basic-resident-abi.inc) + RAM
; (ARGA/ARGB/FAC/MATH_*/HORNER_*). Clobbers A, B, C, D, E, H, L.
; =============================================================================

; --- fp_log ---
; In: ARGA = x, an already-widened FPNUM (dig[14]=0), x>0. Out: FAC (double).
fp_log:
                ; --- step 1: split -----------------------------
                ld      hl,(ARGA+FPNUM_DEXP)
                dec     hl                  ; e' := dexp-1
                ld      (MATH_N),hl
                call    cpy_arga_y  ; MATH_A := x (whole record)
                ld      hl,1
                ld      (MATH_A+FPNUM_DEXP),hl  ; dexp := 1: digits now read as m in [1,10)

                ; --- step 2: j-scan (A==4 <=> greater) ---
                xor     a
                ld      (HORNER_CNT),a      ; j := 0 (scan count)
                ld      hl,LOG_BP
                ld      (HORNER_PTR),hl     ; -> LOG_BP[1]
flog_jscan_loop:
                ld      a,(HORNER_CNT)
                cp      8
                jr      z,flog_jscan_done   ; all 8 passed: j=8, fold
                call    cpy_y_arga  ; ARGA := m
                ld      hl,(HORNER_PTR)
                call    cpy_argb    ; ARGB := LOG_BP[current]
                call    fp_cmp              ; A = cmp(m, LOG_BP[current])
                cp      4
                jr      nz,flog_jscan_done  ; m<=bp: stop, j stands
                ld      hl,(HORNER_PTR)
                ld      de,18
                add     hl,de
                ld      (HORNER_PTR),hl     ; advance to the next breakpoint
                ld      a,(HORNER_CNT)
                inc     a
                ld      (HORNER_CNT),a
                jr      flog_jscan_loop
flog_jscan_done:
                ld      a,(HORNER_CNT)
                cp      8
                jr      nz,flog_no_fold
                ; fold: m/10 (dexp := 0), e' += 1, j := 0
                xor     a
                ld      (MATH_A+FPNUM_DEXP),a
                ld      (MATH_A+FPNUM_DEXP+1),a
                ld      hl,(MATH_N)
                inc     hl
                ld      (MATH_N),hl
                xor     a
                ld      (HORNER_CNT),a
flog_no_fold:
                ld      a,(HORNER_CNT)
                ld      (MATH_J),a          ; final j

                ; --- step 3: s := (m-Khat[j])/(m+Khat[j]) -> MATH_A (m retired) ---
                call    cpy_y_arga  ; ARGA := m (A = j kept)
                ld      hl,POW8_TBL
                call    flog_jarg_a         ; ARGB := Khat[j]
                call    fp_sub              ; FAC/ARGA := m-Khat[j] = num
                call    widen_to_arga
                call    cpy_to_x    ; MATH_T := num
                call    cpy_y_arga  ; ARGA := m
                ld      hl,POW8_TBL
                call    flog_jarg           ; ARGB := Khat[j]
                call    fp_add              ; FAC/ARGA := m+Khat[j] = den
                call    widen_to_arga
                call    cpy_argb    ; ARGB := den
                call    cpy_x_arga  ; ARGA := num
                call    fp_div              ; FAC/ARGA := num/den = s
                call    widen_to_arga
                call    cpy_to_y    ; MATH_A := s (m retired)

                ; --- step 4: g := s*s -> HORNER_G; Q := horner(g); r := s*Q -> MATH_A ---
                call    cpy_y_arga  ; ARGA := s
                call    cpy_y_argb  ; ARGB := s
                call    fp_mul              ; FAC/ARGA := s*s = g
                call    widen_to_arga
                call    cpy_to_x    ; HORNER_G := g
                ld      hl,LOG_COEF
                call    fp_poly_horner      ; FAC/ARGA := Q(g)
                call    widen_to_arga
                call    cpy_to_x    ; MATH_T := Q
                call    cpy_y_arga  ; ARGA := s
                call    cpy_x_argb  ; ARGB := Q
                call    fp_mul              ; FAC/ARGA := s*Q = r
                call    widen_to_arga
                call    cpy_to_y    ; MATH_A := r (replaces s)

                ; --- step 5: reconstruct -------------------------------------
                ld      hl,(MATH_N)         ; HL = e'
                ld      a,h
                and     l
                inc     a                   ; Z iff e' == -1
                jr      nz,flog_not_negone
                ; e' == -1: FAC := r + NEGLNK_TBL[j]
                call    cpy_y_arga  ; ARGA := r
                ld      hl,NEGLNK_TBL
                call    flog_jarg           ; ARGB := NEGLNK_TBL[j]
                jp      fp_add              ; tail: FAC := r+NEGLNK_TBL[j]
flog_not_negone:                            ; HL = e'
                ld      a,h
                or      l
                jr      z,flog_no_e1
                ; e' != 0: e'fp := widen(|e'|) + sign -> MATH_T
                bit     7,h
                jr      z,flog_epos
                xor     a
                sub     l
                ld      e,a
                ld      a,0
                sbc     a,h
                ld      d,a                 ; DE := |e'|
                ld      a,$80
                jr      flog_ewiden
flog_epos:
                ex      de,hl               ; DE := e' (already >=0)
                xor     a
flog_ewiden:                                ; A = the sign (0 / $80)
                ld      hl,MATH_T
                call    widen_uint_to       ; MATH_T := widen(|e'|) with sign A
                                            ; (|e'| >= 1, so the sign is stored)
                ; r += e'fp*LN10_C2
                call    cpy_x_arga  ; ARGA := e'fp
                ld      hl,LN10_C2
                call    cpy_argb    ; ARGB := LN10_C2
                call    fp_mul              ; FAC/ARGA := e'fp*LN10_C2
                call    widen_to_arga
                call    cpy_argb    ; ARGB := product
                call    cpy_y_arga  ; ARGA := r
                call    fp_add              ; FAC/ARGA := r + product
                call    widen_to_arga
                call    cpy_to_y    ; MATH_A := updated r
flog_no_e1:
                ; if j != 0: r += LNK_TBL[j-1]
                ld      a,(MATH_J)
                or      a
                jr      z,flog_no_j
                call    cpy_y_arga  ; ARGA := r (A = j kept)
                dec     a                   ; j-1 (0-based LNK_TBL index)
                ld      hl,LNK_TBL
                call    flog_jarg_a         ; ARGB := LNK_TBL[j-1]
                call    fp_add              ; FAC/ARGA := r + LNK_TBL[j-1]
                call    widen_to_arga
                call    cpy_to_y    ; MATH_A := updated r
flog_no_j:
                ; if e' != 0: r += e'fp*LN10_C1 (final -- largest addend last)
                ld      hl,(MATH_N)
                ld      a,h
                or      l
                ret     z                   ; e'==0: FAC already holds r
                call    cpy_x_arga  ; ARGA := e'fp
                ld      hl,LN10_C1
                call    cpy_argb    ; ARGB := LN10_C1
                call    fp_mul              ; FAC/ARGA := e'fp*LN10_C1
                call    widen_to_arga
                call    cpy_argb    ; ARGB := product
                call    cpy_y_arga  ; ARGA := r
                jp      fp_add              ; tail: FAC := r + product (final)

; flog_jarg / flog_jarg_a: ARGB := the 18-byte record [A] of the table at HL
; (flog_jarg: A = j from MATH_J). Leaf copies only, no error exit, so the extra
; call level is invisible below it.
flog_jarg:
                ld      a,(MATH_J)
flog_jarg_a:
                call    fexp_tbl18addr      ; HL := table + 18*A
                jp      cpy_argb            ; ARGB := that record
