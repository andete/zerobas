; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; =============================================================================
; fp_rnd -- RND(x). Current design: docs/mathpack.md §7; the bare § numbers
; below are docs/archive/spec-basic-mathpack-slice2.md's (§15).
; RND is a pseudo-random generator whose contract is sequence
; reproducibility, so the target is bit-for-bit identity with the reference
; (a program that reseeds with RND(-k) must read the same numbers), not a
; bounded-deviation envelope. That is achievable because the recurrence is
; exact integer arithmetic mod 1e14.
;
; Model (§15.1, characterized black-box on the VG-8020, 19 anchors plus a
; 20000-state sweep checked bit-for-bit in tools/sim_math_chain.py
; rnd_validate): state S is a 14-digit decimal integer in [0,1e14);
; advance(S) := (A*S + C) mod 1e14, A=21132486540519, C=14389820420821,
; S0=40649651372358 (the power-on/NEW/CLEAR/RUN seed, set by clear_vars in
; basic/vars.asm).
;   RND(x>0): S := advance(S), return S*1e-14 (the value of x is ignored).
;   RND(0):   return S*1e-14, no advance.
;   RND(x<0): S := advance(mant14), return S*1e-14, where mant14 is x's
;             14 digits read as a 14-digit integer (exponent and
;             sign ignored, hence RND(-1)=RND(-0.001)=RND(-1E9)).
; Always returns a double; evmc_rnd (basic/expr.asm) sets FACTYP:=8 as well. No
; domain errors.
;
; The product is mul_digits' (basic/dacmath.asm), fp_mul's own digit multiply:
; all 28 digits, of which the low 14 are the product mod 1e14.
;
; Reached from basic/expr.asm through the overflow ROM page-1 table
; (`jp fp_rnd`, OVF_IDX_RND).
;
; RAM (§15.3). RND_SEED (basic/sysvars.inc) is the only persistent cell: the
; state must survive arbitrary statements between calls. It is RNDX+1
; ($F858..$F85E), inside the published RNDX cell: 14 digits, packed, MSD first.
; Clobbers A, B, C, D, E, H, L, ARG.
;
; PROVENANCE: A/C/S0 were recovered purely black-box (observing the VG-8020's
; RND output and fitting the LCG recurrence), admissible per §4.2, the same
; footing as the division characterization; no MSX ROM disassembly
; (PROVENANCE.md).
; =============================================================================

; --- fp_rnd: DAC (x, a double) -> FAC (double, S*1e-14 in [0,1)) --------
fp_rnd:
                ld      a,(DAC)
                or      a
                jp      m,frnd_advance      ; RND(x<0): x's own digits are the state
                jr      z,frnd_output       ; RND(0): the current state again
                call    rnd_seed_fac
frnd_advance:
                ld      hl,RND_A
                call    ld_arg
                call    mul_digits
                ld      hl,RND_C+6          ; seed := the product's low half + C, mod 1e14
                ld      de,MP_ACC+13
                ld      b,7
                or      a
frnd_add:
                ld      a,(de)
                adc     a,(hl)
                daa
                ld      (de),a
                dec     de
                dec     hl
                djnz    frnd_add
                ld      hl,MP_ACC+7
                ld      de,RND_SEED
                ld      c,7                 ; B = 0 from the loop
                ldir
; --- frnd_output: RND_SEED -> FAC, normalised --------------------------------
frnd_output:
                call    rnd_seed_fac
frnd_norm:
                ld      a,(FAC+1)
                cp      $10
                ret     nc                  ; the first digit is not 0
                ld      hl,FAC
                dec     (hl)
                ld      a,(hl)
                cp      64-14
                jp      z,raf_zero_ok       ; all 14 digits are 0
                ld      hl,FAC+7
                ld      b,7
                xor     a
frnd_up:
                rld                         ; one digit up
                dec     hl
                djnz    frnd_up
                jr      frnd_norm

; rnd_seed_fac: FAC := the state * 1e-14 as a double, leading zeros and all.
; Clobbers A, BC, DE, HL.
rnd_seed_fac:
                ld      a,8
                ld      (FACTYP),a
                ld      hl,RND_SEED
                ld      de,FAC
                ld      a,64
                ld      (de),a
                inc     de
                ld      bc,7
                ldir
                ret

; The constants of advance(S), MSD first: A as a double, whose lead byte nothing reads.
RND_A:          db      $40,$21,$13,$24,$86,$54,$05,$19
RND_C:          db      $14,$38,$98,$20,$42,$08,$21
