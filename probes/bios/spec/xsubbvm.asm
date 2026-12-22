; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBBVM -- docs/msx2/sub/BLTVM.md: the sub-ROM's copy from memory to VRAM ($0195) through EXTROM, HL = $F562 and the
; parameter block there: widths that do not fill a byte, destinations that start inside one, the directions, LOGOP,
; the page, the screen's edges and the sizes it refuses.
; Each case (the table `cases`: SCRMOD, DX, DY, NX, NY, ARG, LOGOP, ACPAGE, the window's first byte and row): CHGMOD;
; rows 0-15 and 208-215 of page 0, 32 bytes from X 0 and 8 bytes at the row's end, := a sequence of bytes that repeats
; after 256; the array at $D200 := NX, NY and the same sequence from its start (1020 bytes); in the block SX = $D200,
; SY $1234, NX $3333, NY $1111, CDUMMY $77; the call with interrupts off and the carry set.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 96-byte record from +2:
;   +0 the case, +1 0, +2 the carry (A and the other flags are scratch), +3 IFF2 (read twice), +4..+18 the block after
;   (SX SY DX DY NX NY CDUMMY ARG LOGOP), +19..+21 0, +22..+85 the window: 4 rows of 16 bytes, +86..+95 0.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubbvm.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports.
;
; @cap C000
; @caplen 0E00
; @timeout 120

CHGMOD  equ     $005F
EXTROM  equ     $015F
ACPAGE  equ     $FAF6
BLOCK   equ     $F562
DEST    equ     $D200
DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
rAF     equ     $E90A
rIFF    equ     $E90C
seq     equ     $E90D
cur     equ     $E920                   ; the case: 14 bytes

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $0DFF
                ld      (hl), 0
                ldir
                ld      hl, CAP+2
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
                xor     a
                ld      (cidx), a
c_next:
                ld      hl, (tp)
                ld      a, (hl)
                inc     a
                jp      z, finish
                ld      de, cur
                ld      bc, 14
                ldir
                ld      (tp), hl
                ld      a, (cur)
                call    CHGMOD
                di
                call    source
                ld      hl, (cur+5)             ; the array: NX, NY, the dots
                ld      (DEST), hl
                ld      hl, (cur+7)
                ld      (DEST+2), hl
                xor     a
                ld      (seq), a
                ld      hl, DEST+4
                ld      de, 1020
c_arr:
                call    next
                ld      (hl), a
                inc     hl
                dec     de
                ld      a, d
                or      e
                jr      nz, c_arr
                ld      hl, DEST                ; SX, SY
                ld      (BLOCK), hl
                ld      hl, $1234
                ld      (BLOCK+2), hl
                ld      hl, (cur+1)             ; DX, DY
                ld      (BLOCK+4), hl
                ld      hl, (cur+3)
                ld      (BLOCK+6), hl
                ld      hl, $3333               ; NX, NY
                ld      (BLOCK+8), hl
                ld      hl, $1111
                ld      (BLOCK+10), hl
                ld      a, $77
                ld      (BLOCK+12), a
                ld      hl, (cur+9)             ; ARG, LOGOP
                ld      (BLOCK+13), hl
                ld      a, (cur+11)
                ld      (ACPAGE), a
                ld      hl, BLOCK
                ld      ix, $0195
                scf
                call    EXTROM
                push    af
                ld      a, i
                jp      pe, c_on                ; IFF2 set; a 0 is read again, as an
                ld      a, i                    ; interrupt taken during LD A,I reads 0
                jp      pe, c_on
                xor     a
                jr      c_iff
c_on:
                ld      a, 1
c_iff:
                di
                ld      (rIFF), a
                pop     hl
                ld      (rAF), hl
                ld      de, (ptr)
                ld      a, (cidx)
                ld      (de), a
                inc     de
                inc     de
                ld      a, (rAF)
                and     1
                ld      (de), a
                inc     de
                ld      a, (rIFF)
                ld      (de), a
                inc     de
                ld      hl, BLOCK
                ld      bc, 15
                ldir
                inc     de
                inc     de
                inc     de
                call    window
                ld      hl, (ptr)
                ld      de, 96
                add     hl, de
                ld      (ptr), hl
                ld      hl, cidx
                inc     (hl)
                ld      a, (hl)
                ld      (CAP+1), a
                jp      c_next
finish:
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
                xor     a
                call    CHGMOD
                ei
fin:
                jr      fin

; rows 0-15 and 208-215: 32 bytes from the row's start, 8 at its end
source:
                xor     a
                ld      (seq), a
                ld      d, a                    ; the row
s_row:
                ld      a, (cur)
                cp      7
                ld      h, d
                ld      l, 0
                jr      nc, s_wide
                srl     h                       ; SCREEN 5 and 6: 128 bytes a row
                rr      l
s_wide:
                push    hl
                ld      b, 32
                call    s_put
                pop     hl
                ld      a, (cur)
                cp      7
                ld      a, 120
                jr      c, s_end
                ld      a, 248
s_end:
                add     a, l
                ld      l, a
                ld      b, 8
                call    s_put
                inc     d
                ld      a, d
                cp      16
                jr      nz, s_more
                ld      d, 208
s_more:
                ld      a, d
                cp      216
                jr      nz, s_row
                ret

; B bytes of the sequence to VRAM address HL
s_put:
                ld      c, $40
                call    addr
s_b:
                call    next
                out     ($98), a
                djnz    s_b
                ret

; A = the sequence's next byte: seq := seq x 5 + 1
next:
                push    bc
                ld      a, (seq)
                ld      c, a
                add     a, a
                add     a, a
                add     a, c
                inc     a
                ld      (seq), a
                pop     bc
                ret

; VRAM address HL for writing (C $40) or reading (C 0)
addr:
                ld      a, h
                rlca
                rlca
                and     3
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                ld      a, l
                out     ($99), a
                ld      a, h
                and     $3F
                or      c
                out     ($99), a
                ret

; the window to DE: 4 rows of 16 bytes, once the VDP is ready
window:
                ld      a, 2
                out     ($99), a
                ld      a, $8F
                out     ($99), a
w_ce:
                in      a, ($99)
                rrca
                jr      c, w_ce
                xor     a
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                ld      a, (cur+13)
                ld      b, 4
w_row:
                push    bc
                push    af
                ld      h, a
                ld      l, 0
                ld      a, (cur)
                cp      7
                jr      nc, w_wide
                srl     h
                rr      l
w_wide:
                ld      a, (cur+12)
                add     a, l
                ld      l, a
                ld      c, 0
                call    addr
                ld      b, 16
w_b:
                in      a, ($98)
                ld      (de), a
                inc     de
                djnz    w_b
                pop     af
                inc     a
                pop     bc
                djnz    w_row
                ret

cases:
                db      5                       ; 0 SCREEN 5 8x4
                dw      8, 2, 8, 4
                db      $00, $00, 0, 0, 2
                db      5                       ; 1 SCREEN 5 7x3
                dw      8, 2, 7, 3
                db      $00, $00, 0, 0, 2
                db      6                       ; 2 SCREEN 6 7x3
                dw      8, 2, 7, 3
                db      $00, $00, 0, 0, 2
                db      7                       ; 3 SCREEN 7 7x3
                dw      8, 2, 7, 3
                db      $00, $00, 0, 0, 2
                db      8                       ; 4 SCREEN 8 3x3
                dw      8, 2, 3, 3
                db      $00, $00, 0, 0, 2
                db      6                       ; 5 SCREEN 6 5x1
                dw      8, 2, 5, 1
                db      $00, $00, 0, 0, 2
                db      5                       ; 6 SCREEN 5 to X 9, 4x2
                dw      9, 2, 4, 2
                db      $00, $00, 0, 0, 2
                db      6                       ; 7 SCREEN 6 to X 9, 5x2
                dw      9, 2, 5, 2
                db      $00, $00, 0, 0, 2
                db      6                       ; 8 SCREEN 6 to X 11, 8x1
                dw      11, 2, 8, 1
                db      $00, $00, 0, 0, 2
                db      5                       ; 9 SCREEN 5 DIX to X 15, 8x2
                dw      15, 2, 8, 2
                db      $04, $00, 0, 0, 2
                db      5                       ; 10 SCREEN 5 DIY to Y 5, 4x4
                dw      8, 5, 4, 4
                db      $08, $00, 0, 0, 2
                db      8                       ; 11 SCREEN 8 DIX DIY to (11,4), 4x3
                dw      11, 4, 4, 3
                db      $0C, $00, 0, 0, 2
                db      5                       ; 12 LOGOP 3
                dw      8, 2, 8, 2
                db      $00, $03, 0, 0, 2
                db      5                       ; 13 LOGOP 8
                dw      8, 2, 8, 2
                db      $00, $08, 0, 0, 2
                db      5                       ; 14 LOGOP $13
                dw      8, 2, 8, 2
                db      $00, $13, 0, 0, 2
                db      5                       ; 15 LOGOP 5
                dw      8, 2, 8, 2
                db      $00, $05, 0, 0, 2
                db      5                       ; 16 ARG $43
                dw      8, 2, 8, 2
                db      $43, $00, 0, 0, 2
                db      5                       ; 17 ACPAGE 1
                dw      8, 2, 8, 2
                db      $00, $00, 1, 0, 2
                db      5                       ; 18 SCREEN 5 a dot
                dw      8, 2, 1, 1
                db      $00, $00, 0, 0, 2
                db      8                       ; 19 SCREEN 8 a dot
                dw      8, 2, 1, 1
                db      $00, $00, 0, 0, 2
                db      5                       ; 20 SCREEN 5 to X 250, 16x2
                dw      250, 2, 16, 2
                db      $00, $00, 0, 112, 2
                db      8                       ; 21 SCREEN 8 to X 250, 16x2
                dw      250, 2, 16, 2
                db      $00, $00, 0, 240, 2
                db      5                       ; 22 SCREEN 5 DIX to X 3, 8x2
                dw      3, 2, 8, 2
                db      $04, $00, 0, 0, 2
                db      5                       ; 23 SCREEN 5 to Y 210, 4x4
                dw      8, 210, 4, 4
                db      $00, $00, 0, 0, 210
                db      5                       ; 24 SCREEN 5 DIY to Y 1, 4x4
                dw      8, 1, 4, 4
                db      $08, $00, 0, 0, 0
                db      5                       ; 25 NX 257
                dw      0, 2, 257, 2
                db      $00, $00, 0, 0, 2
                db      5                       ; 26 NX 256
                dw      0, 2, 256, 2
                db      $00, $00, 0, 112, 2
                db      5                       ; 27 NX 0
                dw      8, 2, 0, 1
                db      $00, $00, 0, 0, 2
                db      5                       ; 28 NY 0
                dw      8, 2, 2, 0
                db      $00, $00, 0, 0, 2
                db      5                       ; 29 NX 300
                dw      0, 2, 300, 2
                db      $00, $00, 0, 0, 2
                db      5                       ; 30 NY 213
                dw      8, 0, 2, 213
                db      $00, $00, 0, 0, 210
                db      5                       ; 31 NY 212
                dw      8, 0, 2, 212
                db      $00, $00, 0, 0, 210
                db      6                       ; 32 SCREEN 6 NX 513
                dw      0, 2, 513, 1
                db      $00, $00, 0, 0, 2
                db      $FF

                ds      $8000 - $, $FF
