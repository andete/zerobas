; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; float-arith.asm -- the floating-point arithmetic core, included only inside
; basic/main.asm. It holds the binary operators (op_int, op_dbl, op_pow), the
; operands as doubles (op_right, dac_dbl, opd_dbl, dbl_int, int_bcd), the store coercions (fac_to_sng, fac_to_dbl),
; conversion of the FAC to integers (domain_convert_core, fac_to_int_*), signed integer
; \ and MOD (signed_div_de_bc, signed_mod_de_bc), the cmp16_bits leaf that
; must sit in the page-0 low region, and the console row-bound helper crt_rows.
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
; it leaves a double in DAC and FACTYP=8.
;
; Runtime errors (Overflow, Division by zero) are raised at once through raise_now
; (basic/str-engine.asm), which does not return, also from an overflow ROM tenant.
; =============================================================================
; cmp16_bits (page-0 low region)
; =============================================================================
; Signed 16-bit compare HL(lhs) vs DE(rhs) -> A = 1 (lhs<rhs) / 2 (equal) /
; 4 (lhs>rhs). Leaf (no calls); clobbers A, HL, flags; DE preserved.
;
; It lives in page 0 beside bcd_cmp, whose answers it shares: the float core runs
; under the page-1 overflow ROM tenants too (overflow/mathfn.asm). While a page-1 tenant runs,
; main-ROM page 1 is switched out, so a `call` to a page-1 address would
; execute overflow ROM bytes. Page 0 is mapped for both the page-1 interpreter
; callers (ev_rel etc.) and the tenant's page-0 float routines. It is the transitive page-1
; dependency the leaf audit missed (docs/spec-basic-overflow-rom-mathpack.md §4).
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

; basic/biosfnk.asm: CALBAS, OUTDLP and other BIOS entries.
; Evidence: evidence/basicint_pop.out, tools/pin_plan.py.
                include "basic/biosfnk.asm"
; --- crt_rows: the console's bottom row is CRTCNT + CNSDFG, where
; CNSDFG is 0, or $FF (-1) while the key line is shown (as the VG-8020 bounds
; it). Computed from the two existing cells so no extra RAM is needed.
; Evidence: evidence/crtbound_probe.py.
crt_rows:                                   ; A := CRTCNT + CNSDFG; flags; HL kept
                push    hl
                ld      hl,CNSDFG
                ld      a,(CRTCNT)
                add     a,(hl)
                pop     hl
                ret
; --- fac_is_dbl: every double result's end: FACTYP := 8. --- fac_is_typ: FACTYP := A.
; DE is no part of a real number: who wants an integer converts it (fac_to_int_strict,
; fac_to_int_addr, flt_to_int16). Tenants with page 1 switched out come here, so this stays
; in the low region. Clobbers A.
fac_is_dbl:
                ld      a,8
fac_is_typ:
                ld      (FACTYP),a
                ret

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

; --- domain_convert_core: the whole part of the number in DAC as an integer. C says which ones are allowed: 0 = the int16
; (\, MOD, AND, OR, XOR, NOT; -32769<x<32768), 1 = an address (POKE, VPOKE, HEX$, flt_to_int16; -32769<x<65536: one from
; 32768 on wraps, and a fraction takes it to the next).
; out: CF clear + DE = result, or CF set + DE = 0 (outside; the caller decides between
; an error and silence). Does not check FACTYP==2 (every caller does). Clobbers A, B, C, D, E, H, L.
domain_convert_core:
                ld      a,(FAC)
                and     $7F
                ld      de,0
                sub     64                  ; the digits in front of the point
                jr      z,dcc_none
                jr      c,dcc_none
                cp      6
                jr      nc,dcc_over
                ld      b,a
                ld      hl,FAC+1
dcc_digit:
                ld      a,c
                xor     $80                 ; bit 7: a byte's high digit
                ld      c,a
                ld      a,(hl)
                jp      m,dcc_high
                inc     hl
                jr      dcc_low
dcc_high:
                rrca
                rrca
                rrca
                rrca
dcc_low:
                and     $0F
                call    de_x10
                jr      c,dcc_over
                djnz    dcc_digit
                ld      a,(FAC)
                or      a
                jp      p,dcc_pos
                ld      hl,$8000            ; -32768 is the least in either domain
                sbc     hl,de               ; (CF = 0)
                jr      c,dcc_over
                call    neg_de
dcc_none:
                or      a
                ret
dcc_over:
                ld      de,0
                scf
                ret
