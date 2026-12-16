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
; Lives in the sub-ROM page-1 island (sub/sub.asm), dispatched from evmc_exp
; (basic/expr.asm) via subrom_call/SUBROM_ENTRY_BASE_P1+SUBROM_IDX_EXP. Calls
; fp_sqrt.asm's record copy (fat_copy18 and the cpy_* entries) and fp_atan.asm's
; fp_poly_horner directly (same assembly unit). fexp_tbl18addr below is shared
; with fp_log.asm. The resident-ABI surface is a subset of what fp_atan already
; uses -- no new page-0 relocation (§12.8).
;
; fp_exp is total over the domain |x|<1000 guaranteed by evmc_exp's coarse
; dexp>=4 disposition (§12.6): every path ends in a plain `ret`, with no status
; byte in A (only CF survives CALSLT, and it only signals "sub-ROM absent").
; Compute-only: leaves FAC correct (or, on its own overflow/underflow
; disposition, a zeroed FAC lead byte + FPERR) and does not touch FACTYP/DE --
; that is evmc_exp's job.
;
; Algorithm (§12.4):
;   1. MATH_A := x. q := x*EXP_RC (=x*8/ln10).
;   2. n8 := nearest-int(q), read from the widened q record's dexp/digit
;      fields: dexp<=0 -> magnitude 0 (round via dig[0] when dexp==0);
;      1<=dexp<=4 -> digits d[0..dexp-1] as a decimal integer, round-half-away
;      via d[dexp]; dexp>4 -> defensive, treated as the step-3 bound breach by
;      sign. Sign applied, stored in MATH_N.
;   3. n8>552 -> FPERR:=1, FAC:=0, ret (Overflow). n8<-552 -> FAC:=0, ret
;      (silent underflow). Keeps every later dexp inside fp_mul's +-63 preExp
;      envelope (check_preexp_bounds, float-arith.asm); borderline cases at the
;      true boundary are disposed by the final step-8 round_and_finalize, which
;      lands on the characterized reference thresholds (EXP(145.062) ok,
;      EXP(145.063) Overflow).
;   4. m := n8&7 into MATH_J; n8fp := widen(|n8|) + sign -> MATH_T; n := n8>>3
;      (arithmetic), overwriting MATH_N.
;   5. r := x - n8fp*EXP_C1 - n8fp*EXP_C2 [- EXP_TCOR[m-1] if m<>0], each
;      subtraction re-widened. Final r goes to HORNER_G (=MATH_T, n8fp dead).
;   6. E := fp_poly_horner(HORNER_G, EXP_COEF); w := r*E.
;   7. m<>0 -> p := T-hat[m] + T-hat[m]*w; m=0 -> p := 1.0 + w. Stored in MATH_A.
;   8. p's own dexp += n (a power-of-ten rescale is a pure dexp shift), then
;      FAC := p_rescaled + 0 via fp_add (see step 8 below for why not fp_mul).
;      Tail call, compute-only.
;
; RAM (spec §12.6; MATH_*/HORNER_* aliases in basic/sysvars.inc): MATH_A
; (=SQRT_Y) holds x until step 5's first subtraction, then p from step 7; the
; roles never overlap. MATH_T/HORNER_G (=SQRT_X) holds n8fp (steps 4-5), then
; the final r for the Horner call. MATH_R/HORNER_ACC (=SQRT_R, FOUTBUF-backed)
; is scratch across steps 5-7 (a product in flight, then E, then w); it never
; clashes with fp_poly_horner's own use of the cell, which runs entirely inside
; its call. MATH_N (2B, =SQRT_K+SQRT_ITER) holds n8 (steps 2-4), then n.
; MATH_J (1B, =SQRT_POW10) holds m throughout.
;
; Canonical operands: every fp_add/fp_sub/fp_mul/fp_div operand is either a raw
; copy of a canonical record (a MATH_*/HORNER_* cell or a math-coeffs.inc
; constant, guard=0) or a fresh widen_fac_to of the previous op's FAC result --
; never the raw post-op ARGA guard bytes.
;
; Resident-ABI surface: fp_add/fp_sub/fp_mul/fp_div/fp_cmp/dig15_iszero/
; arga_pack_fac/widen_fac_to/widen_uint_to (sub/basic-resident-abi.inc) + RAM
; (ARGA/ARGB/FAC/FPERR/MATH_*/HORNER_*). Clobbers A, B, C, D, E, H, L.
; =============================================================================

