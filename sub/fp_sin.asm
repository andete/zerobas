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
;   TAN := SIN / COS, and a COS of exactly 0 is Overflow (FPERR 1)
;
; This fits all 19 measured VG-8020 rows (1E10..1E38, the 5E13/7E13 TAN-Overflow
; edge, both signs, SIN(1000), COS(pi/2)'s -6.2831853071796E-14). The only
; remaining difference is the polynomial: up to ~2 units in the 14th digit,
; since the reference's own coefficients are out of reach by construction.
;
; sn_kernel turns a turns value s into sin(2pi*s): f := frac|s|, n := round(4f),
; d := 4*(f - n/4) (exact: no digit of f is lost, so a result near a half or
; whole turn keeps f's last digits as the reference does), r := d*HALF_PI in
; [-pi/4, pi/4], sin(r) = r*S(r^2),
; cos(r) = C(r^2) (own deg-6 decimal-minimax polys), then sc_select(n & 3, plus
; 2 for a negative s). A |s| >= 1E13 has no fraction digit left -> 0 directly.
; SIN and COS each run it once; TAN runs it twice (x waits on the stack).
;
; Reached from basic/expr.asm (evmc_sin/evmc_cos/evmc_tan) via subrom_call.
; Reuses fp_sqrt.asm's fat_copy18, cpy_* entries and fsq_mk_small, fp_atan.asm's
; fp_poly_horner and math-coeffs.inc's SIN_COEF/COS_COEF/INV_TWO_PI/HALF_PI.
;
; Every path ends in a plain `ret` with no status byte in A (A does not survive
; the CALSLT); the one error, TAN's Overflow, is the deferred FPERR the caller
; raises. Compute-only: FAC is set, FACTYP/DE are each evmc_* stub's job.
;
; Zero-safe pack: arga_pack_fac requires a nonzero ARGA_DIG, and SIN(0),
; COS(pi/2-ish) and every |s| >= 1E13 produce an exact 0 -- packed directly
; that is a non-canonical $40 lead byte. fsc_pack_arga guards both SIN and COS;
; TAN ends in fp_div, which already carries the guard.
;
; RAM: only the MATH_*/HORNER_*/SQRT_* aliases (basic/sysvars.inc): MATH_A/
; MATH_T/HORNER_G/MATH_R/HORNER_ACC as EXP/LOG/ATN use them; MATH_J (=SQRT_POW10)
; holds quad; MATH_N (=SQRT_K) the wrapper's x-sign byte, which sn_kernel never
; touches. TAN's 18-byte x stash is on the stack; the MW_HOST area has no 18 B
; left.
;
; Canonical-operand discipline: every fp_add/fp_sub/fp_mul/fp_div operand is
; either a raw copy of an already-canonical record (a MATH_*/HORNER_* cell, a
; math-coeffs.inc constant, or the hand-built 0.5/0.0/1.0 inline records, all
; guard=0) or a fresh widen_fac_to of the immediately preceding op's FAC result
; -- never the raw post-op ARGA guard bytes directly.
;
; Resident-ABI surface: fp_add/fp_sub/fp_mul/fp_div/dig15_iszero/arga_pack_fac/
; widen_fac_to/widen_uint_to (sub/basic-resident-abi.inc) + RAM (ARGA/ARGB/FAC/
; MATH_*/HORNER_*). Clobbers A, B, C, D, E, H, L.
; =============================================================================

; --- sc_select: A=q (0..3), HL=target FPNUM address (ARGA or ARGB) --------
; source := (q&1==0) ? MATH_A(sv) : MATH_R(cv); copy source->target (18
; bytes); if q&2 set -> flip target's sign byte in place (exact negate, the
; record stays canonical). q survives in A: fat_copy18 never touches A.
; Clobbers A, B, C, D, E, H, L.
; Evidence: evidence/tanbig_model.py.
sc_select:
                ex      de,hl               ; DE := target address (was HL)
                bit     0,a
                jr      nz,scs_cv
                ld      hl,MATH_A           ; source := sv
                jr      scs_copy
scs_cv:
                ld      hl,MATH_R           ; source := cv
scs_copy:
                push    de                  ; target's original address (ldir
                                            ; advances DE past it)
                call    fat_copy18          ; target := source (18-byte copy)
                pop     hl                  ; HL := target address; A = q
                and     2
                ret     z
                ld      a,(hl)
                xor     $80
                ld      (hl),a              ; flip target's sign byte
                ret