dcc_pos:
                ld      a,d
                or      a
                ret     p
                bit     0,c
                jr      z,dcc_over
                ld      a,(FACTYP)          ; five digits: HL = the byte the fraction starts in
                sub     3
                ld      b,a                 ; a single has 1 byte of it, a double 5
                ld      a,(hl)
                and     $0F
dcc_frac:
                jr      nz,dcc_up
                inc     hl
                ld      a,(hl)
                or      a
                djnz    dcc_frac
                ret
dcc_up:
                inc     de
                ret

; --- de_x10: DE := DE * 10 + A, A a digit. CF: past 65535, DE no number then. Keeps BC, HL.
de_x10:
                push    hl
                ld      h,d
                ld      l,e
                add     hl,hl
                jr      c,dx_over
                add     hl,hl
                jr      c,dx_over
                add     hl,de
                jr      c,dx_over
                add     hl,hl
                jr      c,dx_over
                ld      e,a
                ld      d,0
                add     hl,de
dx_over:
                ex      de,hl
                pop     hl
                ret

; --- fac_to_int_addr (POKE, VPOKE, HEX$ int arguments) / fac_to_int_strict (\, MOD, AND, OR,
; XOR, NOT operands): two entry points (C = 1 / 0) sharing one body. FACTYP=2 ->
; pass-through (DE unchanged); else domain_convert_core in the caller's domain, out of
; domain -> Overflow raised. Clobbers A, B, C, D, E, H, L.
fac_to_int_addr:
                ld      c,1
                jr      fac_to_int_go
fac_to_int_strict:
                ld      c,0
fac_to_int_go:
                call    fn_num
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
                cp      3
                jp      z,type_mismatch_set
                jr      dbl_tail
; --- dbl_int: the 8 bytes at HL := DE (an int16) as a double. Clobbers A, B, C, DE, HL.
dbl_int:
                push    hl
                ex      de,hl
                call    int_bcd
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

; --- op_right: ARG := a binary operator's right operand (FACTYP, and DE or DAC) as a double. In: C = the
; operator's id. Clobbers A, B, C, DE, HL.
op_right:
                ld      a,(FACTYP)
                cp      3
                jp      z,type_mismatch_set
                ld      hl,DAC
                ld      bc,ARG
; --- opd_dbl: the 8 bytes at BC := a number as a double: A = its type, DE = an integer, HL -> a real one's bytes.
; Clobbers A, B, C, DE, HL.
opd_dbl:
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

; --- fac_to_dbl: DAC := the value in hand as a double, FACTYP := 8.
fac_to_dbl:
                call    dac_dbl
                jp      fac_is_dbl