; --- fexp_tbl18addr: HL=table base, A=0-based record index -> HL := base + --
; 18*index, DE := 18*index (§12.4/§12.5). Used for POW8_TBL/EXP_TCOR/LNK_TBL/
; NEGLNK_TBL/LOG_BP addressing; shared with fp_log.asm. Every index is 0..8, so
; 18*index <= 144 fits in A. A leaves as 18*index. Clobbers A, D, E, H, L.
fexp_tbl18addr:
                ld      e,a                 ; E := index (A is returned: callers keep j/m in it)
                add     a,a
                add     a,a
                add     a,a                 ; 8*index
                add     a,e                 ; 9*index
                add     a,a                 ; 18*index (<= 144)
                add     a,l
                ld      l,a
                jr      nc,fexp_t18_nc
                inc     h                   ; HL := base + 18*index
fexp_t18_nc:
                ld      a,e                 ; A := index again
                ret

; --- fp_exp: ARGA (widened FPNUM x, dig[14]=0, |x|<1000) -> FAC (double) ---
; Total over that domain; every exit is a plain `ret`. Compute-only: leaves FAC
; correct, or a zeroed lead byte + FPERR on its own overflow/underflow; never
; touches FACTYP/DE.
fp_exp:
                ; --- step 1: MATH_A := x; q := x*EXP_RC ---------------------
                call    cpy_arga_y  ; MATH_A := x (persistent)
                ld      hl,EXP_RC
                call    cpy_argb    ; ARGB := EXP_RC (ARGA already x)
                call    fp_mul              ; FAC/ARGA := x*EXP_RC = q
                call    widen_to_arga       ; ARGA := clean widen of q

                ; --- step 2: n8 := nearest-int(q), hand-extracted -----------
                ld      hl,0                ; HL := magnitude accumulator (also
                                            ; the dexp<0 answer: rounds to 0)
                ld      de,ARGA+FPNUM_DIG   ; DE -> dig[0] (loop pointer)
                ld      a,(ARGA+FPNUM_DEXP) ; low byte is enough: dexp is in
                                            ; -64..63 (widen_fac_to)
                or      a
                jp      m,fexp_mag_done     ; dexp<0 -> magnitude 0
                jr      z,fexp_round        ; dexp==0 -> magnitude 0, round via dig[0]
                cp      5
                jp      p,fexp_dexp_gt4     ; dexp>=5: defensive, unreachable given
                                            ; the stub's |x|<1000 bound
                ; 1<=dexp<=4: magnitude := d[0..dexp-1] as decimal, round via d[dexp]
                ld      b,a                 ; B := dexp (loop count 1..4)
fexp_magloop:
                push    bc                  ; save the outer loop counter
                add     hl,hl               ; HL*2
                push    hl                  ; stash 2x
                add     hl,hl               ; HL*4
                add     hl,hl               ; HL*8
                pop     bc                  ; bc := 2x
                add     hl,bc               ; HL := 8x+2x = 10x
                ld      a,(de)
                ld      c,a
                ld      b,0
                add     hl,bc               ; HL += next digit
                inc     de
                pop     bc                  ; restore the outer loop counter
                djnz    fexp_magloop
                ; DE -> dig[dexp], the rounding digit (dexp==0 enters here with dig[0])
fexp_round:
                ld      a,(de)
                cp      5
                jr      c,fexp_mag_done
                inc     hl
