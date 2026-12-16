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
; Lives in the sub-ROM page-1 island (sub/sub.asm), dispatched from evmc_atn
; (basic/expr.asm) via subrom_call/SUBROM_ENTRY_BASE_P1+SUBROM_IDX_ATN
; (docs/spec-basic-subrom-mathpack.md). Its resident-ABI surface is a subset
; of fp_sqrt's: fp_add/fp_sub/fp_mul/fp_div/fp_cmp/dig15_iszero/
; arga_pack_fac/widen_fac_to/widen_uint_to (sub/basic-resident-abi.inc).
;
; fp_atan is total (no domain error): every path ends in a plain `ret` and no
; status byte is read; evmc_atn reads only CF, since A is not preserved
; across CALSLT (docs/spec-basic-subrom-mathpack.md §3).
;
; Algorithm (§11.2):
;   0. x==0 -> FAC:=0, return (dig15_iszero on ARGA+FPNUM_DIG).
;   1. s := sign(x); work with a:=|x| (atan is odd); s is re-applied to the
;      final magnitude.
;   2. a>1 -> a:=1/a, MATH_RECIP:=1 (now a in [0,1]).
;   3. a>BREAK (=2-sqrt(3)~=0.267949) -> a := (a*SQRT3-1)/(a+SQRT3),
;      MATH_BREAK:=1 (now a <= 0.268, the polynomial's domain).
;   4. g:=a*a; P:=fp_poly_horner(g, ATAN_COEF) (fit of atan(a)/a in g);
;      r:=a*P.
;   5. if MATH_BREAK, r:=r+PI_6; if MATH_RECIP, r:=PI_2-r; apply s; pack FAC.
;
; RAM (docs/archive/spec-basic-mathpack-slice2.md §11.6): reuses the SQR scratch cells
; through the MATH_*/HORNER_* aliases (basic/sysvars.inc); SQR and ATN never
; run concurrently. MATH_A (=SQRT_Y) holds the reduced argument "a" for the
; whole routine; fp_poly_horner never touches it. MATH_T (=SQRT_X) is the
; reduction scratch, then HORNER_G. MATH_R (=SQRT_R, FOUTBUF-backed) holds
; the post-core "r"; during the core stage fp_poly_horner's accumulator
; (HORNER_ACC) uses the same cell, which is safe because r does not exist
; until the Horner call returns. MATH_SIGN/MATH_RECIP/MATH_BREAK
; (=SQRT_K/SQRT_ITER/SQRT_POW10) are 1-byte flags.
;
; Canonical-operand discipline (as in fp_sqrt): every fp_add/fp_sub/fp_mul/
; fp_div operand is either a raw copy of an already-canonical record (a
; MATH_*/HORNER_* cell or a math-coeffs.inc constant, emitted with guard=0)
; or a fresh widen_fac_to of the previous op's FAC result, never the raw
; post-op ARGA guard bytes.
;
; Resident-ABI surface: as above, plus RAM (ARGA/ARGB/FAC/MATH_*/HORNER_*).
; Clobbers A, B, C, D, E, H, L (as the routines it calls).
; =============================================================================

; --- fat_copy18 and the cpy_* entries live in fp_sqrt.asm ------------------

; --- fp_poly_horner: HL -> a count-prefixed coeff table (`db n`, then n -----
; 18-byte FPCONST-shaped records, HIGH-order first c[n-1]..c[0]); "g" must
; already be canonical in HORNER_G. Returns FAC (a canonical copy is also left
; in HORNER_ACC) := Sigma c[i]*g^i by Horner's method: acc:=c[top]; for each
; lower i, acc:=acc*g+c[i]. Tenant-local (not resident-ABI).
;
; HORNER_CNT/HORNER_PTR hold the loop count and table pointer because B/H/L
; are clobbered by the fp_mul/fp_add calls in the loop body.
;
; n=1: FAC is still correct (the final pack re-derives it from HORNER_ACC),
; but no fp_add runs, so FACTYP is not refreshed; a 1-term caller that needs
; FACTYP must set it itself (ATN's n=9 loop runs fp_add, which sets it to 8).
;
; Clobbers A, B, C, D, E, H, L.
fp_poly_horner:
                ld      a,(hl)              ; n := term count
                inc     hl
                dec     a                   ; remaining lower-order terms
                ld      (HORNER_CNT),a
                call    cpy_to_r    ; acc := c[top] (canonical, guard=0);
                                            ; the ldir leaves HL = c[top]+18
                ld      (HORNER_PTR),hl     ; advance past c[top]
fph_loop:
                ld      a,(HORNER_CNT)
                or      a
                jr      z,fph_done          ; no more terms -- acc stands
                ; --- acc := acc*g ---------------------------------------
                call    cpy_r_arga  ; ARGA := acc
                call    cpy_x_argb  ; ARGB := g (HORNER_G = SQRT_X)
                call    fp_mul              ; FAC/ARGA := acc*g (rounded)
                call    widen_to_arga
                call    cpy_to_r    ; acc := acc*g
                ; --- acc := acc + c[i] -----------------------------------
                call    cpy_r_arga  ; ARGA := acc
                ld      hl,(HORNER_PTR)
                call    cpy_argb    ; ARGB := c[i] (raw table copy)
                ld      (HORNER_PTR),hl     ; advance the table pointer (the
                                            ; ldir left HL = c[i]+18)
                call    fp_add              ; FAC/ARGA := acc + c[i] (rounded)
                call    widen_to_arga
                call    cpy_to_r    ; acc := acc + c[i]
                ; --- decrement remaining count ----------------------------
                ld      a,(HORNER_CNT)
                dec     a
                ld      (HORNER_CNT),a
                jr      fph_loop
fph_done:
                call    cpy_r_arga  ; ARGA := final acc (canonical)
                jp      arga_pack_fac       ; tail: FAC := acc

; --- fat_zero: FAC := ATN or SQR of a zero x, the double the VG-8020 returns -
; for it. FAC and FACTYP still hold the argument as evaluated. A single whose exponent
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

; --- fp_atan: ARGA (already-widened FPNUM, dig[14]=0 fresh) -> FAC (double) --
; Total function: every exit is a plain `ret`, no status byte. Compute-only:
; FAC is correct on every path (a zero x writes FAC directly, fat_zero), but
; FACTYP and DE are not touched (flt_to_int16 is not in the imported
; resident-ABI surface); evmc_atn sets FACTYP:=8 and refreshes DE after a
; successful return.
fp_atan:
                ld      a,(FACTYP)
                cp      4
                jr      nz,fat_nzt
                ld      a,(FAC)
                cp      $80
                jr      z,fat_zero          ; a signed exponent-0 single is a zero
fat_nzt:
                ld      hl,ARGA+FPNUM_DIG
                call    dig15_iszero
                jr      z,fat_zero          ; x==0: a zero double, exact

                ; --- step 1: sign-fold (atan is odd) ------------------------
                ld      a,(ARGA+FPNUM_SIGN)
                ld      (MATH_SIGN),a       ; s := sign(x)
                call    cpy_arga_y  ; MATH_A := x (full copy incl. s)
                xor     a
                ld      (MATH_A+FPNUM_SIGN),a   ; MATH_A := |x| (a >= 0 now)

                ; --- step 2: reduction 1 -- |x|>1 -> a:=1/a -----------------
                ld      (MATH_RECIP),a      ; default: no reduction-1 (A = 0)
                call    cpy_y_arga  ; ARGA := a
                call    one_to_argb         ; ARGB := 1.0 (clean)
                call    fp_cmp              ; A=cmp(a,1)
                cp      4
                jr      nz,fat_r1_done      ; a<=1 -> skip
                ld      a,1
                ld      (MATH_RECIP),a
                call    cpy_y_argb  ; ARGB := a (denominator)
                call    one_to_arga         ; ARGA := 1.0 (numerator)
                call    fp_div              ; FAC/ARGA := 1/a (rounded)
                call    widen_to_arga
                call    cpy_to_y    ; MATH_A := new a = 1/a_old
fat_r1_done:

                ; --- step 3: reduction 2 -- a>BREAK -> the tan-half-angle ---
                ; substitution a := (a*SQRT3-1)/(a+SQRT3)
                xor     a
                ld      (MATH_BREAK),a      ; default: no reduction-2
                call    cpy_y_arga  ; ARGA := a
                ld      hl,BREAK
                call    cpy_argb    ; ARGB := BREAK (canonical const)
                call    fp_cmp              ; A=cmp(a,BREAK)
                cp      4
                jr      nz,fat_r2_done      ; a<=BREAK -> skip
                ld      a,1
                ld      (MATH_BREAK),a
                ; numerator := a*SQRT3 - 1
                call    cpy_y_arga  ; ARGA := a
                ld      hl,SQRT3
                call    cpy_argb    ; ARGB := SQRT3
                call    fp_mul              ; FAC/ARGA := a*SQRT3
                call    widen_to_arga       ; ARGA := clean widen
                call    one_to_argb         ; ARGB := 1.0
                call    fp_sub              ; FAC/ARGA := a*SQRT3 - 1
                call    widen_to_arga
                call    cpy_to_x    ; MATH_T := numerator (persistent)
                ; denominator := a + SQRT3
                call    cpy_y_arga  ; ARGA := a (original, untouched)
                ld      hl,SQRT3
                call    cpy_argb    ; ARGB := SQRT3
                call    fp_add              ; FAC/ARGA := a + SQRT3
                call    widen_to_arga
                call    cpy_argb    ; ARGB := denominator
                call    cpy_x_arga  ; ARGA := numerator
                call    fp_div              ; FAC/ARGA := numerator/denom
                call    widen_to_arga
                call    cpy_to_y    ; MATH_A := new a
fat_r2_done:

                ; --- step 4: core -- g:=a*a; P:=horner(g); r:=a*P -----------
                call    cpy_y_arga  ; ARGA := a
                call    cpy_y_argb  ; ARGB := a
                call    fp_mul              ; FAC/ARGA := a*a = g
                call    widen_to_arga
                call    cpy_to_x    ; HORNER_G := g (MATH_T retired)

                ld      hl,ATAN_COEF
                call    fp_poly_horner      ; FAC/ARGA := P(g)
                call    widen_to_arga
                call    cpy_to_x    ; MATH_T := P (persistent)

                call    cpy_y_arga  ; ARGA := a
                call    cpy_x_argb  ; ARGB := P
                call    fp_mul              ; FAC/ARGA := a*P = r
                call    widen_to_arga
                call    cpy_to_r    ; MATH_R := r (persistent)

                ; --- step 5: reconstruct ------------------------------------
                ld      a,(MATH_BREAK)
                or      a
                jr      z,fat_no_break
                call    cpy_r_arga  ; ARGA := r
                ld      hl,PI_6
                call    cpy_argb    ; ARGB := PI_6
                call    fp_add              ; FAC/ARGA := r + PI_6
                call    widen_to_arga
                call    cpy_to_r    ; MATH_R := updated r
fat_no_break:
                ld      a,(MATH_RECIP)
                or      a
                jr      z,fat_no_recip
                ld      hl,PI_2
                call    cpy_arga    ; ARGA := PI_2
                call    cpy_r_argb  ; ARGB := r
                call    fp_sub              ; FAC/ARGA := PI_2 - r
                call    widen_to_arga
                call    cpy_to_r    ; MATH_R := updated r
fat_no_recip:
                ; --- apply sign, pack FAC ------------------------------------
                call    cpy_r_arga  ; ARGA := final magnitude r
                ld      a,(MATH_SIGN)
                ld      (ARGA+FPNUM_SIGN),a ; r > 0 here (x<>0), so a direct
                                            ; sign overwrite is safe
                jp      arga_pack_fac       ; tail: FAC := signed result
