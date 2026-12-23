; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; =============================================================================
; dacmath.asm -- + - * / and compare on the published pair DAC and ARG
; =============================================================================
; CLEAN-ROOM: own design from the published number format; every rounding rule was
; measured black box on the VG-8020 (docs/concepts/numbers.md).
;
; An operand is a double as BASIC stores it, 8 bytes: the lead byte (bit 7 the sign, the
; rest the decimal exponent + 64, the value being 0.d0d1..d13 x 10^exponent) and seven
; bytes of packed decimal digits. A lead byte of 0 is the number 0. The result goes to DAC,
; FACTYP := 8, and DE := its int16 value (flt_to_int16, silent). ARG is not kept.
;
; The byte behind each operand is its guard: the 15th digit, in the high nibble.
; Scratch: HOLD8 (the multiples, then the product), DIVREM / DIVPAD / FPD_*.
; Overflow is raised at once; a result too small is 0.
DACG            equ     DAC+8               ; the guard digit of each
ARGG            equ     ARG+8
FPQ             equ     HOLD8               ; fp_div: 15 quotient digits, one a byte, and a 0

; --- fp_sub: DAC := DAC - ARG ----------------------------------------------------
fp_sub:
                ld      hl,ARG
                ld      a,(hl)
                or      a
                jp      z,dop_done          ; x - 0
                xor     $80
                ld      (hl),a
; --- fp_add: DAC := DAC + ARG ----------------------------------------------------
; The operand with the smaller exponent is shifted right to the other's scale, keeping one
; guard digit; the digits are added or subtracted. A sum rounds half up. A difference rounds
; an exact 5 down (docs/spec-float-subtract-tie-compat.md §3).
; x + 0 and 0 + x are x, untouched.
; Clobbers A, B, C, D, E, H, L.
fp_add:
                ld      a,(ARG)
                or      a
                jr      z,dop_done
                ld      c,a                 ; C = ARG's lead byte
                ld      hl,DAC
                ld      a,(hl)
                or      a
                jr      z,dad_take
                ld      b,a                 ; B = DAC's lead byte
                xor     c
                push    af                  ; [S: the signs differ]
                ld      a,c
                and     $7F
                ld      c,a
                ld      a,b
                and     $7F
                sub     c                   ; how far ARG is below DAC
                jr      nc,dad_order
                neg
                push    af
                call    dac_swap
                pop     af
dad_order:
                cp      15
                jr      nc,dad_far          ; it does not even reach the guard digit
                ld      hl,DACG
                ld      (hl),0
                call    arg_shr
                pop     af
                ld      hl,ARGG
                ld      de,DACG
                ld      b,8
                jp      m,dad_minus
                or      a
dad_plus:
                ld      a,(de)
                adc     a,(hl)
                daa
                ld      (de),a
                dec     e
                dec     l
                djnz    dad_plus
                jr      nc,dop_round
                ld      hl,DAC+1            ; one digit more: a 1 in front
                ld      a,1
                ld      b,8
dad_right:
                rrd
                inc     l
                djnz    dad_right
                call    dac_expinc
dop_round:
                ld      a,(DACG)
                cp      $50
                jr      c,dop_done
dop_up:
                ld      hl,DAC+7
                ld      b,7
                call    bcd_up
                jr      dop_done

dad_take:                                   ; 0 + y
                ex      de,hl               ; DE = DAC
                ld      hl,ARG
                ld      bc,8
                ldir
                jr      dop_done
dad_far:
                pop     af
; --- dop_done: every operation's end: DAC holds the result ---------------------
; A digit string of zeros (only foreign bytes make one) is the number 0.
dop_done:
                ld      a,(DAC+1)
                or      a
                jp      nz,fac_dbl_int16
                ld      hl,DAC+2
                ld      b,6
dop_any:
                or      (hl)
                inc     l
                djnz    dop_any
                jp      nz,fac_dbl_int16
                jp      raf_zero_ok

dad_minus:
                or      a
dad_minus_lp:
                ld      a,(de)
                sbc     a,(hl)
                daa
                ld      (de),a
                dec     e
                dec     l
                djnz    dad_minus_lp
                jr      nc,dad_norm
                ld      hl,DACG             ; ARG was the larger: the difference the other
                ld      b,8                 ; way round, with the other sign
                or      a
