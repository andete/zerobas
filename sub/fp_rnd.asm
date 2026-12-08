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
;   RND(x<0): S := advance(mant14), return S*1e-14, where mant14 is ARGA's
;             14 mantissa digit slots read as a 14-digit integer (dexp and
;             sign ignored, hence RND(-1)=RND(-0.001)=RND(-1E9)).
; Always returns a double; evmc_rnd (basic/expr.asm) sets FACTYP:=8. No
; domain errors.
;
; This tenant uses no resident fp op: advance needs the LOW 14 digits of
; A*S+C (A*S is ~2e27), while fp_mul keeps the HIGH 14 digits. It is a
; dedicated 14-digit BCD schoolbook multiply-add, little-endian (index
; 0=units), mirroring rnd_advance_bcd in tools/sim_math_chain.py (same loop
; structure, same drop-the-overflow-digit rule, same final ripple-carry +C).
; Every other digit array here (ARGA_DIG, RND_STATE) is MSD-first
; (dig[0] = most significant), so the little-endian working copies
; (RND_LE/RND_ACCLE) are made and read back with rnd_reverse14.
;
; Reached from basic/expr.asm through the sub-ROM page-1 table
; (`jp fp_rnd`, SUBROM_IDX_RND). Compute-only: leaves FAC correct but does
; not touch FACTYP/DE. Resident-ABI surface: dig15_iszero and arga_pack_fac
; only (sub/basic-resident-abi.inc).
;
; RAM (§15.3/§15.4). RND_SEED (basic/sysvars.inc) is the only persistent
; cell: the state must survive arbitrary statements between calls. It is
; RNDX+1 ($F858..$F85E), inside the published RNDX cell. RND_STATE/RND_LE/RND_ACCLE/
; RND_I/RND_J/RND_IJ/RND_AJ/RND_CARRY/RND_K are transient aliases over dead
; scratch (MATH_A/MATH_T/MULPROD); nothing here calls a resident fp op that
; could recurse into it.
; Clobbers A, B, C, D, E, H, L.
;
; PROVENANCE: A/C/S0 were recovered purely black-box (observing the VG-8020's
; RND output and fitting the LCG recurrence), admissible per §4.2, the same
; footing as the division characterization; no MSX ROM disassembly
; (PROVENANCE.md).
; =============================================================================

; --- rnd_digmul: B=d1 (0-9), C=d2 (0-9) -> A := d1*d2 (0..81). -------------
; Repeated add (at most 9 passes). Clobbers A, B.
rnd_digmul:
                ld      a,b
                or      a
                ret     z                   ; d1=0: A=0 (flags as `xor a` left them)
                xor     a
rdm_lp:
                add     a,c
                djnz    rdm_lp
                ret

; --- rnd_reverse14: HL=src (14B), DE=dst (14B, a distinct buffer) -----------
; dst[i] := src[13-i]. Self-inverse; used both ways (MSD-first -> little-endian
; before the multiply-add, and back after). Clobbers A, B, C, HL, DE.
rnd_reverse14:
                ld      bc,13
                add     hl,bc               ; HL := src+13 (descending read pointer)
                ld      b,14
rr14_lp:
                ld      a,(hl)
                ld      (de),a
                dec     hl
                inc     de
                djnz    rr14_lp
                ret

; --- rnd_unpack_seed: RND_SEED (7B packed BCD, MSD-first) -> RND_STATE ------
; (14B unpacked digits 0-9, MSD-first). Clobbers A, B, C, D, E, H, L.
rnd_unpack_seed:
                ld      hl,RND_SEED
                ld      de,RND_STATE
                ld      b,7
runp_lp:
                ld      a,(hl)
                ld      c,a
                and     $F0
                rrca
                rrca
                rrca
                rrca                        ; A := high nibble (first digit)
                ld      (de),a
                inc     de
                ld      a,c
                and     $0F                 ; A := low nibble (second digit)
                ld      (de),a
                inc     de
                inc     hl
                djnz    runp_lp
                ret

; --- rnd_pack_seed: RND_STATE (14B unpacked, MSD-first) -> RND_SEED (7B) -----
; Inverse of rnd_unpack_seed. Clobbers A, B, D, E, H, L.
rnd_pack_seed:
                ld      hl,RND_STATE
                ld      de,RND_SEED
                ld      b,7
rpk_lp:
                ld      a,(hl)
                add     a,a
                add     a,a
                add     a,a
                add     a,a                 ; A := digit0<<4
                inc     hl
                or      (hl)                ; | digit1
                inc     hl
                ld      (de),a
                inc     de
                djnz    rpk_lp
                ret

