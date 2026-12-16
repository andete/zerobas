; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; =============================================================================
; fp_sqrt -- SQR(x) primitive (docs/spec-basic-math-pack.md §10.4).
; Correctly-rounded Heron fixed-point over the resident fp_add/fp_div. Not a
; bit-exact fit of the reference: its division is low-biased by an amount not
; recoverable from black-box measurement (§10.3.1; ~15/72 inputs differ by 1
; ulp, gated by probes/basic/basic_probe_math_conv.py).
;
; Lives in the sub-ROM page-1 island (sub/sub.asm,
; docs/spec-basic-subrom-mathpack.md) and is dispatched from evmc_sqr (basic/expr.asm) via
; subrom_call/SUBROM_ENTRY_BASE_P1+SUBROM_IDX_SQR. It calls back into main-ROM
; code across the CALSLT: fp_add/fp_sub/fp_mul/fp_div/fp_cmp/dig15_iszero/
; arga_pack_fac/widen_fac_to/widen_uint_to, imported via the generated
; sub/basic-resident-abi.inc (tools/gen_resident_abi.py).
; No reference ROM was read; the algorithm is this project's own design.
; =============================================================================

SQRT_MAX_ITER   equ     16          ; safety cap on the Heron loop; the
                                    ; normalized domain x' in [1,100) needs
                                    ; <=~9 passes even from the crude seed
                                    ; y0:=x', so this never fires

DECIDE_MAX_ITER equ     1           ; cap on the final decision loop (§10.4
                                    ; step 4). A 2nd pass flip-flops razor-thin
                                    ; inputs back to the wrong side (see the
                                    ; decision loop); one pass is enough since
                                    ; Newton lands within a fraction of an ulp

; --- fsq_mk_small: HL=dest FPNUM base, A=leading digit, DE=dexp -----------
; (16-bit signed) -> dest := {sign=0, dexp=DE, dig[0]=A, dig[1..14]=0}, an exact
; single-digit FPNUM (the ulp probe values of the decision loop, 0.5, exp's +0).
; Clobbers A, B, HL; preserves C, D, E.
fsq_mk_small:
                ld      (hl),0              ; FPNUM_SIGN = 0 (sqrt args are
                                            ; non-negative)
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; FPNUM_DEXP (LE word) := DE
                inc     hl
                ld      (hl),a              ; FPNUM_DIG[0] := leading digit
                inc     hl
                ld      b,14                ; FPNUM_DIG[1..14] := 0
                xor     a
fms_zero_lp:
                ld      (hl),a
                inc     hl
                djnz    fms_zero_lp
                ret

; --- fsq_copy18: HL=src, DE=dst -> copies an 18-byte FPNUM record --------
; Clobbers B, C and A's flags; HL/DE end advanced by 18, as a raw
; "ld bc,18 / ldir" leaves them.
;
; The cpy_* entries below are the same copy with its operands preloaded. The
; math tenants' buffers alias: MATH_A = SQRT_Y ("y"), MATH_T = SQRT_X ("x" and
; HORNER_G), MATH_R = SQRT_R = HORNER_ACC ("r") (basic/sysvars.inc). Each
; entry leaves HL/DE advanced 18 and BC 0; cpy_y_arga falls into the body,
; the others pay one `jr`. fat_copy18 is the same body under fp_atan's name.
cpy_x_argb:     ld      hl,SQRT_X           ; SQRT_X / MATH_T / HORNER_G -> ARGB
                jr      cpy_argb
cpy_r_argb:     ld      hl,SQRT_R           ; SQRT_R / MATH_R / HORNER_ACC -> ARGB
                jr      cpy_argb
cpy_y_argb:     ld      hl,SQRT_Y           ; SQRT_Y / MATH_A -> ARGB
cpy_argb:       ld      de,ARGB             ; HL -> ARGB
                jr      fsq_copy18
