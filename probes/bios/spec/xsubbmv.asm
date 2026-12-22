; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBBMV -- docs/msx2/sub/BLTMV.md: the sub-ROM's copy from VRAM to memory ($0199) through EXTROM, HL = $F562 and the
; parameter block there: widths that do not fill a byte, sources that start inside one, the directions, LOGOP, the
; page and the screen's edges. NX 0 and NY 0 are left out: the references do not finish this probe with them.
; Each case (the table `cases`: SCRMOD, SX, SY, NX, NY, ARG, LOGOP, ACPAGE): CHGMOD; rows 0-15 and 208-215 of page 0, 32 bytes from
; X 0 and 8 bytes at the row's end, := a sequence of bytes that repeats after 256; $D200-$D7FF := $EE; the destination
; $D200, DY $1234, CDUMMY $77; the call with interrupts off and the carry set.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 96-byte record from +2:
;   +0 the case, +1 0, +2 the carry (A and the other flags are scratch), +3 IFF2 (read twice), +4..+18 the block after (SX SY DX DY NX NY CDUMMY ARG LOGOP), +19 0,
;   +20 how many bytes from $D200 on were changed: the address after the last one that is not $EE, minus $D200 (2),
;   +22..+85 $D200-$D23F, +86..+95 0.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubbmv.asm --row msx2all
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
cur     equ     $E920                   ; the case: 12 bytes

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
                ld      bc, 12
                ldir
                ld      (tp), hl
                ld      a, (cur)
                call    CHGMOD
                di
                call    source
                ld      hl, DEST
                ld      de, DEST+1
                ld      bc, $05FF
                ld      (hl), $EE
                ldir
                ld      hl, (cur+1)             ; SX, SY
                ld      (BLOCK), hl
                ld      hl, (cur+3)
                ld      (BLOCK+2), hl
                ld      hl, DEST
                ld      (BLOCK+4), hl
                ld      hl, $1234
                ld      (BLOCK+6), hl
                ld      hl, (cur+5)             ; NX, NY
                ld      (BLOCK+8), hl
                ld      hl, (cur+7)
                ld      (BLOCK+10), hl
                ld      a, $77
                ld      (BLOCK+12), a
                ld      hl, (cur+9)             ; ARG, LOGOP
                ld      (BLOCK+13), hl
                ld      a, (cur+11)
                ld      (ACPAGE), a
                ld      hl, BLOCK
                ld      ix, $0199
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
                push    de
                ld      hl, DEST+$05FF
                ld      bc, $0600
c_last:
                ld      a, (hl)
                cp      $EE
                jr      nz, c_len
                dec     hl
                dec     bc
                ld      a, b
                or      c
                jr      nz, c_last
c_len:
                pop     hl
                ld      (hl), c
                inc     hl
                ld      (hl), b
                inc     hl
                ex      de, hl
                ld      hl, DEST
                ld      bc, 64
                ldir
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
                or      $40
                out     ($99), a
s_b:
                ld      a, (seq)                ; seq := seq x 5 + 1
                ld      c, a
                add     a, a
                add     a, a
                add     a, c
                inc     a
                ld      (seq), a
                out     ($98), a
                djnz    s_b
                ret

cases:
                db      5                       ; 0 SCREEN 5 8x4
                dw      8, 8, 8, 4
                db      $00, $00, 0
                db      5                       ; 1 SCREEN 5 7x3
                dw      8, 8, 7, 3
                db      $00, $00, 0
                db      6                       ; 2 SCREEN 6 7x3
                dw      8, 8, 7, 3
                db      $00, $00, 0
                db      7                       ; 3 SCREEN 7 7x3
                dw      8, 8, 7, 3
                db      $00, $00, 0
                db      8                       ; 4 SCREEN 8 3x3
                dw      8, 8, 3, 3
                db      $00, $00, 0
                db      5                       ; 5 SCREEN 5 5x1
                dw      8, 8, 5, 1
                db      $00, $00, 0
                db      6                       ; 6 SCREEN 6 5x1
                dw      8, 8, 5, 1
                db      $00, $00, 0
                db      6                       ; 7 SCREEN 6 6x1
                dw      8, 8, 6, 1
                db      $00, $00, 0
                db      5                       ; 8 SCREEN 5 from X 9, 4x2
                dw      9, 8, 4, 2
                db      $00, $00, 0
                db      6                       ; 9 SCREEN 6 from X 9, 5x2
                dw      9, 8, 5, 2
                db      $00, $00, 0
                db      6                       ; 10 SCREEN 6 from X 11, 8x1
                dw      11, 8, 8, 1
                db      $00, $00, 0
                db      5                       ; 11 SCREEN 5 DIX from X 15, 8x2
                dw      15, 8, 8, 2
                db      $04, $00, 0
                db      5                       ; 12 SCREEN 5 DIY from Y 11, 4x4
                dw      8, 11, 4, 4
                db      $08, $00, 0
                db      8                       ; 13 SCREEN 8 DIX DIY from (11,10), 4x3
                dw      11, 10, 4, 3
                db      $0C, $00, 0
                db      5                       ; 14 LOGOP $13
                dw      8, 8, 8, 2
                db      $00, $13, 0
                db      5                       ; 15 ARG $43
                dw      8, 8, 8, 2
                db      $43, $00, 0
                db      5                       ; 16 ACPAGE 1
                dw      8, 8, 8, 2
                db      $00, $00, 1
                db      5                       ; 17 SCREEN 5 a dot
                dw      8, 8, 1, 1
                db      $00, $00, 0
                db      8                       ; 18 SCREEN 8 a dot
                dw      8, 8, 1, 1
                db      $00, $00, 0
                db      5                       ; 19 SCREEN 5 from X 250, 16x2
                dw      250, 8, 16, 2
                db      $00, $00, 0
                db      8                       ; 20 SCREEN 8 from X 250, 16x2
                dw      250, 8, 16, 2
                db      $00, $00, 0
                db      5                       ; 21 SCREEN 5 DIX from X 3, 8x2
                dw      3, 8, 8, 2
                db      $04, $00, 0
                db      5                       ; 22 SCREEN 5 from Y 210, 4x4
                dw      8, 210, 4, 4
                db      $00, $00, 0
                db      5                       ; 23 SCREEN 5 DIY from Y 1, 4x4
                dw      8, 1, 4, 4
                db      $08, $00, 0
                db      5                       ; 24 NX 257
                dw      8, 8, 257, 1
                db      $00, $00, 0
                db      5                       ; 25 NX 256
                dw      8, 8, 256, 1
                db      $00, $00, 0
                db      $FF

                ds      $8000 - $, $FF