; --- rnd_advance_bcd_le: RND_ACCLE := (RND_LE*RND_A_LE + RND_C_LE) mod 1e14 -
; (all 14B unpacked, little-endian, index 0=units; §15.2). For each multiplier
; digit A[j] (weight 10^j), multiply the whole S by it with a running carry and
; add into the accumulator shifted by j places; digits landing at index >=14
; are dropped (mod 1e14). Then C is added with a ripple carry, the final carry
; dropped likewise. RND_I/RND_J/RND_IJ/RND_AJ/RND_CARRY hold the loop state
; across the rnd_digmul call. Clobbers A, B, C, D, E, H, L.
rnd_advance_bcd_le:
                ; acc := 0
                ld      hl,RND_ACCLE
                ld      b,14
                xor     a
rabl_zero:
                ld      (hl),a
                inc     hl
                djnz    rabl_zero
                ; for j := 0 to 13 (A = 0 still)
                ld      (RND_J),a
rabl_jloop:
                ld      a,(RND_J)
                cp      14
                jr      nc,rabl_jdone
                ld      hl,RND_A_LE
                ld      e,a
                ld      d,0
                add     hl,de
                ld      a,(hl)              ; A[j]
                or      a
                jr      z,rabl_jnext        ; A[j]=0 -> no contribution, skip
                ld      (RND_AJ),a
                xor     a
                ld      (RND_CARRY),a
                ld      (RND_I),a
                ; for i := 0 to 13-j (while i+j<14)
rabl_iloop:
                ld      a,(RND_I)
                ld      e,a
                ld      d,0                 ; DE := i
                ld      hl,RND_J
                add     a,(hl)              ; A := i+j
                cp      14
                jr      nc,rabl_idone       ; i+j>=14: the rest is dropped (mod 1e14)
                ld      (RND_IJ),a          ; stash the target acc index
                ld      hl,RND_LE
                add     hl,de
                ld      b,(hl)              ; B := S_le[i]
                ld      a,(RND_AJ)
                ld      c,a                 ; C := A_le[j]
                call    rnd_digmul          ; A := S[i]*A[j] (0..81)
                ld      b,a                 ; B := product, kept across the reads below
                ld      a,(RND_IJ)
                ld      hl,RND_ACCLE
                ld      e,a
                ld      d,0
                add     hl,de               ; HL -> acc[i+j]
                ld      a,b
                add     a,(hl)              ; + acc[i+j]
                ld      c,a
                ld      a,(RND_CARRY)
                add     a,c                 ; A := p = product+acc[ij]+carry (<=99)
                ; digit := p mod 10, carry := p div 10 (repeated subtract); HL still
                ; -> acc[i+j]
                ld      b,0
rabl_dm_lp:
                cp      10
                jr      c,rabl_dm_done
                sub     10
                inc     b
                jr      rabl_dm_lp
rabl_dm_done:
                ld      (hl),a              ; acc[i+j] := digit
                ld      a,b
                ld      (RND_CARRY),a       ; carry := carry-out
                ld      a,(RND_I)
                inc     a
                ld      (RND_I),a
                jr      rabl_iloop
rabl_idone:
rabl_jnext:
                ld      a,(RND_J)
                inc     a
                ld      (RND_J),a
                jr      rabl_jloop
rabl_jdone:
                ; acc += C: ripple-carry BCD add from index 0 up; the final carry
                ; out of index 13 is dropped
                xor     a
                ld      (RND_CARRY),a
                ld      (RND_I),a
rabl_cadd_lp:
                ld      a,(RND_I)
                cp      14
                jr      nc,rabl_cadd_done
                ld      hl,RND_ACCLE
                ld      e,a
                ld      d,0
                add     hl,de               ; HL -> acc[i]
                ld      b,(hl)              ; B := acc[i]
                push    hl                  ; keep &acc[i]; HL is scratch for the C lookup
                ld      hl,RND_C_LE         ; DE = i still
                add     hl,de
                ld      a,(hl)              ; A := C_le[i]
                add     a,b                 ; + acc[i]
                ld      c,a
                ld      a,(RND_CARRY)
                add     a,c                 ; A := acc[i]+C[i]+carry (<=19)
                ld      b,0
                cp      10
                jr      c,rabl_ca_nc
                sub     10
                ld      b,1
rabl_ca_nc:
                pop     hl                  ; HL -> acc[i] (restored)
                ld      (hl),a
                ld      a,b
                ld      (RND_CARRY),a
                ld      a,(RND_I)
                inc     a
                ld      (RND_I),a
                jr      rabl_cadd_lp
rabl_cadd_done:
                ret

