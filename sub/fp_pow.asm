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
; it in through MATH_N/MATH_J:
;
;   Int path (MATH_J bit7 clear): y is integer-valued, -32768<=y<=32767.
;   LSB-first square-and-multiply over |y| (n in MATH_N), built from our own
;   fp_mul in the reference's pinned loop shape, black-box confirmed (§13.2).
;   Negative y: the forward power is computed first, then reciprocated with
;   fp_div. The order is observed: `.1^63`=1E-63 but `10^-63` gives Overflow,
;   which reciprocal-first would not.
;
;   Frac path (MATH_J bit7 set): y is fractional, or integer-valued outside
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
; through subrom_call / SUBROM_ENTRY_BASE_P1+SUBROM_IDX_POW. Compute-only:
; every disposition, including the frac path's huge-|t| overflow/underflow
; replica of evmc_exp's coarse check (§12.6), goes through FPERR alone, since
; combine_pow reads only CF (A is not preserved across CALSLT). Every exit is
; a plain `ret`.
;
; RAM (§13.5; only the MATH_*/HORNER_* and SQRT_* aliases of basic/sysvars.inc):
;   int path: SQRT_X := s (the running square), SQRT_Y := acc stash across
;   the squaring mul, MATH_N := n (consumed bit by bit, dead once 0), MATH_J
;   bit0 read once at fpw_done (y negative). fp_mul/fp_div touch none of
;   these; SQR/ATN/EXP/LOG/POW never run concurrently.
;
;   frac path: y (ARGB at entry) must survive the whole `call fp_log`, but
;   fp_log and fp_exp both clobber SQRT_X, SQRT_Y and FOUTBUF (=SQRT_R=
;   HORNER_ACC, via their Horner call), so no persistent FPNUM cell is free.
;   This departs from the §13.5 pseudocode, which copies y to FOUTBUF. y is
;   stashed on the machine stack instead (18 bytes, 9 word pairs): no new RAM,
;   and safe because fp_log is stack-balanced. MATH_J is read once at entry
;   (fp_exp/fp_log clobber it: it aliases their m/j).
;
; Canonical operands: fp_mul/fp_div never read an operand's guard digit
; (index 14; only fp_add/fp_sub alignment does, via dig15_shr/dig15_shl), but
; every fp_mul in the int loop is still followed by `ld hl,ARGA / call
; widen_fac_to`. An underflowing fp_mul aborts silently (check_preexp_bounds'
; cpb_abort -> raf_zero_ok, no FPERR): FAC := 0 but ARGA keeps the stale
; pre-multiply operand. Copying ARGA directly would keep reusing the last
; nonzero value (`0.5^2000` printed 2.4308653429145E-63 instead of 0), so ARGA
; is re-derived from FAC, which is always right. The frac path does the same
; for the one fp_mul between fp_log and fp_exp.
;
; Resident-ABI surface: fp_mul, fp_div, widen_fac_to, widen_uint_to,
; dig15_iszero (plus whatever fp_log/fp_exp already import), a subset of the
; existing imports; `make subrom-closure-check` re-audits it.
; =============================================================================

; --- fp_pow: ARGA=x (widened, x!=0, x>0 if MATH_J bit7 set), ARGB=y (widened, ---
; y!=0), MATH_N/MATH_J as combine_pow set them -> FAC (double). Both guarantees
; come from combine_pow's classification. Every exit is a plain `ret`.
; Evidence: tools/sim_math_chain.py.
fp_pow:
                ld      (MATH_N),de         ; n and j arrive in DE / L
                ld      a,l                 ; combine_pow cannot store them:
                ld      (MATH_J),a          ; the cells are math_wrap's saved host
                bit     7,a
                jr      nz,fp_pow_frac

; --- int path: LSB-first square-and-multiply (§13.1 rule 3) ---
; After each fp_mul, ARGA is re-derived from FAC: an underflow abort zeroes FAC
; but leaves ARGA stale (see the header).
                call    cpy_arga_x    ; s := x
                call    one_to_arga         ; acc := 1.0 (a real one: 1D62^1 needs acc=1*x)
fpw_lp:
                ld      hl,(MATH_N)
                bit     0,l
                jr      z,fpw_no_mul
                call    cpy_x_argb  ; ARGB := s; acc := acc*s
                call    fp_mul
                ld      a,(FPERR)
                or      a
                ret     nz                  ; overflow: FPERR/FAC set by fp_mul
                call    widen_to_arga       ; re-derive ARGA from FAC