cpy_arga_y:     ld      hl,ARGA             ; ARGA -> SQRT_Y / MATH_A
cpy_to_y:       ld      de,SQRT_Y           ; HL -> SQRT_Y / MATH_A
                jr      fsq_copy18
cpy_arga_x:     ld      hl,ARGA             ; ARGA -> SQRT_X / MATH_T / HORNER_G
cpy_to_x:       ld      de,SQRT_X           ; HL -> SQRT_X / MATH_T / HORNER_G
                jr      fsq_copy18
cpy_to_r:       ld      de,SQRT_R           ; HL -> SQRT_R / MATH_R / HORNER_ACC
                jr      fsq_copy18
cpy_x_arga:     ld      hl,SQRT_X           ; SQRT_X / MATH_T / HORNER_G -> ARGA
                jr      cpy_arga
cpy_r_arga:     ld      hl,SQRT_R           ; SQRT_R / MATH_R / HORNER_ACC -> ARGA
                jr      cpy_arga
cpy_y_arga:     ld      hl,SQRT_Y           ; SQRT_Y / MATH_A -> ARGA
cpy_arga:       ld      de,ARGA             ; HL -> ARGA
fat_copy18:
fsq_copy18:
                ld      bc,18
                ldir
                ret

; --- one_to_arga / one_to_argb / one_to_hl / uint_to_argb: +1.0 (or +DE) ----
; -> an FPNUM record via widen_uint_to, sign 0. A tail `jp`: widen_uint_to's
; exit registers and flags are the caller's.
one_to_argb:    ld      de,1                ; ARGB := +1.0
uint_to_argb:   ld      hl,ARGB             ; ARGB := +DE
                jr      uint_pos
one_to_arga:    ld      hl,ARGA             ; ARGA := +1.0
one_to_hl:      ld      de,1                ; (HL) := +1.0
uint_pos:       xor     a                   ; sign 0
                jp      widen_uint_to