; --- fp_rnd: ARGA (widened arg x) -> FAC (double, S*1e-14 in [0,1)) --------
; (§15.4). Total function; every path ends with a plain `ret` through the
; fsc_pack_arga / fsc_pack_zero tails (fp_sin.asm, same assembly unit).
fp_rnd:
                ld      hl,ARGA+FPNUM_DIG
                call    dig15_iszero
                jr      z,frnd_zero_arg     ; RND(0): no advance, current seed as-is
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                jr      nz,frnd_reseed      ; RND(x<0): reseed from mant14
                ; RND(x>0): advance from the current RND_SEED, x ignored
                call    rnd_unpack_seed     ; RND_STATE := unpack(RND_SEED)
                ld      hl,RND_STATE
                jr      frnd_do_advance
frnd_reseed:
                ; mant14 = ARGA's 14 digit slots, already an unpacked MSD-first array;
                ; used directly as the advance input
                ld      hl,ARGA+FPNUM_DIG
frnd_do_advance:
                ; HL -> the 14-byte MSD-first S input (RND_STATE or ARGA's digits)
                ld      de,RND_LE
                call    rnd_reverse14       ; RND_LE := reverse(S)
                call    rnd_advance_bcd_le  ; RND_ACCLE := (S*A+C) mod 1e14
                ld      hl,RND_ACCLE
                ld      de,RND_STATE
                call    rnd_reverse14       ; RND_STATE := reverse(RND_ACCLE)
                call    rnd_pack_seed       ; RND_SEED := pack(RND_STATE)
                jr      frnd_output
frnd_zero_arg:
                call    rnd_unpack_seed     ; RND_STATE := unpack(RND_SEED), no advance
                ; falls through to frnd_output

; --- frnd_output: RND_STATE (14 digits, MSD-first) -> ARGA -> FAC -----------
; The normalised double S*1e-14 (§15.4 step 3). With k leading zero digits the
; mantissa is d[k..13] left-justified (zero-padded) and dexp := -k (value =
; mantissa(d0.d1d2...d13) * 10^(dexp-1)). k=14 (S=0, valid but astronomically
; rare) is guarded directly: FAC := 0, skipping arga_pack_fac, whose
; precondition excludes an all-zero ARGA_DIG.
frnd_output:
                ld      hl,RND_STATE
                ld      b,14
                xor     a
                ld      (RND_K),a
frnd_k_lp:
                ld      a,(hl)
                or      a
                jr      nz,frnd_k_found
                inc     hl
                ld      a,(RND_K)
                inc     a
                ld      (RND_K),a
                djnz    frnd_k_lp
                ; all 14 digits zero: S=0 -> FAC := 0
                jp      fsc_pack_zero       ; (fp_sin.asm)
frnd_k_found:
                ; HL -> RND_STATE+k (first nonzero digit), RND_K=k, B=14-k
                ld      de,ARGA+FPNUM_DIG
                ld      c,b
                ld      b,0                 ; BC := 14-k (the copy count)
                ldir                        ; ARGA_DIG[0..13-k] := RND_STATE[k..13]
                ; zero-pad the remaining k digits plus guard byte dig[14] (k+1 bytes)
                ld      a,(RND_K)
                ld      b,a
                inc     b                   ; B := k+1
                xor     a
frnd_zpad:
                ld      (de),a
                inc     de
                djnz    frnd_zpad
                ld      (ARGA+FPNUM_SIGN),a ; sign := 0 (A = 0 still; range is [0,1))
                ld      a,(RND_K)
                neg                         ; A := -k (exact for 0<=k<=13); CF := k<>0
                ld      l,a
                sbc     a,a
                ld      h,a                 ; sign-extend: H := $FF iff k<>0
                ld      (ARGA+FPNUM_DEXP),hl
                jp      fsc_pack_arga       ; tail: dig15_iszero-guarded pack -> FAC

; --- Page-1 constants A/C, little-endian digit arrays (index 0=units) -----
; (§15.1/§15.2). Recovered black-box from the VG-8020 (fit against the LCG
; recurrence) and checked against 19 anchors plus a 20000-state sweep in
; tools/sim_math_chain.py. Stored pre-reversed, since they are fixed at
; assembly time, which saves a reversal on every advance.
; A = 21132486540519 -- MSD-first digits 2,1,1,3,2,4,8,6,5,4,0,5,1,9
RND_A_LE:       db      9,1,5,0,4,5,6,8,4,2,3,1,1,2
; C = 14389820420821 -- MSD-first digits 1,4,3,8,9,8,2,0,4,2,0,8,2,1
RND_C_LE:       db      1,2,8,0,2,4,0,2,8,9,8,3,4,1