; --- fsc_pack_arga: shared zero-safe FAC-pack tail for fp_sin/fp_cos -------
; IN: ARGA holds the final (possibly sign-flipped) magnitude. Zero -> FAC:=0
; directly; nonzero -> arga_pack_fac. Clobbers A, B, C, D, E, H, L.
fsc_pack_arga:
                ld      hl,ARGA+FPNUM_DIG
                call    dig15_iszero
                jr      z,fsc_pack_zero
                jp      arga_pack_fac       ; tail
fsc_pack_zero:
                xor     a
                ld      (FAC),a
                ret

; --- tn_turns: ARGA (widened x) -> ARGA := t = |x|*INV_TWO_PI, canonical ---
; The product is rounded to 14 digits by fp_mul; the later quantisation (SIN 0
; from 1E13, COS 0 from 7E13) is this product losing its fraction digits.
tn_turns:
                xor     a
                ld      (ARGA+FPNUM_SIGN),a ; ARGA := |x|
                ld      hl,INV_TWO_PI
                call    cpy_argb            ; ARGB := 1/(2pi)
                call    fp_mul              ; FAC/ARGA := |x|/(2pi) = t
                jp      widen_to_arga       ; tail

; --- cs_turns: ARGA (widened x) -> ARGA := 0.25 - t, canonical ---------------
; COS(x) = sin(2pi*(0.25 - t)), the 14-digit difference taken before the
; fraction (that rounding makes COS(1E13) .951 and COS(7E13) 0 on the
; reference). COS is even: tn_turns already took |x|.
cs_turns:
                call    tn_turns            ; ARGA := t
                ld      hl,ARGA
                call    cpy_argb            ; ARGB := t
                ld      hl,ARGA
                ld      de,0
                ld      a,2
                call    fsq_mk_small        ; ARGA := 0.2
                ld      a,5
                ld      (ARGA+FPNUM_DIG+1),a    ; ARGA := 0.25
                call    fp_sub              ; FAC/ARGA := 0.25 - t
                jp      widen_to_arga       ; tail

