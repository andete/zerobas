; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; float-arith.asm -- the floating-point arithmetic core, included only inside
; basic/main.asm. It holds the typed binary operators (combine_add, combine_sub,
; combine_mul, combine_div_float, combine_pow, combine_cmp), the operands as doubles
; (dac_dbl, ops_dbl, dbl_int, nx_pack), the store coercions (fac_to_sng, fac_to_dbl),
; conversion of the FAC to integers (domain_convert_core, fac_to_int_*), signed integer
; \ and MOD (signed_div_de_bc, signed_mod_de_bc), the cmp16_bits and div10 leaves that
; must sit in the page-0 low region, and the console row-bound helpers crt_rows / crt_cp.
; The four operations themselves are basic/dacmath.asm. It also includes basic/biosfnk.asm.
; docs/concepts/numbers.md is the behavioural contract this file implements. No
; disassembly anywhere -- every algorithm below is own-design over the MSX2 TH
; BCD number format (basic/float.asm's header); the pinned values (rounding
; ties, overflow/underflow walls, conversion-domain boundaries, signed \/MOD
; results) come from probes/basic/basic_probe_float_arith.py (VG-8020),
; distilled into the spec.
;
; A number is worked on as it is stored: a lead byte (sign, decimal exponent + 64) and
; packed digits, 3 bytes of them for a single and 7 for a double. Every float operation
; is made in double precision: its operands go to DAC (FAC here) and ARG as doubles, and
; it leaves a double in DAC, FACTYP=8 and DE = a silent flt_to_int16 of the result.
;
; Runtime errors (Overflow, Division by zero) are raised at once through raise_now
; (basic/str-engine.asm), which does not return, also from a sub-ROM tenant.
; =============================================================================
; cmp16_bits (page-0 low region)
; =============================================================================
; Signed 16-bit compare HL(lhs) vs DE(rhs) -> A = 1 (lhs<rhs) / 2 (equal) /
; 4 (lhs>rhs). Leaf (no calls); clobbers A, HL, flags; DE preserved.
;
; It lives in page 0 beside bcd_cmp, whose answers it shares: the float core runs
; under the page-1 sub-ROM tenants too (sub/fp_sin.asm). While a page-1 tenant runs,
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
; Its caller is dgt_push in basic/print.asm; detok.inc keeps a separate sub-side copy.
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

; --- zero_fill: HL=ptr, B=count -> zero B bytes at (HL). HL NOT preserved --
; (ends just past the zeroed span).
; Clobbers A, B, HL.
zero_fill:
                xor     a
zf_lp:
                ld      (hl),a
                inc     hl
                djnz    zf_lp
                ret

; --- bcd_cmp: HL -> A, DE -> B, both B bytes long, most significant first --
; -> A = 1 (A<B) / 2 (A==B) / 4 (A>B), as cmp16_bits. Clobbers A, B, C, HL, DE.
bcd_cmp:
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