dad_neg:
                ld      a,0
                sbc     a,(hl)
                daa
                ld      (hl),a
                dec     l
                djnz    dad_neg
                ld      a,(hl)              ; HL = DAC
                xor     $80
                ld      (hl),a
dad_norm:                                   ; leading zeros out: whole bytes first
                ld      hl,DAC+1
                ld      b,8
dad_first:
                ld      a,(hl)
                or      a
                jr      nz,dad_found
                inc     l
                djnz    dad_first
                jp      raf_zero_ok         ; nothing left: 0
dad_found:
                ld      a,l
                sub     0 + (low (DAC+1))
                jr      z,dad_nibble
                add     a,a
                push    af                  ; [the digits they are]
                ld      de,DAC+1
                ld      c,b
                ld      b,0
                ldir
                ld      a,l                 ; HL = DAC+9
                sub     e
                ld      b,a
                ex      de,hl
                call    zero_fill
                pop     af
                call    dac_expsub
dad_nibble:
                ld      hl,DAC+1
                ld      a,(hl)
                cp      $10
                jr      nc,dad_tie
                ld      l,low DACG
                ld      b,8
                xor     a
dad_left:
                rld
                dec     l
                djnz    dad_left
                ld      a,1
                call    dac_expsub
dad_tie:
                ld      a,(DACG)
                cp      $51                 ; an exact 5 stays down
                jp      nc,dop_up
                jr      dop_done

; --- dac_expsub: DAC's exponent less A; below the range the result is 0 and the
; operation's caller gets it. --- dac_expinc: one more; past the range is Overflow.
; Both are called at the operation's own stack level. Clobber A, C, HL.
dac_expsub:
                ld      c,a
                ld      hl,DAC
                ld      a,(hl)
                and     $7F
                sub     c
                jr      c,des_zero
                jr      z,des_zero
                ld      a,(hl)
                sub     c
                ld      (hl),a
                ret
des_zero:
                pop     hl                  ; not back to the operation
                jp      raf_zero_ok
; bcd_up: DAC's first B digit bytes, HL at the last of them, one up in the last place.
bcd_up:
                ld      a,(hl)
                add     a,1
                daa
                ld      (hl),a
                ret     nc
                dec     l
                djnz    bcd_up
                inc     l
                ld      (hl),$10            ; 99..9 and one: 1 and a scale up
dac_expinc:
                ld      hl,DAC
                ld      a,(hl)
                inc     (hl)
                xor     (hl)
                ret     p                   ; bit 7 is the sign: it must not have moved
dop_overflow:
                ld      a,6
                jp      raise_now

; --- dac_swap: DAC and ARG change places. Clobbers A, B, C, DE, HL. --------------
dac_swap:
                ld      hl,DAC
                ld      de,ARG
                ld      b,8
dsw_lp:
                ld      a,(de)
                ld      c,(hl)
                ld      (hl),a
                ld      a,c
                ld      (de),a
                inc     l
                inc     e
                djnz    dsw_lp
                ret

; --- arg_shr: ARG's digits A places right (0..14), zeros in front; what passes the
; guard digit is dropped. Clobbers A, B, C, DE, HL. -------------------------------
arg_shr:
                ld      hl,ARGG
                ld      (hl),0
                or      a
                ret     z
                srl     a
                push    af                  ; [CF: an odd digit]
                jr      z,ash_odd
                ld      c,a                 ; whole bytes
                ld      de,ARGG
                ld      a,e
                sub     c
                ld      l,a
                ld      a,8
                sub     c
                ld      b,c                 ; B = the zero bytes
                push    bc
                ld      c,a
                ld      b,0
                lddr
                pop     bc
                xor     a
ash_zero:
                ld      (de),a
                dec     e
                djnz    ash_zero
ash_odd:
                pop     af
                jr      nc,ash_cut
                ld      hl,ARG+1
                ld      b,8
                xor     a
ash_nib:
                rrd
                inc     l
                djnz    ash_nib
ash_cut:
                ld      hl,ARGG
                ld      a,(hl)
                and     $F0
                ld      (hl),a
                ret