; --- int_signed: the end of `*` and `\`. DE = a magnitude 0..32768, A = its sign (0: positive),
; FACTYP 2. DE := the signed integer. --- int_pos: the same for a positive one (ABS). A positive 32768
; fits no integer: --- sng_32768 (DE = $8000) makes it the single 32768, as the VG-8020 and the CF-3300
; do for ABS, unary minus, `*` and `\`; their `+` and `-` give a double.
; --- uint_sng: DE = 0..65535 as a single, as FRE, TIME, ERL and BASE give it. uhl_sng: the same for HL.
; --- flt_ret_uint: DE = 0..65535 as a double.
; Evidence: evidence/int_edge_type.out.
int_signed:
                or      a
                jp      nz,neg_de
int_pos:
                ld      a,d
                xor     $80
                or      e
                ret     nz
sng_32768:
uint_sng:
                call    flt_ret_uint        ; its first four bytes are the single's
                ld      a,4
                jp      fac_is_typ
flt_ret_uint:
                ld      hl,DAC
                xor     a
                call    dbl_uint
                jp      fac_is_dbl
uhl_sng:
                ex      de,hl
                jr      uint_sng
; --- fac_to_sng: DAC := the value in hand as a single: rounded half up to 6 digits.
; --- dac_sng: the same for a double that DAC holds. FACTYP := 4.
; Past the range is Overflow. Clobbers A, B, C, DE, HL.
fac_to_sng:
                call    dac_dbl
dac_sng:
                call    sng_round
                ld      a,4
                jp      fac_is_typ
; --- sng_round: the first four bytes of the double in DAC := it as a single.
sng_round:
                ld      a,(DAC+4)
                cp      $50
                ret     c
                ld      hl,DAC+3
                ld      b,3
                jp      bcd_up

; --- int_bcd: HL = an int16, DE -> a variable's value field -------------------
; Writes [lead][3 BCD pairs] -- what the packed form
; of the same exact value, single or double alike (an int16 has at most
; five digits; the caller clears a double's last four bytes).
; Clobbers A, BC, DE, HL.
int_bcd:
                push    de                  ; [dest]
                ld      a,h
                and     $80
                push    af                  ; [sign]
                jr      z,npk_go
                ex      de,hl
                call    neg_de_hl           ; HL = |value| (32768 stays 32768)
npk_go:
                ld      de,0
                ld      bc,16*256+0         ; C, D, E = the packed digits so far
                ld      a,h
                or      a
                jr      nz,npk_skip
                ld      h,l                 ; below 256: its low byte alone
                ld      b,8
                or      h
                jr      z,npk_none
npk_skip:
                add     hl,hl
                jr      c,npk_add
                djnz    npk_skip            ; (never to its end: HL is not 0)
npk_bit:                                    ; the digits times 2, plus the next bit of HL
                add     hl,hl
npk_add:
                ld      a,e
                adc     a,a
                daa
                ld      e,a
                ld      a,d
                adc     a,a
                daa
                ld      d,a
                rl      c
                djnz    npk_bit
                ex      de,hl               ; C, H, L
                ld      b,$46               ; $40 + six digits: 0 d4 d3 d2 d1 d0
npk_first:                                  ; up until the first one is not 0
                ld      a,c
                or      a
                jr      nz,npk_half
                ld      c,h
                ld      h,l
                ld      l,a
                dec     b
                dec     b
                jr      npk_first
npk_half:
                cp      $10
                jr      nc,npk_lead
                dec     b
                ld      a,4
npk_up:
                add     hl,hl
                rl      c
                dec     a
                jr      nz,npk_up
npk_lead:
                pop     af                  ; A = the sign
                or      b                   ; the lead byte
                ex      de,hl
npk_put:
                pop     hl                  ; HL = dest
                ld      (hl),a
                inc     hl
                ld      (hl),c
                inc     hl
                ld      (hl),d
                inc     hl
                ld      (hl),e
                ret
npk_none:                                   ; the number 0: no sign, and four zero bytes
                pop     hl                  ; (A, C, D and E are 0)
                jr      npk_put
; npk_uint: the same for DE = 0..65535, A = the sign, HL -> the value field.
npk_uint:
                push    hl
                push    af
                ex      de,hl
                jr      npk_go

; =============================================================================
; LHS machine-stack frame + operand dispatch helpers
; =============================================================================

; =============================================================================
; abs16
; =============================================================================

; --- abs16: HL = signed int16 -> HL = |HL|, A = the original sign (0/$80). -
; Used by op_int's `*` for both operands. Clobbers A, DE.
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
; + - * / ^ and the comparisons
; =============================================================================
; --- op_int: HL = the left operand, DE = the right one, both integers; FACTYP 2. C = the operator's id (3..7 + - * / ^,
; or $10 | the relation bits asked for). Out: the result in DE under FACTYP 2, or in DAC under 4 or 8.
; Clobbers A, B, C, DE, HL.
; Evidence: evidence/loopprof_host.out, evidence/loopprof_host.py.
op_int:
                ld      a,c
                sub     PLUS_TOKEN-GT_TOKEN
                jr      nz,opi_sub
                adc     hl,de               ; CF = 0
                jp      pe,opi_undo
opi_ok:
                ex      de,hl
                ret
opi_undo:                                   ; past the integers: HL = the left operand again
                or      a
                sbc     hl,de
                jr      opi_dbl
opi_sub:
                dec     a
                jr      nz,opi_mul
                sbc     hl,de               ; CF = 0
                jp      po,opi_ok
                ; -32768 on the right: the reference's result wraps (`0-cint(-32768)` is -32768,
                ; `32767-cint(-32768)` is -1), and is a double. With `+` it does not wrap.
                ; Evidence: docs/fixpoint8000-msx1-sweep.md §5.4.
                ld      a,d
                xor     $80
                or      e
                ex      de,hl
                jp      z,fac_to_dbl
                ex      de,hl
                add     hl,de               ; the left operand again
                jr      opi_dbl
opi_mul:
                dec     a
                jr      nz,opi_rest
                ; The magnitudes' full 32-bit product, against 32767 or, for a negative one, 32768.
                push    hl                  ; both, for a product past the integers
                push    de
                push    de
                call    abs16               ; HL = |left|, A = its sign (0 / $80)
                ld      c,a
                ex      (sp),hl
                call    abs16               ; HL = |right|, A = its sign
                xor     c
                ld      c,a                 ; C = the product's sign
                ex      de,hl
                pop     hl
                call    mul16x16_32         ; DE:HL = the product; C kept
                ld      a,d
                or      e
                jr      nz,opi_mulbig
                ex      de,hl
                ld      hl,32768
                sbc     hl,de               ; CF = 0
                jr      c,opi_mulbig
                pop     hl
                pop     hl
                ld      a,c
                jp      int_signed          ; the sign, and +32768 as a single
opi_mulbig:
                pop     de
                pop     hl
                ld      c,STAR_TOKEN-GT_TOKEN
                jr      opi_dbl
opi_rest:
                bit     4,c
                jr      z,opi_dbl           ; `/` and `^` work on doubles
                jp      cmp16_bits
opi_dbl:                                    ; two integers as doubles
                push    bc
                push    hl
                ld      hl,ARG
                call    dbl_int
                pop     de
                ld      hl,DAC
                call    dbl_int
                pop     bc

; --- op_dbl: DAC := DAC op ARG, two doubles, FACTYP := 8; a comparison gives -1 or 0 in DE under FACTYP 2.
; In: C as op_int; for `*` B = the left operand's type and FACTYP the right one's. Past the range is Overflow.
; Clobbers A, B, C, DE, HL.
op_dbl:
                ld      a,c
                sub     PLUS_TOKEN-GT_TOKEN
                jp      z,fp_add
                dec     a
                jp      z,fp_sub
                dec     a
                jr      z,opd_mul
                dec     a
                jr      z,opd_div
                dec     a
                jr      z,op_pow
                push    bc
                call    fp_cmp
                pop     bc
                ret
; --- op_rel2: FACTYP := 2; DE := -1 when the relation A (1 <, 2 =, 4 >) is one of those asked for in C, else 0.
; Clobbers A, B. A comparison's op_int, op_dbl or str_cmp_bits returns here.
op_rel2:
                ld      b,a
                call    set_factyp2
                ld      a,b
                ld      de,0
                and     c
                ret     z
                dec     de
                ret
opd_div:
                ld      a,(ARG)
                or      a
                jp      nz,fp_div
                ld      a,11                ; a zero divisor is raised at once, with VALTYP 8,
                jp      raise_now8          ; as the VG-8020 does (evidence/deferr_side_run.out)
opd_mul:
                ; A zero product has exponent byte 0 and the digits of one operand: the left one's when either
                ; is a double, else the right one's (evidence/KOP_run1.out, KOP ZM).
                ld      hl,DAC
                ld      a,(ARG)
                or      a
                jr      z,opd_zero
                ld      a,(hl)
                or      a
                jp      nz,fp_mul
opd_zero:
                ld      a,(FACTYP)
                or      b
                and     8
                jr      nz,opd_zleft
                ex      de,hl
                ld      hl,ARG
                ld      bc,8
                ldir
opd_zleft:
                xor     a
                ld      (DAC),a
                jp      fac_is_dbl
; --- op_pow: DAC := DAC ^ ARG, FACTYP := 8: fp_pow (overflow/mathfn.asm) decides everything.
op_pow:
                ld      c,low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_POW)
                jp      fn_tenant

; =============================================================================
; Signed \ and MOD
; =============================================================================

; --- signed_div_de_bc: DE = dividend, BC = divisor, both int16 -> DE = the quotient, cut toward 0.
; -32768\-1 is +32768, which fits no int16: a single, no error (int_signed).
; --- signed_mod_de_bc: the same -> DE = the remainder, with the dividend's sign.
; Divisor 0: Division by zero. Clobber A, B, C, D, E, H, L.
signed_div_de_bc:
                ld      a,b
                xor     d
                call    sdivmod
                jp      int_signed
signed_mod_de_bc:
                ld      a,d
                call    sdivmod
                ex      de,hl
                jp      int_signed
; sdivmod: DE, HL = the magnitudes of the quotient and the remainder; A = the sign in A's bit 7, as int_signed takes it.
sdivmod:
                and     $80
                push    af
                ld      a,b
                or      c
                ld      a,11
                jp      z,raise_now         ; by 0, at once
                push    de
                ld      h,b
                ld      l,c
                call    abs16
                ld      b,h
                ld      c,l
                pop     hl
                call    abs16
                ex      de,hl
                call    udiv16
                pop     af
                ret

; --- neg_de_hl: HL = 0 - DE, with `sbc hl,de`'s flags (P/V = int16 overflow,
; the one ev_f_neg reads). Unlike float.asm's neg_de, which negates DE in place
; and keeps HL, this leaves the result in HL. Must stay last in this file:
; ovfcall.asm's header rests on this file ending in `ret` (nothing may fall
; forward into ovf_call). A untouched.
neg_de_hl:
                ld      hl,0
                or      a
                sbc     hl,de
                ret
