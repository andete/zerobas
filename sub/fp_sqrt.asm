; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; =============================================================================
; fp_sqrt -- SQR(x)
; =============================================================================
; CLEAN-ROOM: own design; the method is the pencil-and-paper square root, digit by digit.
;
; The remainder R starts as 5x. The root Q grows one digit at a time with a 5 written
; behind it: Q's odd multiples of 5 (05, 15, 25 .. at the digit's place) are exactly five
; times the differences of successive squares, so the digit is the number of times Q goes
; into R while it counts up itself. Then R moves one digit up and the 5 one digit down.
; Nothing is rounded on the way: the 15th digit decides, and the result is the correctly
; rounded square root.
;
; x = 0.d0d1.. * 10^e. An odd e takes the digits one place down, so that x is in [.01, 1)
; times 100^n and the root in [.1, 1) times 10^n.
; Evidence: tests/test_dacmath.py; probes/basic/basic_probe_math_conv.py.

; --- fp_sqrt: DAC (a double, not negative) := its square root ----------------------
; Clobbers A, B, C, D, E, H, L, ARG, DIVREM, DIVPAD.
fp_sqrt:
                ld      a,(DAC)
                or      a
                jp      z,fat_zero          ; fp_atan.asm: the zero the reference returns
                ld      hl,DAC              ; Q := the digits, with a 0 in front
                ld      (hl),0
                ld      de,SQR_Q
                call    cpy8
                ld      b,a
                xor     a
                ld      (de),a
                srl     b                   ; CF: an odd exponent
                jr      nc,fsq_even
                inc     b                   ; ... whose half is taken upward
                ld      hl,SQR_Q+1
                ld      c,8
fsq_down:
                rrd
                inc     hl
                dec     c
                jr      nz,fsq_down
fsq_even:
                ld      a,b                 ; (e + 64) / 2 + 32
                add     a,32
                ld      (DAC),a
                ld      hl,SQR_R            ; R := 5 * Q
                ld      b,9
                call    zero_fill
                ld      c,5
fsq_five:
                ld      de,SQR_R+8
                ld      hl,SQR_Q+8
                ld      b,9
                or      a
fsq_add:
                ld      a,(de)
                adc     a,(hl)
                daa
                ld      (de),a
                dec     de
                dec     hl
                djnz    fsq_add
                dec     c
                jr      nz,fsq_five
                ld      hl,SQR_Q            ; Q := 0
                ld      b,9
                call    zero_fill
                ld      hl,SQR_Q+1          ; HL -> the byte of the digit's place
fsq_byte:
                ld      (hl),$05            ; the high digit: 0, and the 5
                ld      e,l
                ld      c,$10
                call    fsq_digit
                ld      a,(hl)
                and     $F0
                ld      (hl),a              ; the 5 goes
                ld      a,l
                cp      low (SQR_Q+8)
                jr      z,fsq_done          ; 15 digits
                call    fsq_up
                inc     l
                ld      (hl),$50            ; the low digit: 0, and the 5 behind it
                ld      e,l
                dec     l
                ld      c,$01
                call    fsq_digit
                call    fsq_up
                inc     l
                jr      fsq_byte
fsq_done:
                ld      hl,SQR_Q+1
                ld      de,DAC+1
                call    cpy8
                jp      dop_round           ; basic/dacmath.asm

; fsq_digit: while Q goes into R, take it off and count its digit up. HL -> the digit's
; byte, C = one in its place, E = the low byte of Q's last. Keeps HL.
fsq_digit:
                push    hl
                push    de
                ld      hl,SQR_Q            ; R < Q ?
                ld      de,SQR_R
                ld      b,9
fsd_cmp:
                ld      a,(de)
                cp      (hl)
                jr      c,fsd_done
                jr      nz,fsd_sub
                inc     l
                inc     e
                djnz    fsd_cmp
fsd_sub:
                pop     de
                push    de
                ld      l,e
                ld      a,e
                sub     (low SQR_Q) - 1     ; CF = 0
                ld      b,a
                add     a,(low SQR_R) - 1
                ld      e,a
                ld      d,high SQR_R
                or      a
fsd_lp:
                ld      a,(de)
                sbc     a,(hl)
                daa
                ld      (de),a
                dec     l
                dec     e
                djnz    fsd_lp
                pop     de
                pop     hl
                ld      a,(hl)
                add     a,c
                ld      (hl),a
                jr      fsq_digit
fsd_done:
                pop     de
                pop     hl
                ret

; fsq_up: R one digit up. Keeps HL.
fsq_up:
                push    hl
                ld      hl,SQR_R+8
                ld      b,9
                xor     a
fsu_lp:
                rld
                dec     l
                djnz    fsu_lp
                pop     hl
                ret
    IF (high SQR_Q) != (high (SQR_Q+8)) || (high SQR_R) != (high (SQR_R+8))
                db      SQRS_ARRAYS_CROSS_A_PAGE
    ENDIF
