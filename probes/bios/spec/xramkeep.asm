; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XRAMKEEP -- docs/msx2/concepts/start-up-ram.md: which RAM a start-up changes before the first cartridge's INIT.
;   boot 1 (no pattern found): fill $8000-$F37F with a pattern made from the address; JP $0000
;   boot 2 (the pattern stands in one of five places): compare, finish.
; The capture (CAP = C001): +0/+1 SP at INIT, +2 231 bytes: one bit per 16 bytes from $8000 up, bit 7 first,
; 1 = at least one of the 16 changed. Decoder: evidence/xramkeep_decode.py@75c35e018.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xramkeep.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; it compares RAM with what it wrote there itself. No ROM byte read, no BIOS call.
;
; @cap C000
; @caplen 00F0
; @timeout 120

DONE    equ     $C000
CAP     equ     $C001
FIRST   equ     $8000
LAST    equ     $F380                   ; the first address not looked at
BLOCKS  equ     (LAST - FIRST) / 16
MAPLEN  equ     (BLOCKS + 7) / 8

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      ix, 0
                add     ix, sp
                ld      hl, places
                ld      b, 5
find:
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                push    hl
                ex      de, hl
                call    block                   ; one push and one call deep: both boots alike
                pop     hl
                jr      z, boot2
                djnz    find

                ld      sp, LAST + $100         ; the fill takes the stack's place
                ld      hl, FIRST
fill:
                call    value
                ld      (hl), a
                inc     hl
                ld      a, h
                cp      LAST / 256
                jr      nz, fill
                ld      a, l
                cp      LAST AND 255
                jr      nz, fill
                jp      $0000

boot2:
                ld      sp, LAST + $100         ; the stack out of the way
                ld      hl, FIRST
                ld      de, FIRST               ; the map goes where the comparison has been
                ld      iy, MAPLEN
m_byte:
                ld      c, 1
m_bit:
                push    de
                call    block
                pop     de
                jr      z, m_same
                scf
m_same:
                rl      c
                jr      nc, m_bit
                ld      a, c
                ld      (de), a
                inc     de
                dec     iy
                ld      a, iyh
                or      iyl
                jr      nz, m_byte
                ld      hl, FIRST
                ld      de, CAP + 2
                ld      bc, MAPLEN
                ldir
                ld      (CAP), ix
                ld      a, $A5
                ld      (DONE), a
fin:
                jr      fin

; Z-flag set if the 16 bytes at HL hold the pattern, HL := HL + 16
block:
                push    bc
                ld      bc, $1000
b_byte:
                call    value
                xor     (hl)
                or      c
                ld      c, a
                inc     hl
                djnz    b_byte
                ld      a, c
                pop     bc
                or      a                       ; carry clear
                ret

; A = the pattern for address HL
value:
                ld      a, h
                rlca
                rlca
                rlca
                xor     h
                add     a, l
                xor     $5C
                ret

places:         dw      $8800, $A800, $C800, $D800, $E800

                ds      $8000 - $, $FF
