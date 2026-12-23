; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause


; =============================================================================
; Clean-room: own design. Where this tenant is reference-identical it is so by
; construction and black-box confirmed: our own reference-identical multiply
; composed in a loop shape pinned by observed outputs, never by reading the
; reference's code. Coefficients: tools/gen_math_coeffs.py, our own fit. Nothing
; here is derived from a disassembly or byte-copy of any reference ROM.
; ---------------------------------------------------------------------------
; fp_pow -- the `^` (power operator) primitive. Current design: docs/mathpack.md
; §5; the bare § numbers below are docs/archive/spec-basic-mathpack-slice2.md's
; (§13.5). combine_pow (basic/float-arith.asm) picks one of two paths and hands
; it in through DE (n) and L (j):
;
;   Int path (j bit 7 clear): y is integer-valued, -32768<=y<=32767.
;   LSB-first square-and-multiply over |y| (n), built from our own
;   fp_mul in the reference's pinned loop shape, black-box confirmed (§13.2).
;   Negative y: the forward power is computed first, then reciprocated with
;   fp_div. The order is observed: `.1^63`=1E-63 but `10^-63` gives Overflow,
;   which reciprocal-first would not.
;
;   Frac path (j bit 7 set): y is fractional, or integer-valued outside
;   int16. EXP(y*LOG(x)) as in math-pack spec §5.1; x>0 is guaranteed by
;   combine_pow's x<0 domain check (Illegal function call, main side).
;   fp_log and fp_exp are direct in-page calls (sub/sub.asm includes fp_atan,
;   fp_exp and fp_log before this file); no nested subrom_call.
;
; Accuracy (§13.2): the positive-y int path is reference-identical, so it
; inherits the reference's own squaring-amplification error (each s:=s*s
; doubles the accumulated relative error; per-row cap `3*2^bitlen(n)` ulp,
; worst measured 353 ulp, 0.46 of cap). Negative y adds one correctly rounded
; fp_div. The frac path's error grows with |t|=|y*log x|: per-row cap
; `12*max(1,|t|)+10` ulp, worst measured 91 ulp at t~=11.3. This is a
; documented bounded deviation (§2 relaxation).
;
; Home: the sub-ROM page-1 island (sub/sub.asm), dispatched from combine_pow
; through subrom_call / SUBROM_ENTRY_BASE_P1+SUBROM_IDX_POW. Compute-only: an
; Overflow, including the frac path's huge-t replica of evmc_exp's coarse check
; (§12.6), is raised here, and every other exit is a plain `ret`. combine_pow reads
; only CF (A is not preserved across CALSLT).
;
; MATH_T holds the running square, MATH_A the product so far while a square is made,
; MATH_X y while LOG runs.
; =============================================================================

; --- fp_pow: DAC = x (a double, not 0; > 0 if j bit 7 is set), ARG = y (a double, not
; 0), DE = n, L = j -> DAC := x^y. Clobbers A, B, C, D, E, H, L, ARG.
; Evidence: tools/sim_math_chain.py.
fp_pow:
                ld      (MATH_N),de
                ld      a,l
                ld      (MATH_J),a
                rla
                jr      c,fp_pow_frac
                ; --- LSB-first square-and-multiply (§13.1 rule 3) ---
                call    dac_to_t            ; s := x
                call    one_to_dac          ; acc := 1, a real one: 1D62^1 needs 1*x
fpw_lp:
                ld      hl,MATH_N+1
                srl     (hl)
                dec     hl
                rr      (hl)
                jr      nc,fpw_no_mul
                call    t_to_arg
                call    fp_mul              ; acc := acc*s
fpw_no_mul:
                ld      hl,(MATH_N)
                ld      a,h
                or      l
                jr      z,fpw_done
                call    dac_to_a
                call    t_to_dac
                call    dac_sq
                call    dac_to_t            ; s := s*s
                call    a_to_dac
                jr      fpw_lp
fpw_done:
                ld      a,(MATH_J)
                or      a
                ret     z
                ld      a,(DAC)             ; y < 0: 1/acc
                or      a
                jr      z,fpwf_overflow     ; of an underflowed 0 (.5^-2000)
                call    dac_to_arg
                call    one_to_dac
                jp      fp_div
fp_pow_frac:
                ; --- EXP(y*LOG(x)) (§13.1 rule 4) ---
                ld      hl,ARG
                ld      de,MATH_X
                call    cpy8
                call    fp_log
                ld      hl,MATH_X
                call    mul_k               ; t
                ld      a,(DAC)
                and     $7F
                cp      68
                jr      nc,fpwf_huge        ; |t| >= 1000: evmc_exp's coarse check (§12.6)
                call    fp_exp
                ld      a,(DAC)             ; a zero e^t is 8 zero bytes for `^`: fp_exp's
                or      a                   ; zero with e^t's digits is EXP's alone
                ret     nz
                jp      raf_zero_ok
fpwf_huge:
                ld      a,(DAC)
                rla
                jp      c,raf_zero_ok       ; t <= -1000: 0, no error, as EXP(-huge)
fpwf_overflow:
                ld      a,6
                jp      raise_now