; --- the zero-result tail: FAC+0..7 := 0, FACTYP := A := 8, DE := 0, B = 0, -
; HL = FAC+8, C untouched.
raf_zero_ok:
                xor     a
                ld      (FAC),a
                call    fac_zero_mantissa   ; B := 0, HL := FAC+8
                ld      a,8
                ld      d,b
                ld      e,b                 ; DE := 0 (B = 0: fac_zero_mantissa's djnz)
                ld      (FACTYP),a
                ret

; --- domain_convert_core: the shared body of both converters. CVT_MODE selects the
; domain: 0 = strict int16 (\, MOD, AND, OR, XOR, NOT; -32769<x<32768, no wrap), 1 = address
; (POKE, VPOKE, HEX$, flt_to_int16 in float.asm; -32769<x<65536, a value >=32768 wraps).
; out: CF clear + DE = result, or CF set + DE = 0 (out of domain; the caller decides between
; an error and silence). Does not check FACTYP==2 (every caller does). Clobbers A, B, C, D, E, H, L.
domain_convert_core:
                ; Fast path: a 1..4-digit integer part is read straight from the packed bytes. dexp 1..4
                ; is <= 9999, in every domain and never a wrap, so the answer is the first dexp digits
                ; (truncated, as dig_to_word) with the sign. Zero, |x| < 1 and dexp >= 5 fall through to
                ; dcc_full. CVT_MODE is read there alone.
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
                call    dcc_digits
dcc_fast_end:
                ld      a,(FAC)
                or      a                   ; CF = 0
                ret     p
                jr      dcc_neg
dcc_full:                                   ; A = the digits in front of the point, less 1
                jr      z,dcc_five
                add     a,a                 ; |x| < 1 (and 0) has bit 7 set: 0, in the domain
                ccf                         ; six digits or more: out of it
dcc_zero:
                ld      de,0
                ret
dcc_five:                                   ; five digits: the first four, then times 10 plus one
                ld      b,4
                call    dcc_digits
                ld      h,d
                ld      l,e
                add     hl,hl
                add     hl,hl
                add     hl,de
                add     hl,hl
                jr      c,dcc_overflow
                ld      a,(FAC+3)
                rrca
                rrca
                rrca
                rrca
                and     $0F
                ld      e,a
                ld      d,0
                add     hl,de
                jr      c,dcc_overflow      ; above 65535
                ex      de,hl
                ld      a,(FAC)
                or      a
                ld      a,d
                jp      p,dcc_pos
                cp      $80                 ; -32768 is the least in either domain
                jr      c,dcc_neg
                or      e
                cp      $80
                jr      z,dcc_neg
dcc_overflow:
                scf
                jr      dcc_zero
dcc_pos:
                or      a
                ret     p
                ld      a,(CVT_MODE)        ; 32768..65535: an address only, and a fraction
                or      a                   ; takes it to the next one
                jr      z,dcc_overflow
                ld      a,(FAC+3)
                and     $0F
                jr      nz,dcc_frac_yes
                ld      a,(FACTYP)
                cp      8
                jr      nz,dcc_whole        ; a single ends here
                ld      hl,(FAC+4)
                ld      a,h
                or      l
                ld      hl,(FAC+6)
                or      h
                or      l
                jr      nz,dcc_frac_yes
dcc_whole:
                xor     a
                ret
dcc_frac_yes:
                inc     de
                or      a
                ret
dcc_neg:
                call    neg_de              ; DE = -DE
                or      a                   ; CF clear
                ret
; dcc_digits: DE = DAC's first B digits (1..4) as a number.
dcc_digits:
                ld      hl,(FAC+1)
                ld      a,l
                ld      l,h
                ld      h,a                 ; HL = digits 0|1|2|3, digit 0 on top
                ld      de,0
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
; Operands as doubles
; =============================================================================

; --- dac_dbl: DAC := the value in hand as a double. In: FACTYP, and DE the value of an
; integer (DAC holds a single or a double already). FACTYP is kept: a single's own four
; bytes stand as they are, so DAC is still that single too. Clobbers A, B, C, DE, HL.
dac_dbl:
                ld      hl,DAC
                ld      a,(FACTYP)
                cp      8
                ret     z
                cp      2
                jr      z,dbl_int
                jr      dbl_tail
; --- dbl_int: the 8 bytes at HL := DE (an int16) as a double. Clobbers A, B, C, DE, HL.
dbl_int:
                push    hl
                ex      de,hl
                call    nx_pack
                pop     hl
dbl_tail:                                   ; a single's last four bytes as a double
                ld      a,l
                add     a,4                 ; no operand crosses a page
                ld      l,a
                ld      b,4
                jp      zero_fill
; --- dbl_uint: the 8 bytes at HL := DE (0..65535) as a double, A its sign (0 / $80; a 0
; has none). Clobbers A, B, C, DE, HL.
dbl_uint:
                push    hl
                call    npk_uint
                pop     hl
                jr      dbl_tail

; --- ops_dbl: a binary operator's two operands. DAC := the left one (LHS_FACTYP, and
; FP_LHSVAL or LHS_FAC), ARG := the right one (FACTYP, and DE or DAC), both doubles.
; Clobbers A, B, C, DE, HL.
ops_dbl:
                ld      a,(FACTYP)
                ld      hl,DAC
                ld      bc,ARG
                call    opd_dbl
                ld      a,(LHS_FACTYP)
                ld      de,(FP_LHSVAL)
                ld      hl,LHS_FAC
                ld      bc,DAC
opd_dbl:                                    ; BC -> the cell, A = the type, DE / HL the source
                cp      2
                jr      nz,opd_float
                ld      h,b
                ld      l,c
                jr      dbl_int
opd_float:
                ld      d,b
                ld      e,c
                push    de
                ld      bc,8
                ldir
                pop     hl
                cp      8
                ret     z
                jr      dbl_tail

; --- fac_to_dbl: DAC := the value in hand as a double, FACTYP := 8, DE := its int16 value.
fac_to_dbl:
                call    dac_dbl
                jp      fac_dbl_int16