; --- fp_mul: DAC := DAC * ARG ----------------------------------------------------
; The sum of the exponents is checked first: above 63 is Overflow and below -63 is 0, even
; when the product would fit (spec §10.2). The product is cut to 15 digits, then rounded
; half up. Clobbers A, B, C, D, E, H, L.
; Evidence: tests/test_dacmath.py.
fp_mul:
                ld      a,(DAC)
                or      a
                jp      z,raf_zero_ok
                ld      b,a
                ld      a,(ARG)
                or      a
                jp      z,raf_zero_ok
                ld      c,a
                res     7,b
                and     $7F
                add     a,b                 ; both + 64
                sub     64
                call    dop_lead
                call    mul_digits
                ld      hl,MP_ACC
                ld      a,(hl)
                cp      $10
                jr      nc,fpm_take
                ld      l,low (MP_ACC+8)    ; below .1: one digit up, one scale down
                ld      b,9
                xor     a
fpm_left:
                rld
                dec     l
                djnz    fpm_left
                ld      a,1
                call    dac_expsub
                ld      hl,MP_ACC
fpm_take:
                ld      de,DAC+1
                ld      bc,8
                ldir
                jp      dop_round

; dop_lead: the result's lead byte, for * and /. A = its exponent byte (may be past the range),
; CF = it went below 0, C = ARG's lead byte. Out of range: Overflow, or 0 to the operation's caller.
dop_lead:
                jp      c,des_zero
                jp      z,des_zero
                jp      m,dop_overflow
                ld      b,a
                ld      hl,DAC
                ld      a,(hl)
                xor     c
                and     $80
                or      b
                ld      (hl),a
                ret

; --- mul_digits: MP_ACC := DAC's 14 digits times ARG's, all 28, MSD first. The lead bytes are
; not read. RND calls it for the low half (sub/fp_rnd.asm). DAC and ARG are kept.
; 1, 2, 4 and 8 times DAC's digits are made once, and each digit of ARG adds those its bits
; name: the high digits of the seven bytes first, then the sum moves one digit up, then the
; low ones. Only the bytes up to DAC's last nonzero digit are added, and a zero digit adds
; nothing, so short numbers are quick. Clobbers A, B, C, D, E, H, L.
mul_digits:
                ld      hl,MP_ACC
                ld      b,14
                call    zero_fill           ; A = 0
                ld      de,MP_T
                ld      (de),a              ; room for the multiples to grow into
                inc     e
                ld      hl,DAC+1
                ld      bc,7
                ldir
                ld      l,low (MP_T+7)
                ld      h,d
                ld      c,8
mdg_last:                                   ; C = the bytes that count, 2..8
                ld      a,(hl)
                or      a
                jr      nz,mdg_multiples
                dec     l
                dec     c
                jr      nz,mdg_last
                ret                         ; no digits: 0
mdg_multiples:
                push    bc
                ld      e,low (MP_T+7)
                ld      c,3
mdg_double:
                ld      hl,8
                add     hl,de
                ld      b,8
                or      a
mdg_dbl_lp:
                ld      a,(de)
                adc     a,a
                daa
                ld      (hl),a
                dec     e
                dec     l
                djnz    mdg_dbl_lp
                ld      a,e
                add     a,16
                ld      e,a
                dec     c
                jr      nz,mdg_double
                pop     bc
                set     7,c                 ; the high digits
                call    mdg_pass
                ld      hl,MP_ACC+13
                ld      b,14
                xor     a
mdg_up:
                rld
                dec     l
                djnz    mdg_up
                res     7,c
; mdg_pass: one digit of each of ARG's bytes, last byte first. C = the bytes that count, bit 7
; set for the high digits. C is kept.
mdg_pass:
                ld      a,c
                and     $7F
                add     a,0 + (low (MP_ACC+5))
                ld      e,a                 ; DE = the last product byte ARG+7 adds to
                ld      d,high MP_ACC
                ld      hl,ARG+7
                ld      b,7
mdg_digit:
                ld      a,(hl)
                dec     l
                bit     7,c
                jr      z,mdg_low
                rrca
                rrca
                rrca
                rrca
mdg_low:
                and     $0F
                jr      z,mdg_next
                push    hl
                push    bc
                res     7,c
                ld      h,a                 ; H = the digit
                ld      a,0 + (low MP_T) - 1
                add     a,c
                ld      l,a                 ; L = the last byte that counts of 1 x