fexp_mag_done:
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                jr      z,fexp_n8_signed
                xor     a
                sub     l
                ld      l,a
                ld      a,0
                sbc     a,h
                ld      h,a                 ; HL := -HL (two's complement)
fexp_n8_signed:
                ld      (MATH_N),hl         ; MATH_N := n8

                ; --- step 3: bounds -552..552 (16-bit signed) ---------------
                ; |n8| <= 10000, so n8+552 cannot overflow: n8<-552 <=> n8+552 < 0;
                ; n8>552 <=> n8+552 >= 1105 (once >= 0).
                ld      de,552
                add     hl,de               ; HL := n8+552
                bit     7,h
                jp      nz,fexp_underflow   ; n8<-552
                ld      de,-1105
                add     hl,de               ; CF <=> n8+552 >= 1105
                jp      c,fexp_overflow     ; n8>552

                ; --- step 4: m := n8&7; n8fp := widen(|n8|)+sign -> MATH_T; -
                ; n := n8>>3 (arithmetic), overwriting MATH_N -------------
                ld      hl,(MATH_N)
                ld      a,l
                and     7
                ld      (MATH_J),a          ; m
                bit     7,h
                jr      z,fexp_n8pos
                xor     a
                sub     l
                ld      e,a
                ld      a,0
                sbc     a,h
                ld      d,a                 ; DE := |n8|
                ld      a,$80
                jr      fexp_n8widen
fexp_n8pos:
                ex      de,hl               ; DE := n8 (already >=0)
                xor     a
fexp_n8widen:
                ld      hl,MATH_T
                call    widen_uint_to       ; MATH_T := widen(|n8|) with sign A
                                            ; (n8<0 means |n8|>=1, so the +0 rule
                                            ; never drops a $80)
                ld      hl,(MATH_N)         ; reload n8
                sra     h
                rr      l
                sra     h
                rr      l
                sra     h
                rr      l                   ; HL := n8>>3 = n
                ld      (MATH_N),hl         ; MATH_N := n (n8 now dead)

                ; --- step 5: reduce: r := x - n8fp*EXP_C1 - n8fp*EXP_C2 -----
                ; [- EXP_TCOR[m-1] if m<>0] ----------------------------------
                call    cpy_x_arga  ; ARGA := n8fp
                ld      hl,EXP_C1
                call    cpy_argb    ; ARGB := EXP_C1
                call    fp_mul              ; FAC/ARGA := n8fp*EXP_C1
                call    widen_to_arga
                call    cpy_argb    ; ARGB := product1
                call    cpy_y_arga  ; ARGA := x
                call    fp_sub              ; FAC/ARGA := x - product1 = r1
                call    widen_to_arga
                call    cpy_to_r    ; MATH_R := r1 (temporary)

                call    cpy_x_arga  ; ARGA := n8fp (still intact)
                ld      hl,EXP_C2
                call    cpy_argb    ; ARGB := EXP_C2
                call    fp_mul              ; FAC/ARGA := n8fp*EXP_C2
                call    widen_to_arga
                call    cpy_argb    ; ARGB := product2
                call    cpy_r_arga  ; ARGA := r1
                call    fp_sub              ; FAC/ARGA := r1 - product2 = r2
                call    widen_to_arga       ; (HL = ARGA on return)

                ld      a,(MATH_J)
                or      a
                jr      z,fexp_no_tcor
                call    cpy_to_r    ; MATH_R := r2 (stash; an ldir copy: A = m kept)
                dec     a                   ; m-1 (0-based EXP_TCOR index)
                ld      hl,EXP_TCOR
                call    fexp_tbl18addr
                call    cpy_argb    ; ARGB := EXP_TCOR[m-1]
                call    cpy_r_arga  ; ARGA := r2
                call    fp_sub              ; FAC/ARGA := r2 - EXP_TCOR[m-1]
                call    widen_to_arga
fexp_no_tcor:
                ; final r -> HORNER_G (=MATH_T, n8fp now dead)
                call    cpy_arga_x    ; HORNER_G := r

                ; --- step 6: core: E := horner(r, EXP_COEF); w := r*E -------
                ld      hl,EXP_COEF
                call    fp_poly_horner      ; FAC/ARGA := E(r); HORNER_G (=r)
                                            ; preserved across the call
                call    widen_to_arga
                call    cpy_to_r    ; MATH_R := E (persistent)
                call    cpy_x_arga  ; ARGA := r (still canonical; HORNER_G = SQRT_X)
                call    cpy_r_argb  ; ARGB := E
                call    fp_mul              ; FAC/ARGA := r*E = w
                call    widen_to_arga
                call    cpy_to_r    ; MATH_R := w (E retired)

                ; --- step 7: reconstruct mantissa ---------------------------
                ld      a,(MATH_J)
                or      a
                jr      z,fexp_m_zero
                ; m<>0: v := T-hat[m]*w; p := T-hat[m] + v (A = m still)
                ld      hl,POW8_TBL
                call    fexp_tbl18addr      ; HL := POW8_TBL + 18*m
                call    cpy_arga    ; ARGA := That[m]
                call    cpy_r_argb  ; ARGB := w
                call    fp_mul              ; FAC/ARGA := That[m]*w = v
                call    widen_to_arga
                call    cpy_argb    ; ARGB := v
                ld      a,(MATH_J)
                ld      hl,POW8_TBL
                call    fexp_tbl18addr      ; HL := POW8_TBL + 18*m (re-fetch)
                call    cpy_arga    ; ARGA := That[m]
                jr      fexp_p              ; shared tail
fexp_m_zero:
                ; m==0: p := 1.0 + w
                call    one_to_arga         ; ARGA := 1.0
                call    cpy_r_argb  ; ARGB := w
fexp_p:
                call    fp_add              ; FAC/ARGA := That[m]+v / 1.0+w = p
                call    widen_to_arga
                call    cpy_to_y    ; MATH_A := p (x long dead)

fexp_scale:
                ; --- step 8: FAC := p rescaled by 10^n. A power-of-ten -----
                ; rescale is a pure dexp shift (the digit array is
                ; magnitude-independent), so MATH_A's dexp is adjusted directly
                ; and the result goes through fp_add with a zero ARGB. fp_mul
                ; with a literal 10^n record is wrong here: its preExp
                ; pre-check (dexpA+dexpB, before normalisation, spec §10.2) is
                ; a unit too strict when p<1 (e.g. EXP(145.062): n=63, dexp(p)=0,
                ; scale dexp=64 > 63 although the true dexp 63 fits). fp_add has
                ; no pre-check; round_and_finalize bound-checks the true dexp.
                ;
                ; The zero must carry the same dexp as the rescaled p: fp_add
                ; adopts whichever operand has the larger dexp
                ; (basic/float-arith.asm), so a canonical zero (dexp 0) would
                ; shift and rebase a p with negative dexp. With equal dexps the
                ; alignment is a no-op.
                ;
                ; A rescaled dexp of -64 (e^x in [1E-65, 1E-64)) is below the
                ; FAC's range by one: as on the VG-8020, the result is exponent
                ; byte 0 -- a zero to every reader -- with e^x's 14 digits in
                ; the digit bytes. Below -64 it is 8 zero bytes.
                ld      hl,(MATH_A+FPNUM_DEXP)
                ld      de,(MATH_N)         ; n
                add     hl,de
                ld      (MATH_A+FPNUM_DEXP),hl  ; MATH_A's dexp += n (exact)
                ld      de,64
                add     hl,de               ; HL := dexp + 64
                bit     7,h
                jr      nz,fexp_underflow   ; dexp < -64
                ld      a,h
                or      l
                jr      z,fexp_tiny         ; dexp = -64
                ld      de,(MATH_A+FPNUM_DEXP)  ; DE := the rescaled p's own dexp
                ld      hl,ARGB
                xor     a                   ; dig[0] := 0: sign 0, dig[0..14] 0
                call    fsq_mk_small        ; ARGB := 0 with dexp SAME as p's
                call    cpy_y_arga  ; ARGA := p, rescaled
                jp      fp_add              ; tail: FAC := p_rescaled + 0;
                                            ; evmc_exp sets FACTYP/DE
fexp_tiny:
                ld      hl,-63
                ld      (MATH_A+FPNUM_DEXP),hl  ; one decade up: exponent byte 1
                call    cpy_y_arga  ; ARGA := p (14 digits, canonical)
                call    arga_pack_fac       ; FAC := 01 + p's digits
                xor     a
                ld      (FAC),a             ; exponent byte 0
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
fexp_dexp_gt4:
                ; defensive: |n8| far beyond 552; take the bound-breach tail by sign
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                jr      nz,fexp_underflow
fexp_overflow:
                ld      a,1
                call    penderr_set         ; (keeps every register and flag)
fexp_underflow:                             ; overflow falls in: FAC := 0 too
                ld      hl,FAC              ; all 8 bytes, as the reference's
                ld      b,8                 ; flushed zero
fexp_uf_lp:
                ld      (hl),0
                inc     hl
                djnz    fexp_uf_lp
                ret