; --- flt_ret_32768: the result +32768, which no int16 holds: ABS(-32768), - of it and
; -32768\-1 come here. --- flt_ret_uint: DE = 0..65535 as a double.
flt_ret_32768:
                ld      de,32768
flt_ret_uint:
                ld      hl,DAC
                xor     a
                call    dbl_uint
                jp      fac_dbl_int16
; --- fac_to_sng: DAC := the value in hand as a single: rounded half up to 6 digits.
; --- dac_sng: the same for a double that DAC holds. FACTYP := 4, DE := its int16 value.
; Past the range is Overflow. Clobbers A, B, C, DE, HL.
fac_to_sng:
                call    dac_dbl
dac_sng:
                ld      a,(DAC+4)
                cp      $50
                jr      c,dsn_cut
                ld      hl,DAC+3
                ld      b,3
                call    bcd_up
dsn_cut:
                ld      a,4
                jp      fac_typ_int16

; --- nx_pack: HL = an int16, DE -> a variable's value field -------------------
; Writes [lead][3 BCD pairs] -- what the packed form
; of the same exact value, single or double alike (an int16 has at most
; five digits; a double's last four bytes are already 0, nx_pki said so).
; Clobbers A, BC, DE, HL.
nx_pack:
                ld      a,h
                or      l
                jp      z,npk_zero
                push    de                  ; [dest]
                ld      a,h
                and     $80
                push    af                  ; [sign]
                jr      z,npk_pos
                ex      de,hl
                call    neg_de_hl           ; HL = |value| (32768 stays 32768)
npk_pos:
                ; under 100 (a loop counter) is one pair: tens by subtracting 10, then
                ; [$41|$42][pair][0][0].
                ld      a,h
                or      a
                jr      nz,npk_big
                ld      a,l
                cp      100
                jr      nc,npk_big
                ld      c,h                 ; C = tens (H = 0)
npk_t:
                cp      10
                jr      c,npk_t1
                sub     10
                inc     c
                jr      npk_t
npk_t1:
                ld      b,a                 ; B = ones
                ld      e,$41
                ld      a,c
                or      a
                jr      z,npk_one
                inc     e                   ; two digits: $42
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                or      b                   ; A = tens | ones
                jr      npk_small
npk_one:
                ld      a,b
                add     a,a
                add     a,a
                add     a,a
                add     a,a                 ; A = ones | 0
npk_small:
                ld      c,a                 ; C = the first pair
                xor     a
                ld      b,a                 ; B = 0, and A = 0 for the third (npk_put)
                jr      npk_put
npk_big:
                ld      de,-10000
                call    npk_sub
                ld      c,a                 ; C = d4
                ld      de,-1000
                call    npk_sub
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                ld      b,a
                ld      de,-100
                call    npk_sub
                or      b
                ld      b,a                 ; B = d3 d2
                ld      de,-10
                call    npk_sub
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                or      l                   ; A = d1 d0
                ld      e,$46               ; $40 + six nibbles: 0 d4 d3 d2 d1 d0
npk_byte:
                inc     c
                dec     c
                jr      nz,npk_nib
                ld      c,b                 ; a zero byte in front: shift by a byte
                ld      b,a
                xor     a
                dec     e
                dec     e
                jr      npk_byte
npk_nib:
                ld      d,a
                ld      a,c
                cp      $10
                ld      a,d
                jr      nc,npk_put          ; the leading digit is in the high nibble
                ld      d,4                 ; else shift by a nibble
npk_shl:
                add     a,a
                rl      b
                rl      c
                dec     d
                jr      nz,npk_shl
                dec     e
npk_put:
                ld      d,a                 ; D = the third pair
                pop     af                  ; A = the sign
                or      e                   ; the lead byte
                pop     hl                  ; HL = dest
                ld      (hl),a
                inc     hl
                ld      (hl),c
                inc     hl
                ld      (hl),b
                inc     hl
                ld      (hl),d
                ret
; npk_uint: the same for DE = 0..65535, A = the sign, HL -> the value field.
npk_uint:
                ex      de,hl
                ld      c,a
                ld      a,h
                or      l
                jr      z,npk_zero
                push    de                  ; [dest]
                ld      a,c
                push    af                  ; [sign]
                jp      npk_pos
npk_zero:
                ex      de,hl               ; A = 0: the canonical zero, all four bytes
                ld      b,4
npkz_lp:
                ld      (hl),a
                inc     hl
                djnz    npkz_lp
                ret
; A = how many times -DE fits in HL (one decimal digit); HL reduced. Keeps BC.
npk_sub:
                ld      a,-1
npks_lp:
                inc     a
                add     hl,de
                jr      c,npks_lp
                sbc     hl,de               ; CF = 0 here: undo the last add
                ret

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
;   * a single needs FAC+0..3 alone: ops_dbl takes the lead
;     byte and 3 digit bytes of any type but 8. The split is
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
; set (2 for the int paths, 8 for any float path).

; A float `+ - *` whose operands both hold exact int16 values runs on the int
; path: `A=I+7` with I a default-type (double) loop counter would otherwise be
; a BCD widen plus fp_add. The float arms below (caddsub_float, cmul_float)
; first ask fx_cvt whether each operand is an exact int16 (nx_pki over its
; packed bytes; an int16 operand is one already). If both are, they call the
; int path (caddsub_int / cmul_int) on those values and fx_tail turns its
; answer into what the BCD path would have left:
;   * the int path's own exact answer (FACTYP = 2, DE), made a double by dbl_int, leaves
;     through fac_dbl_int16, the BCD path's own tail;
;   * an int path that overflowed has already run the BCD op itself, through
;     ops_dbl on the original operands (FACTYP = 8); fx_tail hands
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
                call    ops_dbl ; promotion (DE = the rhs either way)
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
                pop     de                  ; DE = the rhs, as ops_dbl
cmul_old:                                   ; wants it (the float path's is live)
                call    ops_dbl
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
                ld      hl,FAC
                call    dbl_int
                jp      fac_dbl_int16       ; FACTYP := 8, DE := flt_to_int16

; --- fx_cvt: are both operands of a float `+ - *` exact int16s? ------------
; In: the popped lhs (LHS_FACTYP; FP_LHSVAL or LHS_FAC), the rhs (FACTYP; DE or
; FAC). Out: NC, HL = the lhs, DE = the rhs; or CF (one is not, or the rhs is
; the int16 $8000), DE then still the rhs's own DE when that rhs is an int16
; (the only case ops_dbl reads it). Clobbers A, BC, HL (and DE on a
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
                call    ops_dbl
                ld      a,(ARG)             ; a zero divisor is raised here, at once,
                or      a
                ld      a,11                ; with VALTYP 8, as the VG-8020 does;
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
;
; In this order:
;   1) y = 0            -> 1 (a double), 0^0 included.
;   2) x = 0            -> y > 0: 0; y < 0: Division by zero.
;   3) y an integer in -32768..32767 -> repeated multiplication: n := |y| in DE, j := (y < 0).
;      Past that range y goes to 4 (`(-1)^32768` is Illegal function call, `(-1)^-32768` 1).
;   4) else x < 0       -> Illegal function call; x > 0 -> EXP(y*LOG(x)), j := $80.
;
; The tenant (sub/fp_pow.asm, SUBROM_IDX_POW) receives x in DAC, y in ARG, n in DE and j in L.
; It leaves the result in DAC; cpow_tail sets FACTYP and DE.
; as combine_add
; z80flow: stack-effect var
combine_pow:
                call    pop_lhs_and_probe   ; ZF ignored -- ^ is always float
                call    factyp_is2
                jr      z,cpow_y_int
                xor     a                   ; y as an int16: 0 when it is outside
                ld      (CVT_MODE),a
                call    domain_convert_core
cpow_y_int:
                push    de
                call    ops_dbl             ; DAC := x, ARG := y
                pop     de
                ld      a,(ARG)
                or      a
                jr      nz,cpow_y_nonzero
                ld      de,1                ; y = 0: 1, for x = 0 too
                jp      flt_ret_uint
cpow_y_nonzero:
                ld      c,a
                ld      a,(DAC)
                or      a
                jr      nz,cpow_x_nonzero
                or      c
                jp      p,raf_zero_ok       ; x = 0, y > 0: 0
                ld      a,11
                jp      raise_now           ; Division by zero, at once
cpow_x_nonzero:
                push    de                  ; y is an integer iff its int16 value is all of it
                ld      hl,HOLD8
                push    hl
                call    dbl_int
                pop     hl
                ld      de,ARG
                ld      b,8
                call    bcd_cmp
                pop     hl
                cp      2
                jr      nz,cpow_frac
                call    abs16
                ex      de,hl               ; DE := n = |y| (1..32768), rides to the tenant
                rlca                        ; A = j: bit 0 = y is negative, bit 7 = 0
                jr      cpow_dispatch
cpow_frac:
                ld      a,(DAC)
                cpl
                and     $80                 ; x > 0: A = j = $80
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
                call    ops_dbl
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