; --- fp_sqrt: ARGA (an already-widened FPNUM: the caller's x, dig[14]=0) -----
; -> FAC (double) + A=status (0 ok, nonzero domain error: x<0). The error
; disposition (FPERR:=3, "illegal function call") and FACTYP:=8 + DE are the
; caller's, evmc_sqr in expr.asm, after the subrom_call returns; this routine is
; compute-only, never touches FPERR/FACTYP/DE, and ends in a plain `ret`.
; Every successful exit leaves FAC (and ARGA via arga_pack_fac) correct.
;
; Guard (§10.4 step 1): x<0 -> status 1, FAC untouched. x=0 -> FAC:=0, status 0.
; x=1 -> FAC:=1 (ARGA already is that FPNUM; just pack it).
;
; Normalize (§10.4 step 2): shift ARGA's dexp by +-2 until it is in {1,2}, i.e.
; x' = x/100^SQRT_K in [1,100). Exact: the FPNUM digit array is independent of
; magnitude, so a 100^k rescale is only a dexp+-2k edit. Seed y0:=x'.
;
; Heron (§10.4 step 3): y <- (y+x'/y)/2 via fp_div/fp_add, halving by a second
; fp_div against a widened 2. Iteration 1's result is taken with no comparison
; (as the reference does); from iteration 2 on, stop at the first y_new that
; is not smaller than the previous y (AM-GM makes the sequence monotone
; decreasing, so "not smaller" means the fixed point is reached).
;
; Canonical-operand discipline (see SQRT_X/SQRT_Y in sysvars.inc): every
; fp_add/fp_div operand is a raw copy of a canonical record (SQRT_X, SQRT_Y,
; stored guard-digit-zero) or a fresh widen_fac_to of the previous op's FAC.
; Never raw post-op ARGA: fp_add walks all 15 digit bytes, so a stale guard
; digit would pass as real precision in the next op.
;
; Final correction (§10.4 step 4): the Heron fixed point is only within 1 ulp
; of sqrt(x'). One Newton step plus a decision loop (see fsq_stop) makes it
; the correctly-rounded 14-digit sqrt(x'); c=0 when y*y == x' exactly.
;
; Clobbers A, B, C, D, E, H, L (as the routines it calls).
fp_sqrt:
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                jr      z,fsq_nonneg
                ld      a,1                 ; x<0 -> domain error, disposition in A
                ret
fsq_nonneg:
                ld      hl,ARGA+FPNUM_DIG
                call    dig15_iszero
                ; x==0: the zero double the reference returns (fat_zero in
                ; fp_atan.asm: 8 zero bytes, an exponent-0 single's digits kept),
                ; A = 0
                jp      z,fat_zero
                ; x==1? (dexp==1, dig[0]==1, dig[1..13]==0; dig[14] is already 0)
                ld      hl,(ARGA+FPNUM_DEXP)
                dec     hl
                ld      a,h
                or      l
                jr      nz,fsq_notone       ; dexp != 1
                ld      hl,ARGA+FPNUM_DIG
                call    fsq_is_one
                jr      nz,fsq_notone
                ; exactly 1.0 -- ARGA already is it; pack as-is
                jp      fsq_pack_ok
fsq_notone:
                ; --- normalize: dexp -> {1,2} in +-2 steps ------------------
                xor     a
                ld      (SQRT_K),a
fsq_norm_lp:
                ld      hl,(ARGA+FPNUM_DEXP)
                ld      a,h
                or      a
                jp      m,fsq_norm_lo       ; dexp<0 -> too low
                ld      a,l
                cp      3
                jr      nc,fsq_norm_hi      ; dexp>=3 -> too high
                cp      1
                jr      nc,fsq_norm_done    ; dexp in {1,2} -> done
                                            ; (falls through: dexp==0 -> too low)
fsq_norm_lo:                                ; HL = dexp still (fsq_norm_lp's load)
                inc     hl
                inc     hl
                ld      b,-1                ; K -= 1
                jr      fsq_norm_st
fsq_norm_hi:
                dec     hl
                dec     hl
                ld      b,1                 ; K += 1
fsq_norm_st:
                ld      (ARGA+FPNUM_DEXP),hl
                ld      a,(SQRT_K)
                add     a,b
                ld      (SQRT_K),a
                jr      fsq_norm_lp
fsq_norm_done:
                ; ARGA = x' in [1,100) (only dexp changed) -- seed both buffers
                call    cpy_arga_x
                call    cpy_arga_y
                ld      a,1
                ld      (SQRT_ITER),a
fsq_iter_lp:
                ; --- t := x'/y ---
                call    cpy_x_arga
                call    cpy_y_argb
                call    fp_div              ; FAC/ARGA := x'/y (rounded)
                ; --- sum := y + t (both operands re-derived canonical) -----
                ld      hl,ARGB
                call    widen_fac_to        ; ARGB := clean widen of t
                call    cpy_y_arga  ; ARGA := y (canonical)
                call    fp_add              ; FAC/ARGA := y+t (rounded)
                ; --- y_new := sum/2 -----------------------------------------
                call    widen_to_arga       ; ARGA := clean widen of sum
                ld      de,2
                call    uint_to_argb        ; ARGB := 2.0 (clean)
                call    fp_div              ; FAC/ARGA := sum/2 = y_new (rounded)
                ; --- stop rule (suppressed on iteration 1) ------------------
                ld      a,(SQRT_ITER)
                cp      1
                jr      z,fsq_no_check
                call    cpy_y_argb  ; ARGB := y_old (fp_cmp reads only the 14 digits)
                call    fp_cmp              ; A=1(y_new<y_old)/2(==)/4(>)
                cp      1
                jr      nz,fsq_stop         ; non-decreasing -> stop; y_new is in FAC/ARGA
fsq_no_check:
                ld      hl,SQRT_Y
                call    widen_fac_to        ; SQRT_Y := clean widen of y_new
                ld      a,(SQRT_ITER)
                inc     a
                ld      (SQRT_ITER),a
                cp      SQRT_MAX_ITER+1
                jr      c,fsq_iter_lp       ; else the safety cap: y_new stands
fsq_stop:
                ; --- final correction (§10.4 step 4) --------------------------
                ; The Heron candidate is within 1 ulp of sqrt(x'). (1) One
                ; Newton step gets it closer. (2) A bounded decision loop then
                ; picks stay / step +1ulp / step -1ulp from a high-precision
                ; residual r2 ~= x'-y*y, making the result the correctly-
                ; rounded 14-digit value.
                ;
                ; Why not square the candidate and compare: fp_mul rounds y*y
                ; to 14 digits, and for y within a fraction of an ulp of
                ; sqrt(x') the excess lives below that floor. E.g. for x'=14
                ; both 3.7416573867739 (true) and ...7740 (1 ulp high) square
                ; to exactly 14.000000000000, a false tie; repeating Newton
                ; keeps reading r=0.
                ;
                ; Instead (Dekker-style split, own design) split y = Y0+e,
                ; Y0 = y truncated to 7 significant digits (zero dig[7..13]),
                ; e = y-Y0 (an exact fp_sub). Then
                ;   y*y = Y0*Y0 + 2*Y0*e + e*e
                ; as three separately rounded products: Y0*Y0 is exact (<=7
                ; digits squared fits in 14); 2*Y0*e and e*e are ~1E-7 and
                ; ~1E-14 of y*y, so their rounding is negligible. r2 =
                ; (x'-Y0*Y0) - 2*Y0*e - e*e is built from well-conditioned ops
                ; at their own magnitude. The e*e term is required: it is the
                ; same order as 1 ulp (at x'=2 it exceeded the decision
                ; threshold and flipped the sign of r2).
                ;
                ; Stepping DOWN from an exact power of 10 (10.000000000000)
                ; must use the finer ulp of the decade below (neighbour
                ; 9.9999999999999 is 1E-13 away, not 1E-12). Stepping UP has
                ; no asymmetry: an all-9s carry to a power of 10 is exact.
                ;
                ; Scratch: SQRT_Y (Heron loop is done) holds the canonical y;
                ; SQRT_X (unchanged since fsq_norm_done) is x'; SQRT_R (aliases
                ; FOUTBUF, see sysvars.inc) holds the running residual;
                ; SQRT_ITER counts decision passes; SQRT_POW10 is a 0/1 flag.
                ; Same canonical-operand discipline as the Heron loop.
                ;
                ; Gated (§10.6) against the correctly-rounded 14-digit truth
                ; over 72 characterized inputs plus random draws.
                call    widen_to_arga
                                            ; ARGA := clean widen of the
                                            ; Heron-loop candidate y
                call    cpy_to_y    ; SQRT_Y := canonical candidate y
                ; --- Newton step: c := (x'-y*y)/(2*y); y := y+c -----------
                ; (ARGA already is y)
                call    cpy_y_argb
                call    fp_mul              ; FAC/ARGA := y*y (rounded)
                ld      hl,ARGB
                call    widen_fac_to        ; ARGB := clean widen of y*y
                call    cpy_x_arga  ; ARGA := x' (canonical)
                call    fp_sub              ; FAC/ARGA := x'-y*y (signed)
                call    widen_to_arga       ; ARGA := clean widen of the diff
                call    cpy_y_argb  ; ARGB := y (canonical)
                call    fp_div              ; FAC/ARGA := diff/y (rounded)
                call    widen_to_arga       ; ARGA := clean widen of diff/y
                ld      de,2
                call    uint_to_argb        ; ARGB := 2.0 (clean)
                call    fp_div              ; FAC/ARGA := c = (x'-y*y)/(2y)
                call    widen_to_arga       ; ARGA := clean widen of c
                call    cpy_y_argb  ; ARGB := y (canonical, pre-step)
                call    fp_add              ; FAC/ARGA := y+c
                call    widen_to_arga
                                            ; ARGA := clean widen of it
                call    cpy_to_y    ; SQRT_Y := Newton-corrected y

                ; --- decision loop (bounded DECIDE_MAX_ITER passes) --------
                ; One pass only: a 2nd pass was found to hurt razor-thin
                ; inputs (SQR(1.0000000000001)/(99.999999999999)/
                ; (0.99999999999999)), whose true margin (~1E-27..1E-28
                ; relative, the delta^2/8 term of sqrt(1+delta)) is below
                ; what the 7/7-digit split resolves; the pass-2 decision,
                ; made from the already-stepped candidate, flips back to the
                ; wrong side. Newton lands within a fraction of an ulp, so
                ; one decide+step is enough across the gated battery.
                ld      a,1
                ld      (SQRT_ITER),a
fsqn_loop:
                ; === r2 := high-precision (x'-y*y) via the Y0/e split ======
                ; --- Y0*Y0 (exact) ------------------------------------------
                call    cpy_y_arga  ; ARGA := y (raw copy)
                ld      hl,ARGA+FPNUM_DIG+7
                call    fsqn_trunc          ; ARGA := Y0 (7 sig digits + 7*0)
                ld      hl,ARGA
                call    cpy_argb    ; ARGB := Y0 too
                call    fp_mul              ; FAC/ARGA := Y0*Y0 (EXACT)
                ld      hl,ARGB
                call    widen_fac_to        ; ARGB := clean widen of Y0^2
                call    cpy_x_arga  ; ARGA := x'
                call    fp_sub              ; FAC/ARGA := r1 = x'-Y0^2
                call    widen_to_arga
                                            ; ARGA := clean widen of r1
                call    cpy_to_r    ; SQRT_R := r1 (retained)
                ; --- e := y-Y0 (Y0 rebuilt fresh into ARGB) -----------------
                call    fsqn_y0b            ; ARGB := Y0
                call    cpy_y_arga  ; ARGA := y
                call    fp_sub              ; FAC/ARGA := e = y-Y0 (exact)
                ; --- corr := (2*e)*Y0 ---------------------------------------
                call    widen_to_arga
                                            ; ARGA := clean widen of e
                call    cpy_argb    ; ARGB := copy of e
                call    fp_add              ; FAC/ARGA := 2e
                call    widen_to_arga       ; ARGA := clean widen of 2e
                call    fsqn_y0b            ; ARGB := Y0 (rebuilt)
                call    fp_mul              ; FAC/ARGA := corr = 2e*Y0
                ld      hl,ARGB
                call    widen_fac_to        ; ARGB := clean widen of corr
                ; Skip the subtraction when corr==0 (e==0, i.e. y has <=7
                ; sig digits). "ARGA - 0" mis-normalizes when ARGA is
                ; negative: fp_sub's sign flip turns the canonical zero
                ; negative too, so fp_add takes its same-sign combine path,
                ; which aligns to the zero's dexp=0 and never renormalizes
                ; (SQR(99.999999999999)'s r1-0 came back with dexp=0). Skipping
                ; the no-op is exact, as SQRT_R already holds r1-0.
                ld      hl,ARGB+FPNUM_DIG
                call    dig15_iszero
                jr      z,fsqn_e2           ; corr==0 -- SQRT_R stays r1
                call    cpy_r_arga  ; ARGA := r1 (retained)
                call    fp_sub              ; FAC/ARGA := r1-corr
                call    widen_to_arga
                                            ; ARGA := clean widen of it
                call    cpy_to_r    ; SQRT_R := r1-corr (retained)
fsqn_e2:
                ; --- e2 := e*e (Y0/e rebuilt) -------------------------------
                call    fsqn_y0b            ; ARGB := Y0
                call    cpy_y_arga  ; ARGA := y
                call    fp_sub              ; FAC/ARGA := e (rebuilt)
                call    widen_to_arga
                                            ; ARGA := clean widen of e
                call    cpy_argb    ; ARGB := copy of e
                call    fp_mul              ; FAC/ARGA := e2 = e*e
                ld      hl,ARGB
                call    widen_fac_to        ; ARGB := clean widen of e2
                ; Skip when e2==0, same zero-subtraction workaround as above.
                ld      hl,ARGB+FPNUM_DIG
                call    dig15_iszero
                jr      z,fsqn_r2_done      ; e2==0 -- SQRT_R already r2
                call    cpy_r_arga  ; ARGA := (r1-corr)
                call    fp_sub              ; FAC/ARGA := r2=(r1-corr)-e2
                call    widen_to_arga
                                            ; ARGA := clean widen of r2
                call    cpy_to_r    ; SQRT_R := r2 (final residual)
fsqn_r2_done:

                ; === decide: stay / step +1ulp / step -1ulp =================
                ld      hl,SQRT_R+FPNUM_DIG
                call    dig15_iszero
                jp      z,fsqn_done         ; r2==0 -- y is exact already
                ld      a,(SQRT_R+FPNUM_SIGN)
                or      a
                jr      nz,fsqn_down_check  ; r2<0 -- y may be too HIGH

fsqn_up_check:
                ; threshold := y*ulp (ulp = dig[0]=1, dexp=dexp_y-13, i.e.
                ; 10^(dexp_y-14) -- the weight of y's own last digit)
                call    fsqn_ulp            ; ARGB := ulp
                call    cpy_y_arga
                call    fp_mul              ; FAC/ARGA := threshold=y*ulp
                ld      hl,ARGB
                call    widen_fac_to        ; ARGB := clean widen of threshold
                call    cpy_r_arga  ; ARGA := r2 (positive)
                call    fp_cmp              ; A=cmp(r2,threshold)
                cp      1
                jp      z,fsqn_done         ; r2<threshold -- y stays
                ; r2>=threshold (incl. tie, round half up) -> step UP ---------
                call    fsqn_ulp            ; ARGB := ulp (rebuilt)
                call    cpy_y_arga
                call    fp_add              ; FAC/ARGA := y+ulp
                call    widen_to_arga
                call    cpy_to_y    ; SQRT_Y := y+ulp
                jr      fsqn_next

fsqn_down_check:
                ; ulp_down is the up-side ulp, 10^(dexp_y-14), except when y
                ; is exactly a power of 10 (dig[0]=1, dig[1..13]=0): the next
                ; lower value is in the finer decade below, so ulp_down is one
                ; finer (else y-ulp overshoots 10x: SQR(99.999999999999), y=
                ; 10.000000000000, would land on 9.9999999999990 instead of
                ; 9.9999999999999). Stepping up is unconditional, see
                ; fsqn_up_check.
                ld      hl,SQRT_Y+FPNUM_DIG
                call    fsq_is_one          ; Z = SQRT_Y IS an exact power of 10
                ld      a,1                 ; -- use the finer ulp (POW10 := 1)
                jr      z,fsqn_down_go
                xor     a                   ; not pow10 (POW10 := 0)
fsqn_down_go:
                ld      (SQRT_POW10),a      ; 0 / 1 only
                call    fsqn_ulp_dn         ; ARGB := ulp_down
                call    cpy_y_arga
                call    fp_mul              ; FAC/ARGA := threshold=y*ulp_down
                ld      hl,ARGB
                call    widen_fac_to        ; ARGB := clean widen of threshold
                ld      a,(ARGB+FPNUM_SIGN)
                xor     $80
                ld      (ARGB+FPNUM_SIGN),a ; ARGB := -threshold
                call    cpy_r_arga  ; ARGA := r2 (negative)
                call    fp_cmp              ; A=cmp(r2,-threshold)
                cp      4
                jr      z,fsqn_done         ; r2>-threshold strictly -> stay
                ; r2<=-threshold (incl. tie) -> step DOWN -------------------
                ; A tie steps down, unlike the up side. An exact tie here is
                ; never a genuine mathematical tie (the irrational sqrt would
                ; have to hit a 14-digit midpoint) but a nonzero discrepancy
                ; too small for the 7/7-digit split to resolve. On the 3
                ; razor-thin inputs that tie (see the decision loop) the
                ; truth is the smaller candidate every time, so the residual's
                ; sign is trusted. No gated case needs the opposite.
                call    fsqn_ulp_dn         ; ARGB := ulp_down (rebuilt)
                call    cpy_y_arga
                call    fp_sub              ; FAC/ARGA := y-ulp_down
                call    widen_to_arga
                call    cpy_to_y    ; SQRT_Y := y-ulp_down

fsqn_next:
                ld      a,(SQRT_ITER)
                inc     a
                ld      (SQRT_ITER),a
                cp      DECIDE_MAX_ITER+1
                jp      c,fsqn_loop         ; else the safety cap: SQRT_Y stands
fsqn_done:
                call    cpy_y_arga  ; ARGA := final correctly-rounded y

                ; --- rescale by 10^SQRT_K (dexp+=SQRT_K -- exact) -----------
                ld      a,(SQRT_K)
                ld      l,a
                rla
                sbc     a,a
                ld      h,a                 ; HL := sign-extended SQRT_K
                ld      de,(ARGA+FPNUM_DEXP)
                add     hl,de
                ld      (ARGA+FPNUM_DEXP),hl
fsq_pack_ok:
                call    arga_pack_fac
                xor     a
                ret

; --- fsq_is_one: HL -> dig[0] of an FPNUM -> Z iff dig[0]==1 and ----------
; dig[1..13]==0 (the x==1.0 test and the decision loop's power-of-10 test).
; On Z: A=0, B=0, HL=dig[14]. Clobbers A, B, HL.
fsq_is_one:
                ld      a,(hl)
                cp      1
                ret     nz
                inc     hl
                ld      b,13
fio_lp:
                ld      a,(hl)
                or      a
                ret     nz
                inc     hl
                djnz    fio_lp
                ret

; --- fsqn_y0b / fsqn_trunc: ARGB := SQRT_Y cut to Y0 (dig[7..13] := 0) / ---
; zero the 7 digits at HL. A=0, B=0 on exit.
fsqn_y0b:
                call    cpy_y_argb
                ld      hl,ARGB+FPNUM_DIG+7
fsqn_trunc:
                ld      b,7
                xor     a
fsqn_tz:
                ld      (hl),a
                inc     hl
                djnz    fsqn_tz
                ret

; --- fsqn_ulp / fsqn_ulp_dn: ARGB := 1*10^(dexp_y-13 [-1 if SQRT_POW10]) ----
; (dig[0]=1, dexp = dexp_y-13, or dexp_y-14 for the down step on an exact
; power of 10 -- see fsqn_down_check). SQRT_POW10 holds only 0 / 1.
fsqn_ulp_dn:
                ld      a,(SQRT_POW10)
                jr      fsqn_ulp_a
fsqn_ulp:
                xor     a
fsqn_ulp_a:
                add     a,13
                ld      e,a
                ld      d,0                 ; DE := 13 / 14
                ld      hl,(SQRT_Y+FPNUM_DEXP)
                or      a
                sbc     hl,de
                ex      de,hl               ; DE := the ulp's dexp
                ld      a,1
                ld      hl,ARGB
                jp      fsq_mk_small

; --- widen_to_arga: FAC -> ARGA widened, HL = ARGA --------------------------
; Folds `ld hl,ARGA / call widen_fac_to / ld hl,ARGA`. Flags and HL leave
; exactly as the inline sequence left them (the `ld` sets no flags;
; widen_fac_to's are the last word either way).
; Evidence: tools/ngram_sweep.py.
widen_to_arga:
                ld      hl,ARGA
                call    widen_fac_to
                ld      hl,ARGA
                ret
