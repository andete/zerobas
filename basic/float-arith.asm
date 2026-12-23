; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; float-arith.asm -- the floating-point arithmetic core, included only inside
; basic/main.asm. It holds the digit-array arithmetic (dig15_* helpers, fp_add,
; fp_sub, fp_mul, fp_div, fp_cmp), the typed binary operators built on them
; (combine_add, combine_sub, combine_mul, combine_div_float, combine_pow,
; combine_cmp), operand widening (widen_*, push_lhs_frame), conversion of the FAC to
; integers (domain_convert_core, fac_to_int_*), signed integer \ and MOD
; (signed_div_de_bc, signed_mod_de_bc), fp_trunc, the cmp16_bits and div10
; leaves that must sit in the page-0 low region, and the console row-bound
; helpers crt_rows / crt_cp. It also includes basic/biosfnk.asm.
; docs/concepts/numbers.md is the behavioural contract this file
; implements. No
; disassembly anywhere -- every algorithm below is own-design over the MSX2 TH
; BCD number format (basic/float.asm's header); the pinned values (rounding
; ties, overflow/underflow walls, conversion-domain boundaries, signed \/MOD
; results) come from probes/basic/basic_probe_float_arith.py (VG-8020),
; distilled into the spec.
;
; Representation (own design, deliberately not the packed-BCD FAC/TKDIG shape;
; see sysvars.inc's FPNUM_* comment): a "digit array" is 15 bytes, one decimal
; digit value (0-9) per byte, MSD first. dig[0..13] are the 14 significant
; mantissa digits; dig[14] is a guard digit carried through alignment/multiply/
; divide for half-up rounding (spec §10.2). An FPNUM record is
; [sign:1][dexp:2 signed][dig:15] (18 bytes, FPNUM_SIGN/FPNUM_DEXP/FPNUM_DIG
; offsets in sysvars.inc). One digit per byte lets add/sub/mul/div be ordinary
; byte arithmetic, with LDIR/LDDR doing every alignment/normalisation shift as a
; memmove. fp_div is the exception: its remainder and divisor are packed inside
; the divide (two digits a byte, `sbc`+`daa`, an `rld` for *10); its inputs and
; its ARGA answer are the same digit arrays as everyone else's.
;
; ARGA doubles as the answer: fp_add/fp_sub/fp_mul/fp_div each leave the result
; in ARGA (sign/dexp/dig), then round_and_finalize packs ARGA into FAC (always
; DOUBLE, spec §10.1: "single precision is a storage format only"), sets
; FACTYP=8 and sets DE to a silent flt_to_int16 conversion of the result.
;
; Runtime errors (Overflow, Division by zero) are raised at once through raise_now
; (basic/str-engine.asm), which does not return, also from a sub-ROM tenant.
; =============================================================================
; cmp16_bits (page-0 low region)
; =============================================================================
; Signed 16-bit compare HL(lhs) vs DE(rhs) -> A = 1 (lhs<rhs) / 2 (equal) /
; 4 (lhs>rhs). Leaf (no calls); clobbers A, HL, flags; DE preserved.
;
; It lives in page 0 because the float core calls it (fp_mul, fp_cmp, the
; fp_add/fp_sub/fp_div exponent compares) and that core also runs as the
; fp_sqrt page-1 sub-ROM tenant (sub/fp_sqrt.asm). While a page-1 tenant runs,
; main-ROM page 1 is switched out, so a `call` to a page-1 address would
; execute sub-ROM bytes. Page 0 is mapped for both the page-1 interpreter
; callers (ev_rel etc.) and the tenant's page-0 float routines. It is the transitive page-1
; dependency the leaf audit missed (docs/spec-basic-subrom-mathpack.md §4).
cmp16_bits:
                ld      a,h
                cp      d
                jr      nz,c16_ne
                ld      a,l
                cp      e
                jr      nz,c16_ne
c16_eq:
                ld      a,2                 ; equal
                ret
c16_ne:
                or      a
                sbc     hl,de               ; lhs - rhs; signed: less iff S xor V
                jp      pe,c16_vset
                jp      m,c16_lt            ; V clear -> less iff S set
                jr      c16_gt
c16_vset:
                jp      m,c16_gt            ; V set  -> less iff S clear
c16_lt:
                ld      a,1
                ret
c16_gt:
                ld      a,4
                ret

; =============================================================================
; div10 (page-0 low region)
; =============================================================================
; HL = HL/10, A = remainder (0..9). Shift-and-subtract binary divide; leaf (no
; calls). Clobbers A, B, HL.
;
; It lives in page 0 because widen_uint_to calls it and runs inside the fp_sqrt
; page-1 sub-ROM tenant, with main-ROM page 1 switched out (see cmp16_bits).
; Its other caller is dgt_push in basic/print.asm; detok.inc keeps a separate
; sub-side copy.
;
; A dividend under 256 takes 8 steps, not 16: its quotient fits in L, so
; HL = L<<8 and eight shifts leave HL = quotient, A = remainder exactly as
; sixteen would.
; Evidence: tests/test_div10.py.
div10:
                xor     a
                ld      b,16
                inc     h
                dec     h                   ; Z iff H = 0
                jr      nz,d10_lp
                ld      h,l
                ld      l,a                 ; HL = L<<8 (A = 0)
                ld      b,8
d10_lp:
                add     hl,hl               ; shift dividend left, into quotient
                rla                         ; A = running remainder<<1 | carry
                cp      10
                jr      c,d10_skip
                sub     10
                inc     l                   ; set quotient bit
d10_skip:
                djnz    d10_lp
                ret

; =============================================================================
; Low-level digit-array helpers (own design)
; =============================================================================

; --- ret_de0: DE := 0, then return -- the shared zero-result tail -----------
; FLAG-TRANSPARENT, and that is load-bearing: neither `ld de,0` nor `ret`
; writes F, so a caller returning CF/Z set before the call still returns it.
; Nothing that touches flags may be added here.
ret_de0:
                ld      de,0
                ret

; --- dig15_zero15: zero-fill the 15-byte digit array at (HL). HL preserved. --
; Clobbers A, B.
dig15_zero15:
                push    hl
                ld      b,15
                call    zero_fill
                pop     hl
                ret

; --- zero_fill: HL=ptr, B=count -> zero B bytes at (HL). HL NOT preserved --
; (ends just past the zeroed span). Used by dig15_zero15 (which wraps it with
; push/pop) and every other digit-array/scratch zero-init in this file.
; Clobbers A, B, HL.
zero_fill:
                xor     a
zf_lp:
                ld      (hl),a
                inc     hl
                djnz    zf_lp
                ret

; --- argb_dig_iszero: dig15_iszero over ARGB's digits, by fall-through -------
argb_dig_iszero:
                ld      hl,ARGB+FPNUM_DIG
; --- dig15_iszero: HL -> 15-byte digit array. ZF set iff all 15 are 0. -------
; HL preserved. Clobbers A, B. On the Z exit A = 0 (combine_pow relies on it).
dig15_iszero:
                push    hl
                ld      b,15
diz_lp:
                ld      a,(hl)
                or      a
                jr      nz,diz_done
                inc     hl
                djnz    diz_lp
diz_done:
                pop     hl
                ret

; --- dig15_cmp: HL=ptrA(idx0), DE=ptrB(idx0), B=digit count (caller sets: ----
; 15 for a full array incl. guard, 14 for fp_cmp's significant digits only),
; MSD first. out: A = 1 (A<B) / 2 (A==B) / 4 (A>B), as cmp16_bits.
; Clobbers A, B, C, HL, DE.
dig15_cmp:
dcm_lp:
                ld      a,(de)
                ld      c,a
                ld      a,(hl)
                cp      c
                jr      c,dcm_lt
                jr      nz,dcm_gt
                inc     hl
                inc     de
                djnz    dcm_lp
                ld      a,2
                ret
; dcm_lt is an alias for c16_lt: identical code, position-independent by tools/dupspan_indep.py.
dcm_lt          equ     c16_lt
dcm_gt:
                ld      a,4
                ret

; --- dig15_add_inplace: ARGA_DIG += ARGB_DIG, digit-wise decimal add, ------
; from index 14 (LSD) up to index 0 (MSD) so the carry moves toward the
; significant end. out: CF set iff a carry leaves position 0 (ARGA_DIG[0]
; holds that position's low digit; the caller renormalises).
; Clobbers A, B, C, HL, DE.
dig15_add_inplace:
                ld      hl,ARGA+FPNUM_DIG+14
                ld      de,ARGB+FPNUM_DIG+14
                ld      b,15
                or      a                   ; CF=0: no carry into the LSD
dai_lp:
                ld      a,(de)
                ld      c,a
                ld      a,(hl)
                adc     a,c
                cp      10
                jr      c,dai_nc
                sub     10
                scf
                jr      dai_st
dai_nc:
                or      a
dai_st:
                ld      (hl),a
                dec     hl
                dec     de
                djnz    dai_lp
                ret

; --- dig15_sub_inplace: (HL@idx14) -= (DE@idx14), 15-byte arrays, in place --
; into the HL (minuend) array. Assumes minuend >= subtrahend (no final borrow;
; callers pre-compare via dig15_cmp). out: HL, DE = each array's idx0-1, B = 0
; (fp_add's copy starts from there). Clobbers A, B, C, HL, DE.
dig15_sub_inplace:
                ld      b,15
                or      a                   ; CF=0: no borrow into the LSD
dsi_lp:
                ld      a,(de)
                ld      c,a
                ld      a,(hl)
                sbc     a,c
                jr      nc,dsi_st           ; no borrow: CF is already 0
                add     a,10                ; A was $F6..$FF: +10 always carries
                                            ; out, so CF=1 IS the borrow
dsi_st:
                ; dec/dec/djnz leave CF alone
                ld      (hl),a
                dec     hl
                dec     de
                djnz    dsi_lp
                ret

; --- dig15_shr: shift the 15-byte digit array at (HL) right by ------------
; (FP_SHIFTAMT) positions, zero-filling the vacated high end; digits shifted
; beyond index 14 are dropped (spec §10.2). HL NOT preserved (every caller
; reloads it); ends just past the zero-filled span.
; Clobbers A, B, C, D, E, H, L.
dig15_shr:
                ld      a,(FP_SHIFTAMT)
                or      a
                ret     z
                cp      15
                jr      nc,dig15_zero15
                ld      c,a                 ; C = shift
                ld      a,l
                add     a,14                ; no carry: the array never crosses a page
                ld      e,a
                ld      d,h                 ; DE = base+14 (dst end)
                sub     c
                ld      l,a                 ; HL = base+(14-shift) (src end)
                ld      a,15
                sub     c
                ld      b,0
                ld      c,a                 ; BC = 15-shift
                lddr                        ; DE = base+shift-1, HL = base-1
                ld      a,e
                sub     l                   ; A = shift: lddr stepped DE and HL alike
                ld      b,a                 ; B = shift, from the pointers, not FP_SHIFTAMT
                inc     hl
                jr      zero_fill           ; tail call: HL = base, B = shift
; basic/biosfnk.asm: ERAFNK / DSPFNK.
; Evidence: evidence/basicint_pop.out, tools/pin_plan.py.
                include "basic/biosfnk.asm"
; --- crt_rows / crt_cp: the console's bottom row is CRTCNT + CNSDFG, where
; CNSDFG is 0, or $FF (-1) while the key line is shown (as the VG-8020 bounds
; it). Computed from the two existing cells so no extra RAM is needed. BASIC
; and the sub ROM reach them through the generated resident ABI.
; Evidence: evidence/crtbound_probe.py.
crt_rows:                                   ; A := CRTCNT + CNSDFG; flags; HL kept
                push    hl
                ld      hl,CNSDFG
                ld      a,(CRTCNT)
                add     a,(hl)
                pop     hl
                ret
crt_cp:                                     ; flags := A - (CRTCNT + CNSDFG); A, BC kept
                push    bc
                ld      b,a
                call    crt_rows
                ld      c,a
                ld      a,b
                cp      c
                pop     bc
                ret
dshr_allzero:
                jp      dig15_zero15

; --- dig15_shl: shift the 15-byte digit array at (HL) left by -------------
; (FP_SHIFTAMT) positions, zero-filling the vacated low end (the leading-zero
; normalise after subtract-cancellation). HL NOT preserved (as dig15_shr).
; Clobbers A, B, C, D, E, H, L.
dig15_shl:
                ld      a,(FP_SHIFTAMT)
                or      a
                ret     z
                cp      15
                jr      nc,dshl_allzero
                ld      c,a
                ld      d,h
                ld      e,l                 ; DE = base (dst start)
                ld      a,l
                add     a,c
                ld      l,a                 ; HL = base+shift (src start)
                ld      a,15
                sub     c
                ld      b,0
                ld      c,a                 ; BC = 15-shift
                ldir                        ; after this, DE = base+(15-shift)
                ld      a,(FP_SHIFTAMT)
                ld      b,a
dshl_zlp:
                xor     a
                ld      (de),a
                inc     de
                djnz    dshl_zlp
                ret
; dshl_allzero is an alias for dshr_allzero: identical code, position-independent by
; tools/dupspan_indep.py.
dshl_allzero    equ     dshr_allzero

; --- dig_to_word: HL -> digit array (idx0, MSD first), B = digit count -----
; (1..5) -> DE = the represented value, by *10+digit accumulation as
; tkf_int_value (basic/float.asm). Clobbers A, B, C, HL.
dig_to_word:
                ld      de,0
                ld      a,b
                or      a
                ret     z
dtw_lp:
                ld      a,(hl)
                ld      c,a
                push    hl
                ld      h,d
                ld      l,e
                add     hl,hl
                add     hl,hl
                add     hl,de
                add     hl,hl
                ld      e,c
                ld      d,0
                add     hl,de
                ex      de,hl
                pop     hl
                inc     hl
                djnz    dtw_lp
                ret

; --- arga_find_first_nonzero: scan ARGA_DIG[0..14] for the first nonzero ---
; digit. out: CF clear + A = index (0..14) of the first nonzero digit, Z iff it
; is 0; CF set and Z set if all 15 are zero (fp_add's fpa_leadzero relies on
; both). Clobbers A, B, HL.
arga_find_first_nonzero:
                ld      hl,ARGA+FPNUM_DIG
                ld      b,0
affn_lp:
                ld      a,(hl)
                or      a
                jr      nz,affn_found
                inc     hl
                inc     b
                ld      a,b
                cp      15
                jr      nz,affn_lp
                scf
                ret
affn_found:
                ld      a,b
                or      a
                ret

; --- arga_inc14: ARGA_DIG[0..13] += 1 (big-decimal), for guard-digit ------
; half-up rounding. out: CF set iff the increment carried out of index 0 (all
; 14 digits were 9). Clobbers A, B, HL.
arga_inc14:
                ld      hl,ARGA+FPNUM_DIG+13
                ld      b,14
                scf
ai14_lp:
                ret     nc                  ; (was `jr nc,ai14_done`, a bare ret)
                ld      a,(hl)
                add     a,1
                cp      10
                jr      c,ai14_nc
                sub     10
                scf
                jr      ai14_st
ai14_nc:
                or      a
ai14_st:
                ld      (hl),a
                dec     hl
                djnz    ai14_lp
ai14_done:
                ret

; --- arga_carry_renorm: ARGA_DIG shifts right by 1 (drops the old guard), --
; ARGA_DIG[0] := 1, ARGA_DEXP += 1. Used by fp_add's same-sign carry-out and
; by round_and_finalize's guard-round carry-out (`99999999999999#+1` -> `1E+14`).
; Clobbers A, HL, DE, BC.
arga_carry_renorm:
                ld      hl,ARGA+FPNUM_DIG+13
                ld      de,ARGA+FPNUM_DIG+14
                ld      bc,14
                lddr
                ld      a,1
                ld      (ARGA+FPNUM_DIG),a
arga_dexp_inc:                              ; ARGA's decimal exponent + 1
                ld      hl,(ARGA+FPNUM_DEXP)
                inc     hl
                ld      (ARGA+FPNUM_DEXP),hl
                ret

; --- arga_pack_fac: ARGA_SIGN/ARGA_DEXP/ARGA_DIG[0..13] -> FAC (double). ----
; Lead byte = sign | (dexp+64); mantissa packed 2 digits/byte, MSD first (as
; tkf_emit_mantissa, basic/float.asm). Caller (round_and_finalize) has already
; verified -63<=dexp<=63 and that ARGA_DIG isn't all zero. Clobbers A, B, HL,
; DE.
; Two entries share one body, differing only in the loop count in C:
; arga_pack_fac (14 digits -> 7 bytes) and arga_pack_single (6 digits -> 3
; bytes). This is a resident-ABI entry whose callers include sub-ROM math-pack
; tenants quoting the "Clobbers A, B, HL, DE" contract, so BC is saved and
; restored rather than widening that contract.
; Evidence: tools/clone_scout.py, tools/gen_resident_abi.py.
arga_pack_fac:
                push    bc                  ; the contract says B is clobbered; this
                ld      c,7                 ; keeps the promise anyway, and C with it
                jr      arga_pack_go        ; 14 digits -> 7 mantissa bytes (double)
arga_pack_single:
                push    bc
                ld      c,3                 ; 6 digits -> 3 mantissa bytes (single)
arga_pack_go:
                ld      a,(ARGA+FPNUM_SIGN)
                ld      b,a
                ld      hl,(ARGA+FPNUM_DEXP)
                ld      a,l
                add     a,64
                or      b
                ld      (FAC),a
                ld      hl,ARGA+FPNUM_DIG
                ld      de,FAC+1
                ld      b,c
apf_lp:
                ld      a,(hl)
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                inc     hl
                or      (hl)
                inc     hl
                ld      (de),a
                inc     de
                djnz    apf_lp
                pop     bc
                ret

; --- round_and_finalize: ARGA (unrounded, 15-digit incl. guard) -> FAC -----
; (packed double) + FACTYP=8 + DE (silent flt_to_int16). Shared tail for
; fp_add/fp_sub/fp_mul/fp_div: guard-digit half-up round (spec §10.2), a
; second carry-renormalise if rounding carries out of the leftmost digit, then
; the -63..63 dec_exp bound check (>63 -> Overflow; <-63 -> silent zero).
; A pre-round ARGA that is already all zero (a genuine zero result, or fp_mul/fp_div's
; underflow shortcut) skips rounding and the bound check.
; widen_and_finalize does arga_widen, then falls in.
widen_and_finalize:
                call    arga_widen
round_and_finalize:
                call    arga_dig_iszero
                jr     z,raf_zero_ok
                ld      a,(ARGA+FPNUM_DIG+14)
                cp      5
                jr      c,raf_noround
                call    arga_inc14
                jr      nc,raf_noround
                call    arga_carry_renorm
raf_noround:
                ld      hl,(ARGA+FPNUM_DEXP)
                call    check_preexp_bounds ; shared bound-check gate (defined below,
                                            ; with fp_mul): too large raises Overflow; too
                                            ; small ends this ENTIRE round_and_finalize
                                            ; call, returning straight to OUR caller with
                                            ; FAC/FACTYP/DE set to zero; in bounds falls
                                            ; through normally below
                call    arga_pack_fac

; --- fac_dbl_int16: publish FAC as a DOUBLE, then hand DE to our caller -------
; A tail, not a call: whoever jumps here returns to THEIR caller out of
; flt_to_int16. Reached by fall-through, by `^`'s `jp` below, and from
; basic/expr.asm (evmc_dispatch, evmc_exp_huge).
;
; It must stay in the page-0 low region: two of its callers run inside the
; page-1 tenant's resident closure with page 1 switched out, so a `jp` into
; page 1 would hang (subrom-closure-check refuses it; docs/spec-basic-ngram14.md §2).
fac_dbl_int16:
                ld      a,8
fac_typ_int16:                              ; FACTYP := A, then the int16 tail
                ld      (FACTYP),a
                jp      flt_to_int16        ; tail call: sets DE, returns to our caller
; raf_zero_ok is an alias for cpow_x0_pos (its equ is in basic/aliases-early.inc).

; =============================================================================
; Store coercion -- single-precision (6 sig digit) round + pack
; (docs/concepts/variables.md). var_store_fac (vars.asm) calls these
; after widen_rhs_operand has filled ARGA with an exact widen of the RHS; they
; round that array to 6 significant digits, half-up with carry renormalise, and
; pack it as a single FAC. Same shape as arga_inc14 / arga_carry_renorm /
; arga_pack_fac / round_and_finalize, scoped to 6 digits / 3 mantissa bytes,
; kept separate so the double-precision arithmetic path is untouched.
; =============================================================================

; --- arga_inc6: ARGA_DIG[0..5] += 1 (six-digit big-decimal), for the single --
; store-coercion's half-up round. out: CF set iff the increment carried out of
; index 0 (all six digits were 9). Clobbers A, B, HL.
arga_inc6:
                ld      hl,ARGA+FPNUM_DIG+5
                ld      b,6
                scf
ai6_lp:
                ret     nc                  ; (was `jr nc,ai6_done`, a bare ret)
                ld      a,(hl)
                add     a,1
                cp      10
                jr      c,ai6_nc
                sub     10
                scf
                jr      ai6_st
ai6_nc:
                or      a
ai6_st:
                ld      (hl),a
                dec     hl
                djnz    ai6_lp
ai6_done:
                ret

; --- arga_renorm6: after arga_inc6 carries out of digit 0 (999999+1), -------
; ARGA_DIG[0] := 1, ARGA_DIG[1..5] := 0, ARGA_DEXP += 1. Unlike
; arga_carry_renorm there is no wider mantissa to preserve: the digits beyond
; index 5 were never part of the 6-digit result. Clobbers A, B, HL.
arga_renorm6:
                ld      a,1
                ld      (ARGA+FPNUM_DIG),a
                xor     a
                ld      hl,ARGA+FPNUM_DIG+1
                ld      b,5
ar6_lp:
                ld      (hl),a
                inc     hl
                djnz    ar6_lp
                jp      arga_dexp_inc       ; the same 4-instruction tail

; arga_pack_single (ARGA_SIGN/ARGA_DEXP/ARGA_DIG[0..5] -> FAC single) is the
; second entry of arga_pack_fac above, with the same register contract.

; --- round_single_and_pack: ARGA (exact, widen_rhs_operand'd) -> FAC (packed -
; single) + FACTYP=4 + DE (silent flt_to_int16). Store-coercion counterpart of
; round_and_finalize: round to 6 sig digits, half-up, carry renormalise (spec
; §11.2), then the shared -63..63 bound check (check_preexp_bounds). On
; underflow its zero tail leaves FACTYP=8.
round_single_and_pack:
                call    arga_dig_iszero
                jr      z,rsp_zero_ok
                ld      a,(ARGA+FPNUM_DIG+6)   ; the 7th digit is the round digit
                cp      5
                jr      c,rsp_noround
                call    arga_inc6
                jr      nc,rsp_noround
                call    arga_renorm6
rsp_noround:
                ld      hl,(ARGA+FPNUM_DEXP)
                call    check_preexp_bounds ; out of bounds: does not come back here
                call    arga_pack_single
                ld      a,4
                jr      fac_typ_int16       ; FACTYP := 4, DE := the int
; --- fac_zero_mantissa: zero the FAC mantissa so a zero FAC is canonical ----
; (docs/spec-basic-faczero.md). in: A = 0. Clears FAC+1..FAC+7. Clobbers HL and
; B; A stays 0, so every caller's following `ld a,<type>` is unaffected and DE
; is untouched. Lead byte 0 already means zero, but the mantissa bytes are
; observable (MKS$/MKD$ emit them), so stale bytes must not survive (both references give a
; zero mantissa).
fac_zero_mantissa:
                ld      hl,FAC+1
                ld      b,7                 ; always all 7 (single uses 4, double 8)
fzm_lp:         ld      (hl),a
                inc     hl
                djnz    fzm_lp
                ret

; --- the zero-result tails: FAC+0..7 := 0, FACTYP := A := E, DE := 0, B = 0, -
; HL = FAC+8, C untouched, F = `xor a`'s. rsp_zero_ok is the single case (4).
rsp_zero_ok:                                ; A = 0 and F = `xor a`'s already
                ld      e,4                 ; (arga_dig_iszero's Z exit)
                jr      fzt_a0
raf_zero_ok:
                ld      e,8
                xor     a
fzt_a0:
                ld      (FAC),a
                call    fac_zero_mantissa   ; B := 0, HL := FAC+8
                ld      a,e
                ld      d,b
                ld      e,b                 ; DE := 0 (B = 0: fac_zero_mantissa's djnz)
                ld      (FACTYP),a
                ret

; =============================================================================
; fp_add / fp_sub — double BCD add/subtract (spec §10.2)
; =============================================================================

; --- fp_add: ARGA + ARGB -> ARGA -> round_and_finalize. No pre-check (add/sub --
; overflow only as a genuine result; round_and_finalize's bound check catches
; it). Clobbers A, B, C, D, E, H, L.
; A zero operand returns the other one: a zero unpacks with dexp 0, and
; aligning to the larger dexp would shift a small operand's digits right (losing
; low digits) and, on the same-sign path, pack it unnormalised; the VG-8020 returns the other
; operand exactly.
; Evidence: evidence/dblnorm3_measure.out.
fp_add:
                call    argb_dig_iszero
                jp      z,round_and_finalize    ; x + 0 = x
                call    arga_dig_iszero
                jr      nz,fpa_go
                ld      hl,ARGB
                ld      de,ARGA
                ld      bc,FPNUM_SIZE
                ldir                            ; 0 + y = y (fp_sub's flip included)
                jp      round_and_finalize
fpa_go:
                ; align: diff = dexpA - dexpB (-126..126, fits a signed byte
                ; since each dexp is -63..63; H after sbc is pure sign-extension,
                ; so H's sign bit alone says which operand has the smaller
                ; exponent and must shift)
                ld      hl,(ARGA+FPNUM_DEXP)
                ld      de,(ARGB+FPNUM_DEXP)
                or      a
                sbc     hl,de               ; HL = dexpA - dexpB; S = its bit 15
                jp      p,fpa_agtb          ; diff>=0 -> dexpA>=dexpB
                ; dexpA < dexpB: shift ARGA_DIG right by |diff|, adopt dexpB
                ld      a,l
                neg
                ld      (ARGA+FPNUM_DEXP),de ; adopt dexpB (DE still holds it; dig15_shr
                ld      hl,ARGA+FPNUM_DIG   ; touches only the 15 digit bytes)
                jr      fpa_shr
fpa_agtb:
                ; dexpA >= dexpB: shift ARGB_DIG right by diff; ARGA_DEXP
                ; (=dexpA) is already the common exponent
                ld      a,l
                ld      hl,ARGB+FPNUM_DIG
fpa_shr:
                ld      (FP_SHIFTAMT),a
                call    dig15_shr
fpa_combine:
                ld      hl,ARGA+FPNUM_SIGN
                ld      a,(ARGB+FPNUM_SIGN)
                cp      (hl)
                jr      nz,fpa_diffsign
                call    dig15_add_inplace
                call    c,arga_carry_renorm
                jp      round_and_finalize
fpa_diffsign:
                ; one subtract for both orders (ex de,hl when B is bigger), the
                ; dig15_cmp CF carried across it; equal digits subtract to
                ; all-zero; the copy reuses the subtract's end pointers
                ; (idx0-1, B = 0)
                ld      hl,ARGA+FPNUM_DIG
                ld      de,ARGB+FPNUM_DIG
                ld      b,15
                call    dig15_cmp           ; A = 1 (A<B) / 2 (A=B) / 4 (A>B)
                cp      2                   ; CF: ARGB's digits are the larger
                ld      hl,ARGA+FPNUM_DIG+14
                ld      de,ARGB+FPNUM_DIG+14
                jr      nc,fpa_sub          ; equal digits subtract to all-zero
                ex      de,hl               ; B bigger: ARGB_DIG -= ARGA_DIG
fpa_sub:
                push    af
                call    dig15_sub_inplace   ; HL/DE = each array's idx0-1, B = 0
                pop     af
                jr      nc,fpa_leadzero     ; A >= B: the sign stays ARGA's
                ld      a,(ARGB+FPNUM_SIGN) ; adopt B's sign and copy ARGB_DIG
                ld      (ARGA+FPNUM_SIGN),a ; -> ARGA_DIG
                inc     hl
                inc     de
                ld      c,15                ; B = 0 (dig15_sub_inplace's djnz)
                ldir
fpa_leadzero:
                call    arga_find_first_nonzero
                jr      z,fpa_sub_finalize  ; k=0, or all 15 zero (CF and Z): no shift
                ld      (FP_SHIFTAMT),a     ; NC here: affn_found's `or a`
                ld      e,a
                ld      d,0
                ld      hl,(ARGA+FPNUM_DEXP)
                sbc     hl,de               ; dexp -= k
                ld      (ARGA+FPNUM_DEXP),hl
                ld      hl,ARGA+FPNUM_DIG
                call    dig15_shl           ; falls into fpa_sub_finalize

; --- fpa_sub_finalize: effective-subtraction (opposite-sign combine) tail --
; The reference rounds an exact guard-digit tie (==5) toward zero for effective
; subtraction (docs/spec-float-subtract-tie-compat.md §3), unlike
; round_and_finalize's half-up (correct for effective addition). So the tie is
; nudged 5->4 and the shared half-up tail drops it. Every opposite-sign exit
; routes here (k=0, post-shift by fallthrough, and an all-zero difference, whose
; guard 0 is no tie); same-sign add exits go straight to round_and_finalize.
fpa_sub_finalize:
                ld      a,(ARGA+FPNUM_DIG+14)   ; guard digit
                cp      5
                jp      nz,round_and_finalize   ; 0-4 down, 6-9 up: unchanged half-up tail
                dec     a                       ; exact tie 5 -> 4 so half-up drops it (toward zero)
                ld      (ARGA+FPNUM_DIG+14),a
                jp      round_and_finalize

; --- fp_sub: ARGA - ARGB, realised as ARGA + (-ARGB): flip ARGB's sign and ---
; reuse fp_add. ARGB is transient scratch, so the flip is never undone.
; Clobbers as fp_add.
fp_sub:
                ld      a,(ARGB+FPNUM_SIGN)
                xor     $80
                ld      (ARGB+FPNUM_SIGN),a
                jp      fp_add
; =============================================================================
; fp_mul — double BCD multiply (spec §10.2)
; =============================================================================

; --- check_preexp_bounds: HL = pre-normalisation exponent sum/difference, stored to FP_TMP_B
; for the callers. In bounds: plain ret. Too large: Overflow is raised. Too small: a silent zero
; ends the whole fp_add/fp_sub/fp_mul/fp_div operation (FAC=0, FACTYP=8, DE=0, via raf_zero_ok),
; returning to the caller of the fp_XXX operation rather than to
; the direct caller. The direct callers (round_and_finalize's final check, the fp_mul and
; fp_div pre-checks) are all reached by jp, so the only stack entry pushed since is this
; call's return address; the pop hl at its end discards it and raf_zero_ok's ret then
; lands on the operation's caller.
; Clobbers A, D, E, H, L.
check_preexp_bounds:
                ld      (FP_TMP_B),hl
                ld      de,63
                call    cmp16_bits
                cp      4
                jr      nz,cpb_check_uf
                ld      a,6
                jp      raise_now           ; Overflow
cpb_check_uf:
                ld      hl,(FP_TMP_B)
                ld      de,$FFC1            ; -63
                call    cmp16_bits
                cp      1
                ret     nz                  ; in bounds -> normal return
                pop     hl                  ; discard direct caller's dead resume addr
                jp      raf_zero_ok         ; shared zero-pack tail (round_and_finalize)

; --- fp_mul: ARGA * ARGB -> ARGA, then round_and_finalize. Clobbers A, B, C, D, E, H, L and ARGB.
; Pre-checks the stored exponents: e(a)+e(b) > 63 -> Overflow, < -63 -> silent 0, even
; when the normalised result would fit (spec §10.2). round_and_finalize re-checks the bound
; against a rounding carry past 63.
;
; On packed digits: 1, 2, 4 and 8 times the left operand are made once (MP_T, 4 x 8 bytes),
; and each digit of the right one adds those its bits name to the running product (MP_ACC,
; 28 digits, exact). The right operand's digits 1, 3 .. 13 go first and 0, 2 .. 12 after them:
; within a pass the next digit's place is one byte further, and between the passes the
; product moves one digit up. Only the left operand's bytes up to its last nonzero digit
; are added, and a zero digit adds nothing, so short numbers are quick.
; Evidence: tests/test_fpmul_fast.py.
    IF MP_ACC+15 > MULPROD+28 || (high MP_T) != (high (MP_ACC+14))
                db      FP_MULS_CELLS_OVERRUN_MULPROD_OR_THE_PAGE
    ENDIF
fp_mul:
                ld      hl,(ARGA+FPNUM_DEXP)
                ld      de,(ARGB+FPNUM_DEXP)
                add     hl,de               ; HL = preExp (-126..126: no 16-bit overflow)
                call    check_preexp_bounds
                call    xor_sign            ; -> ARGA's sign
                call    mul_digits
                ; 16 digits back, one a byte. A product below .1 of its scale starts with a 0:
                ; that one lands on the exponent, which is stored after it.
                ld      hl,(FP_TMP_B)       ; HL = preExp
                ld      de,ARGA+FPNUM_DIG
                ld      a,(MP_ACC)
                cp      $10
                jr      nc,fpm_norm
                dec     hl
                dec     e
fpm_norm:
                push    hl
                ld      hl,MP_ACC
                ld      b,8
                xor     a
fpm_unpack:
                rld
                ld      (de),a
                inc     e
                rld
                ld      (de),a
                inc     e
                inc     l
                djnz    fpm_unpack
                pop     hl
                ld      (ARGA+FPNUM_DEXP),hl
                jp      round_and_finalize

; --- mul_digits: MP_ACC := ARGA's 14 digits times ARGB's, all 28, packed, MSD first. Signs and
; exponents are not read. RND calls it for the low half (sub/fp_rnd.asm). Clobbers A, B, C, D, E,
; H, L and both operands' digits.
mul_digits:
                ld      hl,ARGB+FPNUM_DIG   ; out of the way of the multiples
                ld      de,MP_E
                ld      bc,14
                ldir
                ld      hl,MP_ACC
                ld      b,15
                call    zero_fill
                ld      hl,ARGA+FPNUM_DIG
                ld      de,MP_T
                call    fpd_pack            ; in place: it writes behind its reading
                ld      a,c
                sub     (low MP_T) - 1
                push    af                  ; [the bytes that count, 1..8]
                ld      e,low (MP_T+7)      ; (fpd_pack keeps D)
                ld      c,3
fpm_double:                                 ; the next multiple is the last one twice
                ld      hl,8
                add     hl,de
                ld      b,8
                or      a
fpm_dbl_lp:
                ld      a,(de)
                adc     a,a
                daa
                ld      (hl),a
                dec     e
                dec     l
                djnz    fpm_dbl_lp
                ld      a,e
                add     a,16
                ld      e,a
                dec     c
                jr      nz,fpm_double
                pop     bc
                ld      c,b                 ; C = the bytes that count
                ld      a,low (MP_ACC+7-1)
                add     a,c
                ld      e,a                 ; DE = the last byte digit 13 adds to
                ld      hl,MP_E+13
                call    fpm_pass
                ld      hl,MP_ACC+14        ; the product one digit up
                ld      b,15
                xor     a
fpm_up:
                rld
                dec     l
                djnz    fpm_up
                ld      a,low (MP_ACC+6-1)
                add     a,c
                ld      e,a
                ld      hl,MP_E+12
                ; and the last seven
; fpm_pass: seven digits of the right operand, from HL down by twos, each added one byte
; further up than the one before. DE = the last product byte of the first; C = the bytes
; that count (kept). Clobbers A, B, DE, HL.
fpm_pass:
                ld      b,7
fpm_digit:
                ld      a,(hl)
                dec     l
                dec     l
                or      a
                jr      z,fpm_next
                push    hl
                push    bc
                ld      l,a
                ld      a,0 + (low MP_T) - 1
                add     a,c
                ld      h,l                 ; H = the digit
                ld      l,a                 ; L = the last byte that counts of 1 x
fpm_bit:
                srl     h
                jr      nc,fpm_skip
                push    hl
                push    de
                ld      h,d
                ld      b,c
                or      a
fpm_add:
                ld      a,(de)
                adc     a,(hl)
                daa
                ld      (de),a
                dec     e
                dec     l
                djnz    fpm_add
                jr      nc,fpm_added
fpm_carry:
                ld      a,(de)
                add     a,1
                daa
                ld      (de),a
                dec     e
                jr      c,fpm_carry
fpm_added:
                pop     de
                pop     hl
fpm_skip:
                ld      a,l
                add     a,8                 ; the next multiple
                ld      l,a
                inc     h
                dec     h
                jr      nz,fpm_bit
                pop     bc
                pop     hl
fpm_next:
                dec     e
                djnz    fpm_digit
                ret

; =============================================================================
; fp_div — double BCD divide (spec §10.2)
; =============================================================================
; --- fpd_pack: HL -> 14-digit unpacked array (MSD first), DE -> 8-byte destination (must not
; cross a page). Packs the digits into nibbles 1..14 of 16: (0,d0)(d1,d2)..(d11,d12)(d13,0).
; d14 (the guard digit) is ignored.
; out: C = low byte of the address of the last nonzero packed byte (the first byte's if all
; are zero). Clobbers A, B, C, E, HL.
fpd_pack:
                ld      c,e
                ld      b,7
                xor     a
fpk_lp:
                or      (hl)                ; A = (d[2i-1] << 4) | d[2i]
                inc     hl
                ld      (de),a
                jr      z,fpk_z
                ld      c,e
fpk_z:
                inc     e
                ld      a,(hl)
                inc     hl
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                djnz    fpk_lp
                ld      (de),a              ; byte 7 = (d13,0)
                or      a
                ret     z
                ld      c,e
                ret

; --- fp_div: ARGA / ARGB -> ARGA, then round_and_finalize. Clobbers A, B, C, D, E, H, L.
; Divisor 0 -> Division by zero. Pre-checks the stored exponents: e(a)-e(b)+1 > 63
; -> Overflow even when the true quotient would fit (spec §10.2), < -63 -> silent 0.
; Restoring long division giving 15 quotient digits (14 + guard): per digit, R *= 10, then
; subtract the divisor until it no longer goes in, counting the subtractions.
; R (DIVREM) and the divisor B (DIVPAD) are packed BCD, two digits a byte at nibbles 1..14 of
; 16 (fpd_pack). A trial subtract is sbc+daa per byte and *10 is one rld per byte, each only
; over the bytes that can matter: the subtract over 0..LB (B's last nonzero byte; B is 0 past
; it, so no borrow goes further), the *10 over 0..max(LA,LB) (R is 0 past both). The compare
; runs over all 8 bytes, MSB first, with early out.
; A one-digit divisor (LB = 0) takes fpd_one: the digit is R's byte 0 read as 0..99, divided
; by b0 in binary (the bytes past it are a fraction below 1 and cannot change it).
; The dividend < divisor decision (one less exponent, digit 0 after a shift) is dig15_cmp
; over the unpacked 14 digits, so an unnormalised operand (digit counts above 9 can occur)
; is still handled.
; Scratch: DIVREM+0..7, DIVPAD+0..7, FPD_PB/FPD_SH/FPD_SLOT. The sign goes straight to ARGA
; (xor_sign has read it; nothing reads ARGA's sign again before round_and_finalize).
; Evidence: tests/test_fpdiv_fast.py.
fp_div:
                call    argb_dig_iszero
                ld      a,11                ; Division by zero
                jp      z,raise_now
                ld      hl,(ARGA+FPNUM_DEXP)
                ld      de,(ARGB+FPNUM_DEXP)
                or      a
                sbc     hl,de
                inc     hl
                call    check_preexp_bounds ; shared with fp_mul
                call    xor_sign            ; -> ARGA's sign
                ld      hl,ARGA+FPNUM_DIG
                ld      de,DIVREM
                call    fpd_pack            ; C = low (DIVREM + LA)
                push    bc                  ; [LA]
                ld      hl,ARGB+FPNUM_DIG
                ld      de,DIVPAD
                call    fpd_pack            ; C = low (DIVPAD + LB); D untouched
                ld      e,c                 ; DE = DIVPAD + LB (fpd_pack never writes D)
                ld      (FPD_PB),de
                ld      a,c
                add     a,0 + (low DIVREM) - (low DIVPAD)
                pop     bc                  ; C = low (DIVREM + LA)
                cp      c
                jr      nc,fpd_shok
                ld      a,c
fpd_shok:
    IF FPD_SLOT != FPD_SH+1
                db      FPD_GO_STORES_FPD_SH_AND_FPD_SLOT_AS_ONE_WORD
    ENDIF
                ld      l,a                 ; FPD_SH = low (DIVREM + max(LA,LB))
                ld      h,low (ARGA+FPNUM_DIG) ; FPD_SLOT = the first quotient slot
                ld      (FPD_SH),hl
                ld      hl,ARGA+FPNUM_DIG
                ld      de,ARGB+FPNUM_DIG
                ld      b,14
                call    dig15_cmp           ; A = 1 iff dividend < divisor
                ld      hl,(FP_TMP_B)
                dec     a
                jr      nz,fpd_ge
                dec     hl                  ; quotient < 1: one less, digit 0 shifts
fpd_ge:
                ld      (ARGA+FPNUM_DEXP),hl
                jr      nz,fpd_trial        ; (flags still from the `dec a`)
fpd_digit:
                ld      a,(FPD_SH)          ; R *= 10: one nibble left over bytes
                ld      l,a                 ; 0..max(LA,LB) -- past both, R is 0
                ld      h,high DIVREM
                sub     (low DIVREM) - 1
                ld      b,a
                xor     a
fps_lp:
                rld
                dec     l
                djnz    fps_lp
fpd_trial:
                ld      h,high DIVPAD
                ld      a,(FPD_PB)
                cp      low DIVPAD
                jr      z,fpd_one           ; a one-digit divisor: one binary divide
                ld      d,high DIVREM
                ld      c,0
ftr_lp:
                ld      l,low DIVPAD
                ld      e,low DIVREM
                ld      b,8
ftr_cmp:
                ld      a,(de)
                cp      (hl)                ; R - B, MSB first
                jr      c,ftr_done          ; R < B
                jr      nz,ftr_sub          ; R > B
                inc     l
                inc     e
                djnz    ftr_cmp             ; all equal: R = B, subtract
ftr_sub:
                ld      hl,(FPD_PB)
                ld      a,l
                add     a,0 + (low DIVREM) - (low DIVPAD)
                ld      e,a
                sub     (low DIVREM) - 1    ; B = LB+1, and no borrow: CF = 0
                ld      b,a
ftr_slp:
                ld      a,(de)
                sbc     a,(hl)
                daa
                ld      (de),a
                dec     l
                dec     e
                djnz    ftr_slp
                inc     c
                jr      ftr_lp
fpd_one:
                ; B = (0,b0), b0 = 1..9, and R < 10*B: the digit is (R's byte 0,
                ; read as the number 0..99) / b0 -- the bytes past it are a
                ; fraction below 1 and cannot change the quotient -- and the
                ; remainder (< b0 <= 9) is that byte's new value, already BCD.
                ld      l,a                 ; (HL) = b0: A = low DIVPAD (fpd_trial's cp was Z)
                ld      a,(DIVREM)
                ld      c,a                 ; C = byte = 16*hi + lo
                and     $F0                 ; 16 * hi
                rrca
                ld      b,a                 ; 8 * hi
                rrca
                rrca                        ; 2 * hi
                sub     b                   ; -6 * hi (mod 256)
                add     a,c                 ; byte - 6*hi = 10*hi + lo: byte 0 as binary
                ld      c,$FF
fpo_lp:
                inc     c
                sub     (hl)
                jr      nc,fpo_lp
                add     a,(hl)
                ld      (DIVREM),a
ftr_done:
                ld      a,(FPD_SLOT)
                ld      l,a                 ; H = high DIVPAD = high ARGA (guarded)
                ld      (hl),c
                inc     a
                ld      (FPD_SLOT),a
                cp      low (ARGA+FPNUM_DIG+15)
                jr      nz,fpd_digit
                jp      round_and_finalize
    IF (high DIVPAD) != (high (ARGA+FPNUM_DIG)) || (high DIVPAD) != (high (ARGA+FPNUM_DIG+14))
                db      FPD_SLOT_NOT_IN_DIVPADS_PAGE
    ENDIF
    IF (high DIVPAD) != (high (DIVPAD+7)) || (high DIVREM) != (high (DIVREM+7))
                db      FPD_PACKED_ARRAY_CROSSES_A_PAGE
    ENDIF

; =============================================================================
; fp_cmp — double compare (spec §10.1: "compare AS floats after widening")
; =============================================================================

; --- fp_cmp: ARGA vs ARGB -> A = 1 (A<B) / 2 (A==B) / 4 (A>B), the relation bits of
; cmp16_bits. Zero operands and operands of different sign are decided by sign (zero has
; sign 0); otherwise magnitudes compare (dexp, then digits) with the operands swapped when
; both are negative. Clobbers A, B, C, D, E, H, L.
fp_cmp:
                call    arga_dig_iszero
                jr      z,fcmp_a_zero
                call    argb_dig_iszero
                jr      z,fcmp_b_zero
                ld      a,(ARGA+FPNUM_SIGN)
                ld      b,a                 ; B = the sign, read again at the digits
                ld      a,(ARGB+FPNUM_SIGN)
                cp      b
                jr      nz,fcmp_b_zero      ; signs differ: A's sign decides, as vs 0
                ; same sign, both nonzero: compare magnitudes (dexp, then digits), operands swapped
                ; when negative (bigger magnitude = smaller value) so the relation bit comes out final.
                ; cmp16_bits keeps B and DE, so B is still the sign below.
                ld      hl,(ARGA+FPNUM_DEXP)
                ld      de,(ARGB+FPNUM_DEXP)
                or      a                   ; A = the common sign
                jr      z,fcmp_dexp
                ex      de,hl
fcmp_dexp:
                call    cmp16_bits          ; A = 1/2/4; keeps B and DE
                cp      2
                ret     nz
                ld      hl,ARGA+FPNUM_DIG
                ld      de,ARGB+FPNUM_DIG
                ld      a,b
                or      a
                jr      z,fcmp_dig
                ex      de,hl
fcmp_dig:
                ld      b,14                ; compare only the 14 significant digits
                jp      dig15_cmp           ; tail call: A = 1/2/4
fcmp_a_zero:
                call    argb_dig_iszero
                jp      z,c16_eq            ; both zero -> 2
                ld      a,(ARGB+FPNUM_SIGN)
                or      a
                ld      a,1                 ; B positive -> A(0) < B
                ret     z
                ld      a,4                 ; B negative -> A(0) > B
                ret
fcmp_b_zero:
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                ld      a,4                 ; A positive -> A > B(0) (or a negative B)
                ret     z
                ld      a,1                 ; A negative -> A < B(0) (or a positive B)
                ret

; =============================================================================
; Converters: fac_to_int_strict / fac_to_int_addr (spec §10.3)
; =============================================================================

; --- domain_convert_core: shared unpack+classify body of both converters. CVT_MODE selects the
; domain: 0 = strict int16 (\, MOD, AND, OR, XOR, NOT; -32769<x<32768, no wrap), 1 = address
; (POKE, VPOKE, HEX$, flt_to_int16 in float.asm; -32769<x<65536, a value >=32768 wraps).
; out: CF clear + DE = result, or CF set + DE = 0 (out of domain; the caller decides between
; an error and silence). Does not check FACTYP==2 (every caller does). Clobbers A, B, C, D, E, H, L.
domain_convert_core:
                ; Fast path: a 1..4-digit integer part is read straight from the packed bytes. dexp 1..4
                ; is <= 9999, in every domain and never a wrap, so the answer is the first dexp digits
                ; (truncated, as dig_to_word) with the sign. Zero, |x| < 1 and dexp >= 5 fall through to
                ; the full unpack. CVT and WSRC are left alone.
                ; Evidence: evidence/trapcost_trace.out.
                ld      a,(FAC)
                and     $7F
                sub     65                  ; dexp - 1 (zero / |x|<1 wrap high)
                cp      4
                jr      nc,dcc_full
                inc     a
                ld      b,a                 ; B = dexp 1..4
                ld      a,(FAC+1)
                ld      h,a
                ; dexp 1 or 2 (a subscript, a small counter) is the packed byte itself: no x10 loop.
                ld      d,0
                ld      a,b
                cp      3
                jr      nc,dcc_fast_gen
                ld      a,h
                rrca
                rrca
                rrca
                rrca
                and     $0F                 ; A = digit 0
                djnz    dcc_two             ; dexp 2: x10 + digit 1
                ld      e,a
                jr      dcc_fast_end
dcc_two:
                ld      e,a
                add     a,a
                add     a,a
                add     a,e
                add     a,a                 ; A = digit 0 x 10
                ld      e,a
                ld      a,h
                and     $0F
                add     a,e
                ld      e,a                 ; DE = the value (D = 0)
                jr      dcc_fast_end
dcc_fast_gen:
                ld      a,(FAC+2)
                ld      l,a                 ; HL = digits 0|1|2|3, digit 0 on top
                ld      e,d                 ; DE = 0
dcc_fast_lp:
                push    hl
                ld      h,d
                ld      l,e
                add     hl,hl
                add     hl,hl
                add     hl,de
                add     hl,hl
                ex      de,hl               ; DE *= 10
                pop     hl
                ld      a,h
                rrca
                rrca
                rrca
                rrca
                and     $0F                 ; A = the top digit
                add     a,e
                ld      e,a
                adc     a,d
                sub     e
                ld      d,a                 ; DE += it
                add     hl,hl
                add     hl,hl
                add     hl,hl
                add     hl,hl               ; next digit to the top
                djnz    dcc_fast_lp
dcc_fast_end:
                ld      a,(FAC)
                or      a                   ; CF = 0
                ret     p
                jr      dcc_neg
dcc_full:
                ; Full path: unpack to CVT and classify.
                ld      hl,CVT
                call    widen_fac_to
                ld      hl,CVT+FPNUM_DIG
                call    dig15_iszero        ; Z iff 0; HL kept; CF = 0 (its `or a`)
                jr      z,dcc_zero
                ld      a,(CVT+FPNUM_DEXP)  ; dexp -64..63: the low byte is all of it
                dec     a                   ; dexp<=0 -> bit 7 set (dec keeps CF = 0)
                jp      m,dcc_zero          ; |x|<1 -> 0, in domain
                cp      5
                jr      nc,dcc_overflow     ; dexp>=6
                inc     a
                ld      b,a                 ; B = dexp 1..5 (dig_to_word's count)
                cp      5
                jr      nz,dcc_word         ; 1..4: <=9999, in every domain
                ld      de,tkf_ref32768     ; negative (both modes)
                ld      a,(CVT+FPNUM_SIGN)
                or      a
                jr      nz,dcc_bound
                ld      de,tkf_ref32767     ; strict, positive
                ld      a,(CVT_MODE)
                or      a
                jr      z,dcc_bound
                ld      de,tkf_ref65535     ; address, positive (wraps below)
dcc_bound:
                push    hl                  ; dig15_cmp clobbers HL / B
                call    dig15_cmp           ; A = 1/2/4 vs the bound
                pop     hl                  ; HL = CVT+FPNUM_DIG
                ld      b,5
                cp      4                   ; CF iff <= bound
                jr      nc,dcc_overflow
dcc_word:
                call    dig_to_word         ; DE = value
                ld      a,(CVT+FPNUM_SIGN)
                or      a                   ; CF = 0
                jr      nz,dcc_neg
                ld      a,d                 ; wrap iff DE>32767: only the address
                or      a                   ; domain's 65535 bound lets bit 15 through
                ret     p
                ld      hl,CVT+FPNUM_DIG+5
                ld      b,9                 ; any of dig[5..13] nonzero -> DE+1
dcc_frac_lp:
                ld      a,(hl)
                or      a                   ; CF = 0 on both exits
                jr      nz,dcc_frac_yes
                inc     hl
                djnz    dcc_frac_lp
                ret
dcc_frac_yes:
                inc     de
                ret
dcc_neg:
                call    neg_de              ; DE = -DE
                or      a                   ; CF clear
                ret
dcc_overflow:
                scf
dcc_zero:                                   ; every entry arrives with CF = 0
                ld      de,0
                ret

; --- fac_to_int_addr (POKE, VPOKE, HEX$ int arguments) / fac_to_int_strict (\, MOD, AND, OR,
; XOR, NOT operands): two entry points (CVT_MODE=1/0) sharing one body. FACTYP=2 ->
; pass-through (DE unchanged); else domain_convert_core in the caller's domain, out of
; domain -> Overflow raised. Clobbers A, B, C, D, E, H, L.
fac_to_int_addr:
                ld      a,1
                jr      fac_to_int_go
fac_to_int_strict:
                xor     a
fac_to_int_go:
                ld      (CVT_MODE),a
                call    factyp_is2
                ret     z
                cp      3
                jp      z,type_mismatch_set
                call    domain_convert_core
                ret     nc
                ld      a,6                 ; raised at once, before FACTYP := 2, so the
                                            ; error sees the operand's own VALTYP
                jp      raise_now

; --- eval_addr: eval, then fac_to_int_addr. HL = cursor in, advanced on return; DE = checked
; address-domain value. The argument parse shared by POKE and VPOKE (basic/poke.asm,
; basic/vdpio.asm). Clobbers as eval + fac_to_int_addr.
    IF BASICINT_PINS
                                            ; (eval_addr is defined in basic/input.asm in the shipping build)
    ELSE
eval_addr:
                call    eval
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret
    ENDIF

; --- eval_chan: evaluate a file-channel-number expression. eval raises what the expression
; itself gets wrong (`PRINT#1+0*(1/0)`, `INPUT#A$`); the address-domain int coercion raises
; Overflow for an out-of-range value (`INPUT#99999*99999`).
; Shared by INPUT#/LINE INPUT# (files.asm) and PRINT# (print.asm).
; out: DE = channel number, HL past the expr. Clobbers as eval + fac_to_int_addr.
eval_chan:
                call    eval
                push    hl
                call    fac_to_int_addr     ; out of the int domain: Overflow raised
                pop     hl
                ret

; --- fac_to_int_strict_reset: fac_to_int_strict, then FACTYP := 2. The shared tail for
; expr.asm's logical, \ and MOD operand sites (ev_xor/ev_or/ev_and/ev_not/ev_mod/ev_idiv),
; each of which needs the reset right after the conversion (spec §1 bullet 4). Clobbers as
; fac_to_int_strict, +A.
fac_to_int_strict_reset:
                call    fac_to_int_strict
                jp      set_factyp2

; =============================================================================
; Widening loaders (spec §1 bullet 1)
; =============================================================================

; --- widen_fac_to / widen_lhsframe_to: HL = dest FPNUM base. Two entry points sharing one
; unpack body (wsrc_go): the FAC/FACTYP globals or the LHS_FAC/LHS_FACTYP frame, both
; [lead+mantissa byte][type byte] sources. (WSRC) holds the source's mantissa address; the
; type rides in A. Fills dest: sign, dexp (signed -64..63), dig[0..13] (zero-padded to 14
; for a single; dig[14]=0, meaningless for a fresh operand). A source lead byte of 0 ->
; canonical zero (sign=0, dexp=0, all digits 0). Clobbers A, B, C, D, E, H, L.
widen_fac_to:
                ld      a,(FACTYP)          ; A = the type (2/4/8)
                ld      de,FAC
                jr      wsrc_go
widen_lhsframe_to:
                ld      a,(LHS_FACTYP)
                ld      de,LHS_FAC
wsrc_go:
                ld      (WSRC),de
wsrc_go_nows:                               ; pubent-math.inc's: a source WSRC would overlap
                ld      b,a                 ; B = the type until the mantissa count
                ld      a,(de)              ; HL (dest base) is never touched here
                or      a
                jr      nz,wsrc_nz
                ld      b,18
                jp      zero_fill           ; tail call
wsrc_nz:
                ld      c,a                 ; C = the lead byte
                and     $80
                ld      (hl),a              ; sign: 0 / $80
                inc     hl
                xor     c                   ; A = lead AND $7F (sign bit cleared)
                sub     64                  ; CF iff dexp < 0 (exponent below 64);
                ld      (hl),a              ; `ld` / `inc hl` leave CF alone
                inc     hl
                sbc     a,a                 ; dexp's high byte: $FF iff negative, else 0
                ld      (hl),a
                inc     hl                  ; HL -> dest dig[0]
                                            ; DE is still the source (nothing above moves it)
                ld      a,b
                cp      8                   ; Z = a double
                ld      b,7
                ld      a,1                 ; pad: dig[14] alone
                jr      z,wsrc_mbytes_ok
                ld      b,3
                ld      a,9                 ; pad: dig[6..14]
wsrc_mbytes_ok:
                push    af                  ; A = the pad count, kept across the loop
                inc     de                  ; DE -> source's mantissa byte 0
                ld      c,$0F               ; the nibble mask
wsrc_unpack:
                ; C holds the nibble mask and the byte is re-read for the low nibble: `and c` is smaller
                ; and faster than `and $0F`, which more than pays for the second read. Hot loop:
                ; FOR/NEXT unpacks the loop variable on every iteration. Nothing after the loop reads C.
                ; Evidence: evidence/nextcost_counts.out.
                ld      a,(de)
                rrca
                rrca
                rrca
                rrca
                and     c
                ld      (hl),a
                inc     hl
                ld      a,(de)
                and     c
                ld      (hl),a
                inc     hl
                inc     de
                djnz    wsrc_unpack
                pop     af
                ld      b,a                 ; B = the pad count
                jp      zero_fill           ; tail call

; --- widen_int_to: HL = dest FPNUM base, DE = signed int16 -> fills dest. Derives sign +
; magnitude, then continues in widen_uint_to, whose zero check also covers DE=0.
; Clobbers as widen_uint_to.
widen_int_to:
                push    hl                  ; guard dest (abs16 clobbers DE)
                ex      de,hl               ; HL = value
                call    abs16               ; HL=|value|, A=sign
                ex      de,hl               ; DE = |value|
                pop     hl                  ; HL = dest restored
                jp      widen_uint_to
; =============================================================================
; LHS machine-stack frame + operand dispatch helpers
; =============================================================================

; --- push_lhs_frame: DE = the lhs -> push the lhs frame, sized by its type ---
; and set FACTYP := 2. The matching combine_* pops the frame
; (pop_lhs_and_probe, basic/input.asm). Top first:
;
;     [FACTYP]  then  int16 (2): the lhs DE                       -> 4 B
;                     single (4, or 3: < 5): FAC+0, FAC+2          -> 6 B
;                     double (8: > 5): FAC+0, +2, +4, +6           -> 10 B
;
; Each type keeps only what its readers read, so a pending `1+(` costs what the VG-8020 holds
; per level: 8 + the operand's width (spec-basic-deepexpr-guard.md §5.3):
;   * an int16 lhs is its DE (FP_LHSVAL); LHS_FAC is never read when
;     LHS_FACTYP = 2;
;   * a float lhs is its FAC bytes; its DE is never read (FP_LHSVAL is read
;     only under LHS_FACTYP = 2), so it is not pushed;
;   * a single needs FAC+0..3 alone: widen_lhsframe_to (wsrc_go) reads a lead
;     byte and 3 mantissa bytes for any type but 8, and 7 for 8. The split is
;     `cp 5` on both sides. No type is 5 (FACTYP is only ever 2 3 4 8), and
;     pop_lhs_and_probe's NZ relies on that.
;
; The return address is popped into HL first because the frame must stay on
; the stack after this routine returns; pushes on top of our own return
; address would bury it. The int path returns with `jp (hl)` (FACTYP is already
; 2). The float path moves the return address to DE (the float lhs's DE is
; dead), pushes the FAC words through HL, and resets FACTYP inline; a
; `push de / jp set_factyp2` tail is 23 T slower, which the double path cannot
; pay.
; The call must stay open-coded (`call push_lhs_frame`) at all four sites (the
; climber's two shifts, basic/expr.asm; NEXT's two, basic/program.asm): a
; helper wrapping it would put its own return address inside the frame.
; Clobbers A, DE, HL; BC is kept (the climber's relational shift holds the
; relation bits in C across this call). Returns A = 2. FACTYP is reset after
; the capture.
; returns ON TOP of a frame sized by FACTYP (int 4 B, single 6 B, double 10 B)
; z80flow: stack-effect var
; Evidence: evidence/arithnest_run.out.
push_lhs_frame:
                pop     hl                  ; HL = our own return address
                ld      a,(FACTYP)
                cp      2
                jr      nz,plf_fac
                push    de                  ; an int16 lhs: its value ...
                push    af                  ; ... under [FACTYP]
                jp      (hl)                ; FACTYP is already 2
plf_fac:
                cp      3
                jp      z,cl_lhs_str        ; a string (basic/expr.asm); HL = the return address
                ex      de,hl               ; DE = the return address
                cp      5
                jr      c,plf_sgl           ; single: FAC+0..3 only
                ld      hl,(FAC+6)
                push    hl
                ld      hl,(FAC+4)
                push    hl
plf_sgl:
                ld      hl,(FAC+2)
                push    hl
                ld      hl,(FAC+0)
                push    hl
                push    af                  ; [FACTYP] on top
                ld      a,2
                ld      (FACTYP),a          ; FACTYP := 2 after the capture
                ex      de,hl
                jp      (hl)

; (pop_lhs_and_probe lives in basic/input.asm)

; --- set_factyp_int_ret: FACTYP := 2, ret. Shared tail for combine_add/sub/
; mul's int-fast-path success returns (the result value is already in DE).
; Clobbers A. An alias of expr.asm's set_factyp2.
set_factyp_int_ret equ set_factyp2

; --- widen_lhs_operand: HL = dest FPNUM base. Dispatches on LHS_FACTYP to --
; either widen_int_to(FP_LHSVAL) or widen_lhsframe_to. Clobbers as whichever
; it calls.
widen_lhs_operand:
                ld      a,(LHS_FACTYP)
                cp      2
                jp      nz,widen_lhsframe_to
                ld      de,(FP_LHSVAL)
                jr      widen_int_to

; --- widen_rhs_operand: HL = dest FPNUM base, DE = the RHS's plain int -----
; value (used iff FACTYP==2). Dispatches on the current (live) FACTYP.
; Clobbers as whichever it calls.
widen_rhs_operand:
                ld      a,(FACTYP)          ; not factyp_is2: that is page 1, and a disk ROM's MKS$ / MKD$ reach
                cp      2                   ; here through FRCSNG with the disk ROM in page 1
                jr      z,widen_int_to
                jp      widen_fac_to
; --- widen_both_operands: DE = the rhs's plain int value -> stash into ----
; FP_TMP_B, widen ARGA<-lhs and ARGB<-rhs. The shared prelude of the float
; paths of combine_add/sub/mul/cmp/div_float. Clobbers as widen_lhs_operand +
; widen_rhs_operand.
widen_both_operands:
                ld      (FP_TMP_B),de
                ld      hl,ARGA
                call    widen_lhs_operand
                ld      hl,ARGB
                ld      de,(FP_TMP_B)
                jr      widen_rhs_operand   ; tail call

; --- xor_sign: ARGA_SIGN := A = ARGA_SIGN XOR ARGB_SIGN, masked to bit 7: the
; result sign for * and / (shared by fp_mul and fp_div). Clobbers A, HL.
xor_sign:
                ld      hl,ARGA+FPNUM_SIGN
                ld      a,(ARGB+FPNUM_SIGN)
                xor     (hl)
                and     $80
                ld      (hl),a
                ret

; =============================================================================
; abs16
; =============================================================================

; --- abs16: HL = signed int16 -> HL = |HL|, A = the original sign (0/$80). -
; Used by combine_mul for both operands. Clobbers A, DE.
abs16:
                ld      a,h
                and     $80
                ret     z
                push    af
                ex      de,hl
                call    neg_de_hl           ; HL = -DE
                pop     af
                ret

; (mul16x16_32 lives in basic/input.asm)

; =============================================================================
; combine_* -- expr.asm binary-operator dispatch entry points
; =============================================================================
; Called with the LHS frame already pushed via push_lhs_frame ([FACTYP] on
; top, then the lhs DE (an int16 lhs) or its 4 / 8 FAC bytes (a single / a
; double)) and DE/FACTYP/FAC holding the just-evaluated RHS. Each pops the
; frame (into LHS_FACTYP and FP_LHSVAL or LHS_FAC: pop_lhs_and_probe), decides
; int fast path vs BCD widen-and-combine, and returns DE = result with FACTYP
; set (2 for the int paths, 8 via round_and_finalize for any float path).

; --- arga_dig_iszero: HL := ARGA+FPNUM_DIG, then dig15_iszero ---------------
; dig15_iszero preserves HL, so the caller sees HL = ARGA+FPNUM_DIG and Z.
; Kept in the low region, not page 1: two of its callers are in the resident
; closure that sub page-1 tenants reach (check_tenant_closure).
arga_dig_iszero:
                ld      hl,ARGA+FPNUM_DIG
                jp      dig15_iszero

; A float `+ - *` whose operands both hold exact int16 values runs on the int
; path: `A=I+7` with I a default-type (double) loop counter would otherwise be
; a BCD widen plus fp_add. The float arms below (caddsub_float, cmul_float)
; first ask fx_cvt whether each operand is an exact int16 (nx_pki over its
; packed bytes; an int16 operand is one already). If both are, they call the
; int path (caddsub_int / cmul_int) on those values and fx_tail turns its
; answer into what the BCD path would have left:
;   * the int path's own exact answer (FACTYP = 2, DE): a nonzero one is packed
;     by nx_pack into FAC+0..3 over a zeroed FAC+1..7 (the bytes
;     round_and_finalize's arga_pack_fac writes for an exact integer of at most
;     five digits) and leaves through fac_dbl_int16, the BCD path's own tail,
;     so FACTYP = 8 and CVT_MODE / CVT / WSRC come out of the same flt_to_int16
;     over the same FAC. A zero answer leaves through raf_zero_ok, the BCD
;     path's zero tail, with C = 0, the C every int-valued zero reaches it
;     with;
;   * an int path that overflowed has already run the BCD op itself, through
;     widen_both_operands on the original operands (FACTYP = 8); fx_tail hands
;     that back as it stands.
; Never taken: a fraction, a value past int16, -32768 as a float (nx_pki), a
; zero lead byte over a nonzero mantissa or a "negative zero" ($80 lead), and
; an int16 rhs of $8000: for '-' the int path keeps that one as int16 (no
; promotion), which a float operand must not inherit. Then the float arm runs
; the BCD path.
; Canonical operands only, as for nx_fast: a mantissa with a leading 0 digit
; ($42 $05 = 5) or a nibble above 9, which only POKE or CVS / CVD of foreign
; bytes can produce, is read by nx_pki as the integer its digits spell and gets
; the canonical answer, where the BCD add could keep the odd form.
; Page 1 is mapped here: combine_* are reached only from main page-1 code (the
; climber's cl_leaf, NEXT), never from a tenant.

; --- combine_add / combine_sub: ev_e's '+'/'-' sites. Two thin entry points
; sharing one body (FP_OPMODE, own scratch, 0=add/1=sub). The int fast path
; differs only in adc-vs-sbc (both set P/V on signed 16-bit overflow, unlike
; plain ADD HL,ss) and which BCD op to promote into; the float path differs
; only in which BCD op to call. Clobbers A, B, C, D, E, H, L.
; each combine_* starts with pop_lhs_and_probe, which takes push_lhs_frame's typed
; frame off its caller's stack: a data-dependent effect for the caller
; z80flow: stack-effect var
; Evidence: evidence/loopprof_host.out, evidence/loopprof_host.py, tests/test_intfast.py.
combine_add:
                xor     a
                jr      caddsub_go
; as combine_add
; z80flow: stack-effect var
combine_sub:
                ld      a,1
caddsub_go:
                ld      (FP_OPMODE),a
                call    pop_lhs_and_probe
                jr      nz,caddsub_float
                ld      hl,(FP_LHSVAL)
caddsub_int:                                ; HL = the lhs, DE = the rhs
                ld      a,(FP_OPMODE)
                or      a                   ; CF=0 (needed by adc/sbc) + tests the mode
                jr      nz,caddsub_int_sub
                adc     hl,de
                jr      caddsub_int_check
caddsub_int_sub:
                sbc     hl,de
caddsub_int_check:
                jp      po,caddsub_ok       ; P/V clear -> no signed overflow
                ; Overflowed. Promote to a double, except for a subtract whose
                ; RHS is $8000: there the reference's int subtract wraps mod
                ; 65536 and never promotes (`0-cint(-32768)` prints -32768,
                ; `32767-cint(-32768)` prints -1; docs/fixpoint8000-msx1-sweep.md
                ; §5.4). $8000 is its own two's-complement negation, so an
                ; `a + neg16(b)` subtract could not see the overflow at all.
                ; `sbc hl,de` has already produced the wrapped value, so the
                ; quirk is just a suppressed promotion. '+' is not exempt
                ; (`(-32768\1)+(-32768\1)` promotes to -65536), which is why
                ; the operation mode is tested and not just DE.
                or      a                   ; A still holds FP_OPMODE
                jr      z,caddsub_old       ; '+' -> always promote
                ld      a,d
                xor     $80
                or      e
                jr      nz,caddsub_old      ; '-' promotes, unless the RHS is $8000
caddsub_ok:
                ex      de,hl
                jp      set_factyp_int_ret
caddsub_float:
                call    fx_cvt              ; NC: HL = the lhs, DE = the rhs, both
                jr      c,caddsub_old       ; exact int16s
                call    caddsub_int
                jr      fx_tail
caddsub_old:                                ; the float path, and the int path's
                call    widen_both_operands ; promotion (DE = the rhs either way)
caddsub_disp:
                ld      a,(FP_OPMODE)
                or      a
                jp      z,fp_add
                jp      fp_sub

; --- combine_mul: ev_t's '*' site. The int path checks the signed 16-bit
; product against the sign-dependent bound (32767 positive / 32768 negative)
; via a full unsigned 32-bit magnitude product (mul16x16_32): mul16's
; low-16-only result can't distinguish "exact" from "wrapped".
; as combine_add
; z80flow: stack-effect var
combine_mul:
                call    pop_lhs_and_probe
                jp      nz,cmul_zero        ; a float operand: zero products first
                                            ; (basic/pubent-ptrget.inc), then cmul_float
                ld      hl,(FP_LHSVAL)
cmul_int:                                   ; HL = the lhs, DE = the rhs
                ; The product's sign rides C (abs16 and mul16x16_32 keep it) and
                ; the rhs rides the stack. The 32767/32768 bound is one borrow
                ; (`cp $80` -> CF = positive, then 32768 - P - CF).
                push    de                  ; the rhs, for cmul_overflow
                push    de
                call    abs16               ; HL=|lhs|, A=lhs sign (0/$80)
                ld      c,a
                ex      (sp),hl             ; HL = the rhs, (SP) = |lhs|
                call    abs16               ; HL=|rhs|, A=rhs sign
                xor     c
                ld      c,a                 ; C = the product's sign
                ex      de,hl               ; DE = |rhs|
                pop     hl                  ; HL = |lhs|
                call    mul16x16_32         ; DE:HL = the 32-bit unsigned product
                ld      a,d
                or      e
                jr      nz,cmul_overflow    ; high word nonzero -> definitely > 32768
                ex      de,hl               ; DE = P
                ld      hl,32768
                ld      a,c
                cp      $80                 ; CF = a positive product
                sbc     hl,de               ; 32768-P-CF: borrows iff P is over the
                jr      c,cmul_overflow     ; sign's bound (32767 / 32768 negative)
                pop     hl                  ; drop the rhs
                or      a                   ; A = the sign still: NZ = negative
                call    nz,neg_de           ; DE = -DE (float.asm)
                jp      set_factyp_int_ret
cmul_overflow:
                pop     de                  ; DE = the rhs, as widen_both_operands
cmul_old:                                   ; wants it (the float path's is live)
                call    widen_both_operands
                jp      fp_mul        ; overflow raises inside
cmul_float:
                call    fx_cvt              ; NC: HL = the lhs, DE = the rhs, both
                jr      c,cmul_old          ; exact int16s
                call    cmul_int
; --- fx_tail: the int path came back from a float arm's exact-int16 detour ------
; FACTYP = 2: DE is its exact answer -> the BCD path's FAC and tail. Otherwise
; it overflowed into the BCD op, whose answer (FAC, DE and every register) is
; final: AF, the one pair the test below takes, is put back.
fx_tail:
                push    af
                call    factyp_is2
                jr      z,fxt_int
                pop     af
                ret
fxt_int:
                pop     hl                  ; (the int path's AF: dead)
                xor     a
                call    fac_zero_mantissa   ; FAC+1..7 := 0 (A = 0); DE untouched
                ex      de,hl               ; HL = the answer
                ld      a,h
                or      l
                ld      c,a                 ; a zero: C = 0, as the BCD path's
                jp      z,raf_zero_ok       ; zero tail is reached with it
                ld      de,FAC
                call    nx_pack             ; FAC+0..3: lead + three BCD pairs
                jp      fac_dbl_int16       ; FACTYP := 8, DE := flt_to_int16

; --- fx_cvt: are both operands of a float `+ - *` exact int16s? ------------
; In: the popped lhs (LHS_FACTYP; FP_LHSVAL or LHS_FAC), the rhs (FACTYP; DE or
; FAC). Out: NC, HL = the lhs, DE = the rhs; or CF (one is not, or the rhs is
; the int16 $8000), DE then still the rhs's own DE when that rhs is an int16
; (the only case widen_rhs_operand reads it). Clobbers A, BC, HL (and DE on a
; float rhs, whose DE nothing reads).
fx_cvt:
                call    factyp_is2
                jr      z,fxc_rint          ; an int16 rhs is its DE
                ld      b,a                 ; B = the type = the byte count (4 / 8)
                ld      hl,FAC
                call    nx_pki              ; NC: DE = its exact value
                ret     c
fxc_rint:
                ld      a,d
                xor     $80
                or      e
                scf
                ret     z                   ; $8000 (only an int16 can be): the int path's
                                            ; '-' would keep it int16, the BCD path not
                ld      hl,(FP_LHSVAL)
                ld      a,(LHS_FACTYP)
                cp      2
                ret     z                   ; NC: an int16 lhs is FP_LHSVAL
                push    de
                ld      b,a
                ld      hl,LHS_FAC
                call    nx_pki              ; NC: DE = the lhs's exact value
                ex      de,hl
                pop     de
                ret

; --- combine_div_float: ev_t's '/' site. Always float ----------------------
; ('/' is always real division, always double).
; as combine_add
; z80flow: stack-effect var
combine_div_float:
                call    pop_lhs_and_probe   ; ZF result ignored -- '/' is always
                                            ; float regardless
                call    widen_both_operands
                call    argb_dig_iszero     ; a zero divisor is raised here, at once,
                ld      a,11                 ; with VALTYP 8, as the VG-8020 does;
                                            ; fp_div's own test stays
                                            ; Evidence: evidence/deferr_side_run.out.
                jp      z,raise_now8
                jp      fp_div        ; overflow raises inside

; =============================================================================
; combine_pow -- ev_pw's `^` site
; =============================================================================
; Always float (like combine_div_float; docs/mathpack.md §5). Every
; disposition/classification
; decision is made here, never in the tenant: `A` is not preserved across
; CALSLT, so a domain/error status byte can't ride back from fp_pow in a
; register; only CF (subrom_call's "sub-ROM absent" signal) is reliable.
; Classifying y here also means the tenant never needs an fp_cmp against
; literal "32767"/"32768" bounds: this routine reads ARGB's own dexp/digit
; fields directly and hands the tenant a pre-decided (n, mode) pair.
;
; Ladder, evaluated in this order:
;   1) y==0            -> result 1.0 (double), incl. 0^0=1.
; 2) x==0             -> y>0: 0 ; y<0: Division by zero.
;   3) y integer-valued AND -32768<=y<=32767 -> int path: n:=|y| (uint16,
;      32768 representable), n rides to the tenant in DE, j bit0:=(y<0),
;      bit7:=0. "integer-valued" = every digit at index>=dexp is 0, for
;      1<=dexp<=5 (dexp<=0 -> fractional; dexp>5 -> out of int16 -> fractional).
;      At dexp==5 the 5-digit integer part must also clear the asymmetric bound
;      (32767 if y>=0, 32768 if y<0) or it falls through to fractional
;      (`(-1)^32768` -> Illegal function call vs `(-1)^-32768`=1).
;   4) else (fractional y, or integer-valued y outside int16): x<0 ->
; Illegal function call; x>0 -> dispatch the tenant's
;      EXP(y*LOG(x)) path, j:=$80.
;
; The tenant (sub/fp_pow.asm, SUBROM_IDX_POW) receives x in ARGA, y in ARGB
; (untouched by this classification; the frac path needs it verbatim), n in DE
; and j in L. It is compute-only (leaves FAC correct; an Overflow is raised
; inside it), so the tail here is evmc_log's shape: FACTYP:=8 + flt_to_int16,
; unconditionally, after the CALSLT.
; as combine_add
; z80flow: stack-effect var
combine_pow:
                call    pop_lhs_and_probe   ; ZF ignored -- ^ is always float
                call    widen_both_operands ; ARGA := x (lhs), ARGB := y (rhs)

                ; --- 1) y == 0 -> result 1.0 (double), incl. 0^0=1 ---------
                call    argb_dig_iszero
                jr      nz,cpow_y_nonzero
                ld      hl,ARGA             ; A = 0: dig15_iszero's Z exit
                ld      de,1
                call    widen_uint_to       ; ARGA := 1.0 (exact)
                jp      round_and_finalize  ; FAC:=1.0 double, FACTYP:=8, DE
cpow_y_nonzero:
                ; --- 2) x == 0: y>0 -> 0 ; y<0 -> Division by zero ---------
                call    arga_dig_iszero
                jr      nz,cpow_x_nonzero
                ld      a,(ARGB+FPNUM_SIGN)
                or      a
                jp      z,raf_zero_ok       ; x = 0, y > 0: the shared zero tail
                ld      a,11
                jp      raise_now           ; Division by zero, at once
cpow_x_nonzero:
                ; --- 3) classify y (ARGB record; no fp_* calls needed) -----
                ld      hl,(ARGB+FPNUM_DEXP)
                ld      a,h
                or      a
                jp      m,cpow_frac         ; dexp<0 -> fractional
                ld      a,l
                or      a
                jr      z,cpow_frac         ; dexp==0 -> fractional
                cp      6
                jr      nc,cpow_frac        ; dexp>5 -> out of int16 -> frac
                ; 1<=dexp<=5: integer-valued iff dig[dexp..13] are all 0
                ex      de,hl               ; DE := dexp (H = 0 here: it is 0 or $FF,
                                            ; and $FF went to cpow_frac above)
                ld      c,e                 ; C := dexp (survives the scan)
                ld      hl,ARGB+FPNUM_DIG
                add     hl,de               ; HL -> dig[dexp]
                ld      a,14
                sub     c
                ld      b,a                 ; B := 14-dexp (fractional digits)
cpow_intscan:
                ld      a,(hl)
                or      a
                jr      nz,cpow_frac        ; a nonzero fractional digit -> frac
                inc     hl
                djnz    cpow_intscan
                ld      a,c
                cp      5
                jr      nz,cpow_int_word    ; 1<=dexp<=4: n <= 9999, no bound to clear
cpow_dexp5:
                ; dexp==5: asymmetric bound compare vs 32767(y>=0)/32768(y<0),
                ; using float.asm's tkf_ref32767/32768 tables
                ld      de,tkf_ref32768
                ld      a,(ARGB+FPNUM_SIGN)
                or      a
                jr      nz,cpow_d5_cmp
                ld      de,tkf_ref32767
cpow_d5_cmp:
                push    de
                ld      hl,ARGB+FPNUM_DIG
                ld      b,5
                call    dig15_cmp           ; A=1(<)/2(=)/4(>)
                pop     de
                cp      4
                jr      z,cpow_frac         ; > bound -> fractional path
                ld      c,5                 ; C := dexp again (dig15_cmp clobbered it)
cpow_int_word:
                ld      hl,ARGB+FPNUM_DIG
                ld      b,c                 ; n := digits[0..dexp-1]
                call    dig_to_word         ; DE := n (0..32768), rides to the tenant
                ld      a,(ARGB+FPNUM_SIGN)
                rlca                        ; A = j: the sign 0/$80 -> bit0 = y negative,
                                            ; bit7 = 0 (int)
                jr      cpow_dispatch
cpow_frac:
                ; --- 4) fractional y (or int-valued y outside int16) -------
                ld      a,(ARGA+FPNUM_SIGN)
                xor     $80                 ; x > 0: A = j = $80 (bit7: frac path), NZ
                jr      nz,cpow_dispatch
                ld      a,5
                jp      raise_now8          ; (-x)^frac: at once, VALTYP 8
cpow_dispatch:
                ld      l,a                 ; j rides to the tenant in L
                push    ix                  ; save the parser's text-position
                                            ; pointer: subrom_call/CALSLT
                                            ; clobbers all registers, and IX
                                            ; is the token cursor here
                ld      ix,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_POW
; cpow_tail is a zero-byte label shared with evmc_dispatch (basic/expr.asm),
; which jumps here. Entry contract: IX = the tenant entry, the text cursor
; pushed once beneath the return address.
cpow_tail:
                call    subrom_call         ; CF=1 iff sub-ROM absent. Result
                                            ; in FAC (compute-only tenant).
                pop     ix
                jp      c,subrom_absent_error
                jp      fac_dbl_int16

; --- combine_cmp: ev_rel's numeric-compare site. Both-int -> cmp16_bits ----
; (tail-called). Any float -> widen both to double + fp_cmp. FACTYP is always
; reset to 2 (a relational always yields an int -1/0), and the relation bit is
; returned in A as cmp16_bits' caller (ev_rel, expr.asm) expects.
; Preserves BC: the caller (expr.asm's cl_red_rel) still holds the requested
; relation bits in C across this call (its `and c` intersect comes right
; after). cmp16_bits leaves BC alone, but the float path's widen/BCD core
; clobbers everything, so it saves/restores BC itself.
; as combine_add
; z80flow: stack-effect var
combine_cmp:
                call    pop_lhs_and_probe
                jr      nz,ccmp_float
                call    set_factyp2
                ld      hl,(FP_LHSVAL)
                jp      cmp16_bits          ; tail call: A = relation bit
ccmp_float:
                push    bc                  ; C = ev_rel's requested relation bits
                call    widen_both_operands
                call    fp_cmp
                ld      e,a                 ; E = relation bit (DE is dead here:
                                            ; ev_rel overwrites it with the -1/0
                                            ; result right after the intersect)
                call    set_factyp2
                pop     bc
                ld      a,e
                ret

; =============================================================================
; Signed \ and MOD
; =============================================================================

; --- sdivmod_zerocheck: DE=dividend, BC=divisor -> divisor-0 shared gate. --
; Both signed_div_de_bc and signed_mod_de_bc start here: divisor 0 raises
; Division by zero. Otherwise falls
; into sdivmod_mag below. Clobbers A.
sdivmod_zerocheck:
                ld      a,b
                or      c
                ret     nz
                ld      a,11
                jp      raise_now           ; `\` / MOD by 0, at once

; --- sdivmod_mag: DE=dividend, BC=divisor (both SIGNED int16, divisor -----
; already confirmed nonzero) -> DE=quotient magnitude, HL=remainder
; magnitude, (FP_RSIGN)=the dividend's sign (0/$80): what signed_mod_de_bc
; needs as its result sign, and half of what signed_div_de_bc needs (XORed
; with the divisor's sign, computed inline where it's used). Clobbers A, B, C,
; D, E, H, L.
sdivmod_mag:
                ex      de,hl               ; HL = dividend
                call    abs16               ; HL=|dividend|, A=dividend's sign
                ld      (FP_RSIGN),a
                push    hl                  ; guard |dividend| (abs16 clobbers DE)
                ld      h,b
                ld      l,c                 ; HL = divisor
                call    abs16               ; HL=|divisor|, A=divisor's sign (unused)
                ld      b,h
                ld      c,l                 ; BC = |divisor|
                pop     de                  ; DE = |dividend|
                jp      udiv16              ; tail call: DE=quotient(mag), HL=
                                            ; remainder(mag) (expr.asm)

; --- signed_div_de_bc: DE=dividend, BC=divisor (both SIGNED int16) -------
; -> DE = truncating signed quotient. Divisor 0 -> Division by zero. Quirk:
; -32768\-1 -> +32768, which escapes int16 without an error; it is realised by
; promoting that one case to a double (FAC := 32768.0, FACTYP=8, DE := silent
; flt_to_int16 of it). Clobbers A, B, C, D, E, H, L.
signed_div_de_bc:
                call    sdivmod_zerocheck
                ld      a,b                 ; B/D still hold the original signed
                                            ; values (sdivmod_mag hasn't run), so
                                            ; their sign bits are live
                xor     d
                and     $80
                push    af                  ; stash the quotient's intended sign
                                            ; across sdivmod_mag, which overwrites
                                            ; B/D with magnitudes
                call    sdivmod_mag         ; DE=quot(mag), (FP_RSIGN)=dividend sign
                pop     af
                ld      (FP_RSIGN),a        ; overwrite with the quotient's own sign
                or      a
                jr      z,sdiv_applied
                call    neg_de              ; DE = -DE (float.asm)
sdiv_applied:
                ld      a,(FP_RSIGN)
                or      a
                ret     nz                  ; a negative quotient never escapes int16
                                            ; (magnitude 32768 only in the +32768 case)
                ld      a,d
                cp      $80
                ret     nz
                ld      a,e
                or      a
                ; DE == $8000 with the intended sign positive -> the true value
                ; is +32768, which does not fit int16: promote to double.
                jp      z,flt_ret_32768
sdiv_ret:
                ret

; --- signed_mod_de_bc: DE=dividend, BC=divisor (both SIGNED int16) -------
; -> DE = truncating signed remainder (sign = the dividend's sign). Divisor 0
; -> Division by zero. Never escapes int16 (remainder magnitude < divisor magnitude <= 32768).
; Clobbers A, B, C, D, E, H, L.
signed_mod_de_bc:
                call    sdivmod_zerocheck
                call    sdivmod_mag         ; HL=remainder(mag), (FP_RSIGN)=dividend sign
                ex      de,hl               ; DE = remainder magnitude
                ld      a,(FP_RSIGN)
                or      a
                ret     z
                jp      neg_de              ; DE = -DE (float.asm)

; --- widen_uint_to: HL = dest FPNUM base, A = sign (0/$80), DE = UNSIGNED --
; magnitude (0..65535) -> fills dest. Takes an already-separated sign+magnitude
; pair (needed for the -32768\-1 escape quirk above, whose true magnitude is
; 32768, which a signed int16 register cannot hold, so widen_int_to's
; sign-from-bit15 derivation cannot be used). Clobbers A, B, C, D, E, H, L.
; The record is zeroed first (which is also the whole answer for 0), and the
; digits div10 produces least significant first are pushed and popped back most
; significant first. Five digits at most, so the stack peaks 10 B deep.
widen_uint_to:
                ld      c,a                 ; C = sign (zero_fill keeps C and DE)
                push    hl                  ; dest base
                ld      b,18
                call    zero_fill           ; dest := +0.0, all 18 bytes; B = 0
                ld      a,d
                or      e
                pop     hl                  ; HL = dest base
                ret     z                   ; magnitude 0: +0.0, never -0.0
                ld      a,c
                and     $80
                ld      (hl),a              ; sign
                inc     hl                  ; HL -> dexp lo (dexp hi is 0 already)
                ex      de,hl               ; HL = magnitude, DE -> dexp lo
                ; A magnitude under 100 needs no division (div10 is a slow
                ; 16-step binary divide, and stored integers are mostly small):
                ; tens by subtracting 10, at most nine times.
                ld      a,h
                or      a
                jr      nz,wu_slow
                ld      a,l
                cp      100
                jr      nc,wu_slow
wu_tens:
                cp      10
                jr      c,wu_small          ; A = ones, B = tens (B = 0 after zero_fill)
                sub     10
                inc     b
                jr      wu_tens
wu_small:
                ex      de,hl               ; HL -> dexp lo
                ld      c,a                 ; C = ones
                ld      a,b
                or      a
                jr      z,wu_one
                ld      (hl),2              ; dexp 2: tens, ones
                inc     hl
                inc     hl
                ld      (hl),b
                inc     hl
                ld      (hl),c
                ret
wu_one:
                ld      (hl),1              ; dexp 1: one digit
                inc     hl
                inc     hl
                ld      (hl),c
                ret
wu_slow:
                ld      c,b                 ; C = digit count := 0 (B = 0 after zero_fill;
                                            ; not B itself: div10 clobbers it)
wu_digloop:
                call    div10               ; HL /= 10, A = next digit, LSD first
                push    af                  ; stacked: the pops come back MSD first
                inc     c
                ld      a,h
                or      l
                jr      nz,wu_digloop
                ld      a,c
                ld      (de),a              ; dexp lo = N (1..5)
                inc     de
                inc     de                  ; DE -> dig[0]
                ld      b,c
wu_rev_lp:
                pop     af
                ld      (de),a
                inc     de
                djnz    wu_rev_lp
                ; wu_digloop pushed one AF per digit, counted in C; wu_rev_lp popped B = C
                ; z80flow: depth 0
                ret

; =============================================================================
; fp_trunc -- float->float truncate-toward-zero primitive
; =============================================================================

; --- fp_trunc: ARGA (an already-widened FPNUM: sign/dexp/dig[0..13]; guard --
; dig[14] not read) -> zero every mantissa digit at or past the decimal point,
; leaving the integer part untouched -- truncation toward 0. In place on
; ARGA; does not pack FAC or touch FACTYP (the expr.asm callers do that once
; they know which precision to preserve: INT/FIX may return single or
; double, unlike every other fp_* op here, which always promotes to double).
; (docs/spec-basic-math-pack.md §9.2.)
; out: CF set iff at least one nonzero digit was dropped (INT's caller uses
; this to decide its -1 floor adjustment on a negative operand; FIX ignores
; it). Same dexp<=0 "-> |x|<1" classification domain_convert_core uses.
; Clobbers A, B, C, D, E, H, L.
fp_trunc:
                ld      hl,(ARGA+FPNUM_DEXP)
                ld      a,h
                or      a
                jp      m,fpt_allfrac       ; dexp<0 -> |x|<1, whole mantissa is fraction
                ld      a,l
                or      a
                jr      z,fpt_allfrac       ; dexp==0 -> also |x|<1
                cp      14
                jr      nc,fpt_none         ; dexp>=14 -> already a full-range integer,
                                            ; no fractional digit exists to drop
                ; 1<=dexp<=13: zero dig[dexp..13] (14-dexp digits), reporting
                ; whether any of them was nonzero before clearing
                ld      e,a                 ; E = dexp
                ld      d,0
                ld      hl,ARGA+FPNUM_DIG
                add     hl,de               ; HL = &dig[dexp]
                ld      a,14
                sub     e
                ld      b,a                 ; B = count = 14-dexp
                ld      c,0                 ; C = "any nonzero" accumulator
fpt_lp:
                ld      a,(hl)
                or      c
                ld      c,a
                xor     a
                ld      (hl),a
                inc     hl
                djnz    fpt_lp
                ld      a,c
                or      a
                ret     z
                scf
                ret
fpt_none:
                or      a
                ret
fpt_allfrac:
                call    arga_dig_iszero
                                           ; ZF set iff ARGA was already the canonical
                                            ; zero (0 flags no fraction was dropped)
                push    af
                ld      hl,ARGA+FPNUM_DIG
                call    dig15_zero15
                pop     af
                ret     z
                scf
                ret

; --- neg_de_hl: HL = 0 - DE, with `sbc hl,de`'s flags (P/V = int16 overflow,
; the one ev_f_neg reads). Unlike float.asm's neg_de, which negates DE in place
; and keeps HL, this leaves the result in HL. Must stay last in this file:
; subromcall.asm's header rests on this file ending in `ret` (nothing may fall
; forward into subrom_call). A untouched.
neg_de_hl:
                ld      hl,0
                or      a
                sbc     hl,de
                ret