fpw_no_mul:
                ld      hl,(MATH_N)
                srl     h                   ; MATH_N is 16-bit: srl high, rr low
                rr      l
                ld      (MATH_N),hl
                ld      a,h
                or      l
                jr      z,fpw_done
                call    cpy_arga_y  ; stash acc
                call    cpy_x_arga
                call    cpy_x_argb  ; ARGA/ARGB := s; s := s*s
                call    fp_mul
                ld      a,(FPERR)
                or      a
                ret     nz                  ; overflow: FPERR/FAC set by fp_mul
                call    widen_to_arga
                call    cpy_to_x
                call    cpy_y_arga
                jr      fpw_lp
fpw_done:
                ld      a,(MATH_J)
                bit     0,a
                ; Positive y: FAC already holds acc, since the last fp_mul before any
                ; exit is the acc-multiply (only n==1 shifts to 0, and its bit0 is set).
                ; arga_pack_fac is not used: it packs sign|dexp from ARGA even for an
                ; all-zero mantissa (`0.5^2000` underflow), giving a non-canonical lead
                ; byte instead of zero.
                ret     z
                ld      hl,ARGA+FPNUM_DIG   ; acc underflowed to zero: no reciprocal
                call    dig15_iszero
                jr      z,fpw_recip_zero
                ld      hl,ARGA
                call    cpy_argb    ; ARGB := p (acc)
                call    one_to_arga         ; ARGA := 1.0
                ; Tail jp, not arga_pack_fac: fp_div's overflow abort sets FAC := 0
                ; without touching ARGA (still the numerator 1.0), so re-packing from
                ; ARGA would overwrite the Overflow result with 1.0.
                jp      fp_div              ; FAC := 1/p, correctly rounded
fpw_recip_zero:                             ; reciprocal of underflowed 0 = Overflow
                jr      fpwf_overflow       ; (pinned: .5^-2000); same `ld a,1 / penderr_set` tail

; --- frac path: EXP(y*LOG(x)) (§13.1 rule 4) ---
; y (ARGB) is stashed on the machine stack across `call fp_log`; a RAM-cell
; stash is unsafe because fp_log's Horner call clobbers the only spare FPNUM
; cell.
fp_pow_frac:
                ld      hl,ARGB+17
                ld      b,9
fpwf_save:
                ld      e,(hl)
                dec     hl
                ld      d,(hl)
                dec     hl
                push    de
                djnz    fpwf_save
                call    fp_log              ; ARGA/FAC := ln(x)
                ld      hl,ARGB
                ld      b,9
fpwf_restore:
                pop     de
                ld      (hl),d
                inc     hl
                ld      (hl),e
                inc     hl
                djnz    fpwf_restore        ; ARGB := y (restored)
                ; fpwf_save pushes 9 words, fpwf_restore pops 9
                ; z80flow: depth 0
                call    fp_mul              ; FAC/ARGA := ln(x)*y = t
                ld      a,(FPERR)
                or      a
                ret     nz                  ; FAC/FPERR set by fp_mul
                ; t must be re-widened from FAC: fp_mul's zero-product path leaves a
                ; stale dexp in ARGA (ln(1)*123456789=0 leaves dexp 8), which the
                ; dexp>=4 test below would misread as huge and raise Overflow for `1^y`.
                call    widen_to_arga       ; canonical t
                ld      a,(ARGA+FPNUM_DEXP) ; low byte, signed; canonical dexp fits -64..63
                sub     4
                jp      p,fpwf_huge         ; dexp>=4 <=> |t|>=1000: evmc_exp's coarse check (§12.6)
                call    fp_exp              ; FAC := e^t
                ; A zero e^t is 8 zero bytes for `^`: fp_exp's exponent-0 result
                ; with e^t's digits (e^t in [1E-65, 1E-64)) is EXP's, measured on
                ; the keyword only.
                ld      a,(FAC)
                or      a
                ret     nz
                ld      hl,FAC+1
                ld      b,7
fpwf_z:
                ld      (hl),a
                inc     hl
                djnz    fpwf_z
                ret
fpwf_huge:
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                jr      z,fpwf_overflow
                xor     a
                ld      (FAC),a             ; t <= -1000: e^t underflows to 0
                ret                         ; (no error, as EXP(-huge))
fpwf_overflow:
                ld      a,1
                jp      penderr_set         ; t >= 1000: e^t overflows (penderr_set keeps every register)