mdg_bit:
                srl     h
                jr      nc,mdg_skip
                push    hl
                push    de
                ld      h,d
                ld      b,c
                or      a
mdg_add:
                ld      a,(de)
                adc     a,(hl)
                daa
                ld      (de),a
                dec     e
                dec     l
                djnz    mdg_add
                jr      nc,mdg_added
mdg_carry:
                ld      a,(de)
                add     a,1
                daa
                ld      (de),a
                dec     e
                jr      c,mdg_carry
mdg_added:
                pop     de
                pop     hl
mdg_skip:
                ld      a,l
                add     a,8
                ld      l,a
                inc     h
                dec     h
                jr      nz,mdg_bit
                pop     bc
                pop     hl
mdg_next:
                dec     e
                djnz    mdg_digit
                ret

; --- fp_div: DAC := DAC / ARG ----------------------------------------------------
; Divisor 0: Division by zero. The difference of the exponents, + 1, is checked first, as in
; fp_mul. Long division: 15 digits, then half up. Per digit, R *= 10 and the divisor comes
; off until it no longer goes in. R (DIVREM) and the divisor (DIVPAD) hold their digits one
; place down, so R has room for a tenth of the divisor more. A subtraction runs over the
; divisor's own bytes (LB = its last nonzero one), *10 over those of either.
; A one-digit divisor (LB = 0) takes fpd_one: the digit is R's first byte divided in binary.
; Clobbers A, B, C, D, E, H, L.
; Evidence: tests/test_dacmath.py.
fp_div:
                ld      a,(ARG)
                or      a
                ld      c,a
                ld      a,11                ; Division by zero
                jp      z,raise_now
                ld      a,(DAC)
                or      a
                jp      z,raf_zero_ok
                res     7,a
                add     a,65
                ld      b,c
                res     7,b
                sub     b                   ; 65 + a - b
                call    dop_lead
                ld      hl,ARG+1
                ld      de,DIVPAD
                call    fpd_load            ; A = low of its last nonzero byte
                ld      e,a
                ld      d,high DIVPAD
                ld      (FPD_PB),de
                add     a,0 + (low DIVREM) - (low DIVPAD)
                push    af
                ld      hl,DAC+1
                ld      de,DIVREM
                call    fpd_load
                pop     bc                  ; B = the divisor's, in R's terms
                cp      b
                jr      nc,fpd_shok
                ld      a,b
fpd_shok:
    IF FPD_SLOT != FPD_SH+1
                db      FPD_GO_STORES_FPD_SH_AND_FPD_SLOT_AS_ONE_WORD
    ENDIF
                ld      l,a                 ; FPD_SH = R's last byte that can be nonzero
                ld      h,low FPQ           ; FPD_SLOT = the first quotient digit's place
                ld      (FPD_SH),hl
                ld      hl,DIVREM
                ld      de,DIVPAD
                ld      b,8
                call    bcd_cmp           ; A = 1: the dividend's digits are the smaller
                dec     a
                jr      nz,fpd_trial
                inc     a                   ; the quotient is below 1: one scale less
                call    dac_expsub
fpd_digit:
                ld      a,(FPD_SH)
                ld      l,a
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
                jr      z,fpd_one
                ld      d,high DIVREM
                ld      c,0
ftr_lp:
                ld      l,low DIVPAD
                ld      e,low DIVREM
                ld      b,8
ftr_cmp:
                ld      a,(de)
                cp      (hl)
                jr      c,ftr_done
                jr      nz,ftr_sub
                inc     l
                inc     e
                djnz    ftr_cmp             ; all equal: it goes in once more
ftr_sub:
                ld      hl,(FPD_PB)
                ld      a,l
                add     a,0 + (low DIVREM) - (low DIVPAD)
                ld      e,a
                sub     (low DIVREM) - 1    ; B = LB+1; no borrow, CF = 0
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
                ; The divisor is one digit b0, and R < 10 * b0: the digit is R's first byte, read
                ; as 0..99, over b0. The bytes past it are a fraction below 1. The remainder
                ; is below b0, so it is its own packed form.
                ld      l,a                 ; (HL) = b0
                ld      a,(DIVREM)
                ld      c,a
                and     $F0
                rrca
                ld      b,a
                rrca
                rrca
                sub     b
                add     a,c                 ; the byte in binary
                ld      c,$FF
