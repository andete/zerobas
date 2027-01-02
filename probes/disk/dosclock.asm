; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: an own MSX-DOS program; BDOS calls by their published numbers, printed with BDOS 5. No ROM byte is read.
; Each row of `calls`: the function, which answers to print (bit 0 A, 1 BC, 2 DE, 3 HL), DE and HL for the call.
                org     $100
                ld      ix, calls
next:
                ld      c, (ix+0)
                ld      a, c
                inc     a
                jp      z, 0
                ld      e, (ix+2)
                ld      d, (ix+3)
                ld      l, (ix+4)
                ld      h, (ix+5)
                push    ix
                call    5
                pop     ix
                ld      (r_hl), hl
                ld      (r_de), de
                ld      (r_bc), bc
                ld      (r_a), a
                ld      a, (ix+0)
                call    hex
                ld      c, (ix+1)
                rr      c
                push    bc
                ld      a, (r_a)
                call    c, blank_hex
                pop     bc
                rr      c
                push    bc
                ld      hl, (r_bc)
                call    c, word
                pop     bc
                rr      c
                push    bc
                ld      hl, (r_de)
                call    c, word
                pop     bc
                rr      c
                ld      hl, (r_hl)
                call    c, word
                ld      a, 13
                call    out_a
                ld      a, 10
                call    out_a
                ld      de, 6
                add     ix, de
                jp      next
word:
                push    hl
                ld      a, h
                call    blank_hex
                pop     hl
                ld      a, l
                jp      hex
blank_hex:
                push    af
                ld      a, ' '
                call    out_a
                pop     af
hex:
                push    af
                rrca
                rrca
                rrca
                rrca
                call    digit
                pop     af
digit:
                and     15
                add     a, '0'
                cp      '9' + 1
                jr      c, out_a
                add     a, 7
out_a:
                push    ix
                ld      e, a
                ld      c, 5
                call    5
                pop     ix
                ret
calls:
                db      $0C, 8
                dw      0, 0
                db      $18, 8
                dw      0, 0
                db      $19, 9
                dw      0, 0
                db      $2D, 1                  ; 21:43:05
                dw      $0500, $152B
                db      $2C, 8
                dw      0, 0
                db      $2B, 1                  ; 2001-02-28
                dw      $021C, 2001
                db      $2A, 13
                dw      0, 0
                db      $2D, 1                  ; hour 24: refused
                dw      0, $1800
                db      $2C, 8                  ; the time is as it was
                dw      0, 0
                db      $2B, 1                  ; month 13: refused
                dw      $0D01, 2001
                db      $2A, 13
                dw      0, 0
                db      $1B, 11
                dw      0, 0
                db      $FF
r_a:            db      0
r_bc:           dw      0
r_de:           dw      0
r_hl:           dw      0