; --- sn_kernel: ARGA (widened turns s, either sign) -> ARGA := sin(2pi*s) ---
; Compute-only; the caller packs (fsc_pack_arga) or divides (fp_tan). MATH_N
; is never touched (the wrappers' x-sign stash).
;   1. quad := 2 if s<0 (sin(-2pi*a) = sin(2pi*a + pi)); a := |s|.
;   2. a >= 1E13 (dexp >= 14): every digit is an integer digit -> 0.
;   3. f := a - int(a) (int = a with dig[dexp..14] zeroed; a<1 -> f = a).
;   4. q := 4f in [0,4), rounded; n := floor(q+0.5) in 0..4; quad := (quad+n)&3.
;   5. d := 4*(f - n/4), both steps exact; r := d*HALF_PI in [-pi/4, pi/4];
;      sv = r*S(r^2), cv = C(r^2).
;   6. ARGA := sc_select(quad): sin(n*pi/2 + r).
sn_kernel:
                ld      a,(ARGA+FPNUM_SIGN)
                rlca
                add     a,a                 ; $80 -> 2, 0 -> 0
                ld      (MATH_J),a          ; quad := 2 for a negative s
                xor     a
                ld      (ARGA+FPNUM_SIGN),a ; ARGA := a = |s|

                ; --- steps 2-3: f := frac(a) --------------------------------
                ld      a,(ARGA+FPNUM_DEXP) ; dexp (low byte; widen's +-64)
                or      a
                jp      m,snk_have_f        ; a < 0.1: f = a
                jr      z,snk_have_f        ; a < 1 (or a = 0): f = a
                cp      14
                jp      p,snk_zero          ; a >= 1E13: an integer
                push    af
                ld      hl,ARGA
                call    cpy_argb            ; ARGB := a
                pop     af
                ld      e,a
                ld      d,0
                ld      hl,ARGB+FPNUM_DIG
                add     hl,de               ; HL -> dig[dexp]
                neg
                add     a,15
                ld      b,a                 ; B := 15-dexp (digits + guard)
                xor     a
snk_trunc:
                ld      (hl),a
                inc     hl
                djnz    snk_trunc           ; ARGB := int(a)
                call    fp_sub              ; FAC/ARGA := a - int(a) = f
                call    widen_to_arga
snk_have_f:
                ; --- step 4: q := 4f; n; quad ------------------------------
                call    cpy_arga_y          ; MATH_A := f
                call    snk_by4             ; FAC/ARGA := 4f = q, rounded: it only
                                            ; picks n
                ld      hl,ARGB
                ld      de,0
                ld      a,5
                call    fsq_mk_small        ; ARGB := 0.5
                call    fp_add              ; FAC/ARGA := q + 0.5 = q'
                call    widen_to_arga
                ld      a,(ARGA+FPNUM_DEXP)
                dec     a
                ld      a,0
                jr      nz,snk_n            ; q' < 1: n = 0
                ld      a,(ARGA+FPNUM_DIG)  ; q' in [1,4.5): n = its units digit
snk_n:
                push    af                  ; n (cpy_y_arga's ldir takes BC)
                ld      hl,MATH_J
                add     a,(hl)
                and     3
                ld      (hl),a              ; quad := (quad + n) & 3
                call    cpy_y_arga          ; ARGA := f
                pop     af
                or      a
                jr      z,snk_f4            ; n = 0: f - n/4 = f
                ld      c,a                 ; C := n (fsq_mk_small keeps C)
                ld      hl,ARGB
                ld      de,1
                cp      4
                ld      a,1
                jr      z,snk_n4            ; n = 4: n/4 = 1 (DE = 1, A = 1)
                dec     e                   ; DE := 0: n/4 = 0.25, 0.5 or 0.75
                ld      a,c
                add     a,a
                add     a,a
                add     a,c
                srl     a                   ; A := 5n/2 rounded down: 2, 5, 7
snk_n4:
                call    fsq_mk_small        ; ARGB := n/4's leading digit
                bit     0,c                 ; n odd: a second digit 5 (n = 4 is even)
                jr      z,snk_sub
                ld      a,5
                ld      (ARGB+FPNUM_DIG+1),a    ; .25 / .75
snk_sub:
                call    fp_sub              ; FAC/ARGA := f - n/4 (exact)
                call    widen_to_arga
snk_f4:
                call    snk_by4             ; FAC/ARGA := 4f - n = d, exact: |f - n/4|
                                            ; <= 1/8 keeps 4(f - n/4) within 14 digits
                ; --- step 5: r := d*HALF_PI --------------------------------
                ld      hl,HALF_PI
                call    cpy_argb
                call    fp_mul              ; FAC/ARGA := r
                call    widen_to_arga
                call    cpy_arga_y          ; MATH_A := r
                ld      hl,ARGA
                call    cpy_argb            ; ARGB := r (ARGA still r)
                call    fp_mul              ; FAC/ARGA := r*r = u
                call    widen_to_arga
                call    cpy_to_x            ; HORNER_G := u (=MATH_T)
                ld      hl,SIN_COEF
                call    fp_poly_horner      ; FAC/ARGA := S(u); HORNER_G(u)
                                            ; preserved across the call
                call    widen_to_arga
                call    cpy_argb            ; ARGB := S
                call    cpy_y_arga          ; ARGA := r
                call    fp_mul              ; FAC/ARGA := r*S = sv
                call    widen_to_arga
                call    cpy_to_y            ; MATH_A := sv (r retired)
                ld      hl,COS_COEF
                call    fp_poly_horner      ; FAC/ARGA := C(u), the same u
                call    widen_to_arga
                call    cpy_to_r            ; MATH_R := cv
                ; --- step 6: select -----------------------------------------
                ld      a,(MATH_J)
                ld      hl,ARGA
                jp      sc_select           ; tail: ARGA := sin(n*pi/2 + r)
; snk_by4: FAC/ARGA := ARGA * 4, widened back into ARGA.
snk_by4:
                ld      hl,ARGB
                ld      de,1
                ld      a,4
                call    fsq_mk_small        ; ARGB := 4
                call    fp_mul
                jp      widen_to_arga       ; tail
snk_zero:
                ld      hl,ARGA
                xor     a
                ld      de,0
                jp      widen_uint_to       ; tail: ARGA := 0.0

; --- fp_sin: ARGA (widened x) -> FAC. SIN is odd: the kernel sees t = |x|/2pi
; and the original x-sign is reapplied at the end.
fp_sin:
                ld      a,(ARGA+FPNUM_SIGN)
                ld      (MATH_N),a          ; save x-sign (tn_turns clears it)
                call    tn_turns
                call    sn_kernel           ; ARGA := sin(2pi*t)
                call    fs_resign           ; ... with x's sign
                jp      fsc_pack_arga       ; tail (zero-safe)

; --- fs_resign: flip ARGA's sign when the saved x-sign (MATH_N) is negative.
fs_resign:
                ld      a,(MATH_N)
                or      a
                ret     z
                ld      a,(ARGA+FPNUM_SIGN)
                xor     $80
                ld      (ARGA+FPNUM_SIGN),a
                ret

; --- fp_cos: ARGA (widened x) -> FAC. COS(x) = sin(2pi*(0.25 - t)).
fp_cos:
                call    cs_turns
                call    sn_kernel
                jp      fsc_pack_arga

; --- fp_tan: ARGA (widened x) -> FAC. TAN(x) = SIN(x)/COS(x), each by its own
; reduction as the reference computes them: two kernel runs, so x waits on the
; stack (18 B) while the first owns every MATH_* cell. A COS of exactly 0 is
; Overflow, as on the VG-8020 (TAN(1E38): SIN 0, COS 0, ERR 6) -- FPERR 1,
; raised by the caller like every other deferred numeric error.
fp_tan:
                ld      a,(ARGA+FPNUM_SIGN)
                ld      (MATH_N),a          ; save x-sign
                ld      hl,-FPNUM_SIZE
                add     hl,sp
                ld      sp,hl               ; 18 B reserved
                ex      de,hl
                ld      hl,ARGA
                call    fat_copy18          ; stack := x
                call    tn_turns
                call    sn_kernel
                call    fs_resign           ; ARGA := SIN(x)
                call    ftn_swap            ; stack := SIN(x), ARGA := x
                call    cs_turns
                call    sn_kernel           ; ARGA := COS(x)
                ld      hl,ARGA+FPNUM_DIG
                call    dig15_iszero
                jr      z,ftn_ovf
                ld      hl,ARGA
                call    cpy_argb            ; ARGB := COS(x)
                call    ftn_swap            ; ARGA := SIN(x)
                ld      hl,FPNUM_SIZE
                add     hl,sp
                ld      sp,hl               ; release
                jp      fp_div              ; tail: FAC := SIN/COS
ftn_ovf:
                ld      a,1
                ld      (FPERR),a           ; Overflow
                ld      hl,FPNUM_SIZE
                add     hl,sp
                ld      sp,hl               ; release
                ret

; --- ftn_swap: exchange ARGA with fp_tan's 18 stack bytes (at SP+2 here).
ftn_swap:
                ld      hl,2
                add     hl,sp
                ld      de,ARGA
                ld      b,FPNUM_SIZE
fsw_lp:
                ld      a,(de)
                ld      c,(hl)
                ld      (hl),a
                ld      a,c
                ld      (de),a
                inc     hl
                inc     de
                djnz    fsw_lp
                ret