fpo_lp:
                inc     c
                sub     (hl)
                jr      nc,fpo_lp
                add     a,(hl)
                ld      (DIVREM),a
ftr_done:
                ld      a,(FPD_SLOT)
                ld      l,a
                ld      h,high FPQ
                ld      (hl),c
                inc     a
                ld      (FPD_SLOT),a
                cp      low (FPQ+15)
                jr      nz,fpd_digit
                inc     l
                ld      (hl),0
                ld      hl,FPQ              ; 16 digits, two a byte
                ld      de,DAC+1
                ld      b,8
fpd_pack:
                ld      a,(hl)
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                inc     l
                or      (hl)
                inc     l
                ld      (de),a
                inc     e
                djnz    fpd_pack
                jp      dop_round

; fpd_load: the 7 digit bytes at (HL) to the 8 at (DE), one digit further down. A = the low byte of
; the address of the last nonzero one (the first's if none is). Clobbers B, C, DE, HL.
fpd_load:
                push    de
                ld      bc,7
                ldir
                ex      de,hl
                ld      (hl),b
                pop     hl
                push    hl
                ld      b,8
                xor     a
fpl_lp:
                rrd
                inc     l
                djnz    fpl_lp
                pop     de                  ; E = the first
                ld      b,7
fpl_last:
                dec     l
                ld      a,(hl)
                or      a
                jr      nz,fpl_found
                djnz    fpl_last
                dec     l
fpl_found:
                ld      a,l
                ret

; --- fp_cmp: DAC against ARG -> A = 1 (<) / 2 (=) / 4 (>), cmp16_bits' relation bits. DAC and
; ARG are kept. Clobbers B, C, DE, HL. --------------------------------------------
fp_cmp:
                ld      hl,DAC
                ld      de,ARG
                ld      a,(de)
                xor     (hl)
                jp      m,fcm_signs
                bit     7,(hl)
                jr      z,fcm_go
                ex      de,hl               ; both negative: the larger digits are the smaller
fcm_go:
                ld      a,(hl)
                or      a
                ld      b,8
                jp      nz,bcd_cmp
                ld      b,1                 ; a 0, whatever digits stand behind it
                jp      bcd_cmp
fcm_signs:                                  ; the signs differ: the negative one is the smaller
                bit     7,(hl)
                ld      a,1
                ret     nz
                ld      a,4
                ret
; --- fp_trunc: DAC (a double) := its integer part, toward 0. Out: CF = digits other than 0
; were dropped. |x| < 1 gives a zero lead byte and keeps the digits. FACTYP and DE are not
; touched. Clobbers A, B, C, HL.
fp_trunc:
                ld      hl,DAC
                ld      a,(hl)
                and     $7F
                sub     65
                jr      nc,fpt_some
                add     a,65
                ld      (hl),0
                add     a,$FF               ; CF: it was not 0
                ret
fpt_some:
                inc     a                   ; the digits in front of the point
                cp      14
                ret     nc
                ld      b,a
                srl     a
                add     a,0 + (low (DAC+1))
                ld      l,a
                ld      c,0
                bit     0,b
                jr      z,fpt_bytes
                ld      a,(hl)
                and     $0F
                ld      c,a
                ld      a,(hl)
                and     $F0
                ld      (hl),a
                inc     l
fpt_bytes:
                ld      a,l
                cp      low DACG
                jr      z,fpt_done
                ld      a,(hl)
                or      c
                ld      c,a
                ld      (hl),0
                inc     l
                jr      fpt_bytes
fpt_done:
                ld      a,c
                add     a,$FF
                ret
    IF (high DAC) != (high DACG) || (high ARG) != (high ARGG) || (high MP_T) != (high (MP_ACC+14))
                db      DACMATH_AN_ARRAY_CROSSES_A_PAGE
    ENDIF
    IF (high DIVPAD) != (high (DIVPAD+7)) || (high DIVREM) != (high (DIVREM+7))
                db      DACMATH_FPD_ARRAY_CROSSES_A_PAGE
    ENDIF
