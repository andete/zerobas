; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XKANA -- docs/msx2/sub/KYKLOK.md and PUTCHR.md: the sub-ROM's entries at $0135 and $0139, through EXTROM.
; Each case (the table `cases`, 11 bytes): the entry (word), A, KANAST, MODE, PSG register 15, PUTPNT, GETPNT, 1 for
; EI. KEYBUF and the two bytes after it: $80 up; F $D7, BC $1357, DE $9BDF, HL $2468. The keyboard scan is held off.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case a 72-byte record from +3:
;   +0 A, F, +2 bit 7 IFF2 (read twice), +3 B, C, D, E, H, L, +9 KANAST, MODE, PSG register 15, +12 PUTPNT, GETPNT,
;   +16 KEYBUF and the two bytes after it (42), +58 CAPST, +59 0 (12), +71 $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xkana.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the PSG's published ports.
;
; @cap C000
; @caplen 9F0
; @timeout 120

EXTROM  equ     $015F
PUTPNT  equ     $F3F8
GETPNT  equ     $F3FA
KEYBUF  equ     $FBF0
MODE    equ     $FAFC
CAPST   equ     $FCAB
KANAST  equ     $FCAC
DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $E904
tp      equ     $E906
rAF     equ     $E908
rBC     equ     $E90A
rDE     equ     $E90C
rHL     equ     $E90E
rFLG    equ     $E910
cur     equ     $E920

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $09F0
                ld      (hl), 0
                ldir
                ld      hl, CAP+3
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
c_next:
                di
                ld      hl, (tp)
                ld      de, cur
                ld      bc, 11
                ldir
                ld      (tp), hl
                ld      a, $FF                  ; no key scan during a case
                ld      ($F3F6), a
                ld      a, (cur+3)
                ld      (KANAST), a
                ld      a, (cur+4)
                ld      (MODE), a
                ld      a, 15
                out     ($A0), a
                ld      a, (cur+5)
                out     ($A1), a
                ld      hl, (cur+6)
                ld      (PUTPNT), hl
                ld      hl, (cur+8)
                ld      (GETPNT), hl
                ld      hl, KEYBUF
                ld      a, $80
c_keys:
                ld      (hl), a
                inc     hl
                inc     a
                cp      $80 + 42
                jr      nz, c_keys
                ld      hl, c_back
                push    hl
                ld      a, (cur+2)
                ld      h, a
                ld      l, $D7
                push    hl
                pop     af
                ex      af, af'
                ld      ix, (cur)
                ld      a, (cur+10)
                ld      bc, $1357
                ld      de, $9BDF
                ld      hl, $2468
                or      a
                jr      z, c_di
                ex      af, af'
                ei
                jp      EXTROM                  ; it returns to c_back
c_di:
                ex      af, af'
                jp      EXTROM
c_back:
                ld      (rBC), bc
                ld      (rDE), de
                ld      (rHL), hl
                push    af
                ld      a, i
                jp      pe, c_on                ; IFF2 set; a 0 is read again, as an
                ld      a, i                    ; interrupt taken during LD A,I reads 0
                jp      pe, c_on
                xor     a
                jr      c_iff
c_on:
                ld      a, $80
c_iff:
                di
                ld      (rFLG), a
                pop     hl
                ld      (rAF), hl
                ld      de, (ptr)
                ld      hl, rAF+1
                call    two
                ld      a, (rFLG)
                call    one
                ld      hl, rBC+1
                call    two
                ld      hl, rDE+1
                call    two
                ld      hl, rHL+1
                call    two
                ld      a, (KANAST)
                call    one
                ld      a, (MODE)
                call    one
                ld      a, 15
                out     ($A0), a
                in      a, ($A2)
                call    one
                ld      hl, PUTPNT
                ld      bc, 4
                ldir
                ld      hl, KEYBUF
                ld      bc, 42
                ldir
                ld      a, (CAPST)
                call    one
                xor     a
                ld      b, 12
c_pad:
                call    one
                djnz    c_pad
                ld      a, $5E
                call    one
                ld      (ptr), de
                ld      hl, (CAP+1)
                inc     hl
                ld      (CAP+1), hl
                ld      hl, (tp)
                ld      de, cases_end
                or      a
                sbc     hl, de
                jp      nz, c_next
                xor     a
                ld      (KANAST), a
                ld      hl, KEYBUF              ; no key waiting
                ld      (PUTPNT), hl
                ld      (GETPNT), hl
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
                ei
fin:
                jr      fin

; the byte at HL, then the one before it, to DE on
two:
                ld      a, (hl)
                call    one
                dec     hl
                ld      a, (hl)
one:
                ld      (de), a
                inc     de
                ret

cases:
                dw      $0135
                db      $D3, $00, $00, $0F
                dw      $FBF3, $FBF1
                db      0  ; 0 KYKLOK KANAST 00 MODE 00 R15 0F
                dw      $0135
                db      $D3, $00, $00, $CF
                dw      $FBF3, $FBF1
                db      0  ; 1 KYKLOK KANAST 00 MODE 00 R15 CF
                dw      $0135
                db      $D3, $00, $01, $0F
                dw      $FBF3, $FBF1
                db      0  ; 2 KYKLOK KANAST 00 MODE 01 R15 0F
                dw      $0135
                db      $D3, $00, $01, $CF
                dw      $FBF3, $FBF1
                db      0  ; 3 KYKLOK KANAST 00 MODE 01 R15 CF
                dw      $0135
                db      $D3, $FF, $00, $0F
                dw      $FBF3, $FBF1
                db      0  ; 4 KYKLOK KANAST FF MODE 00 R15 0F
                dw      $0135
                db      $D3, $FF, $00, $CF
                dw      $FBF3, $FBF1
                db      0  ; 5 KYKLOK KANAST FF MODE 00 R15 CF
                dw      $0135
                db      $D3, $FF, $01, $0F
                dw      $FBF3, $FBF1
                db      0  ; 6 KYKLOK KANAST FF MODE 01 R15 0F
                dw      $0135
                db      $D3, $FF, $01, $CF
                dw      $FBF3, $FBF1
                db      0  ; 7 KYKLOK KANAST FF MODE 01 R15 CF
                dw      $0135
                db      $D3, $01, $00, $0F
                dw      $FBF3, $FBF1
                db      0  ; 8 KYKLOK KANAST 01 MODE 00 R15 0F
                dw      $0135
                db      $D3, $01, $00, $CF
                dw      $FBF3, $FBF1
                db      0  ; 9 KYKLOK KANAST 01 MODE 00 R15 CF
                dw      $0135
                db      $D3, $01, $01, $0F
                dw      $FBF3, $FBF1
                db      0  ; 10 KYKLOK KANAST 01 MODE 01 R15 0F
                dw      $0135
                db      $D3, $01, $01, $CF
                dw      $FBF3, $FBF1
                db      0  ; 11 KYKLOK KANAST 01 MODE 01 R15 CF
                dw      $0135
                db      $D3, $80, $00, $0F
                dw      $FBF3, $FBF1
                db      0  ; 12 KYKLOK KANAST 80 MODE 00 R15 0F
                dw      $0135
                db      $D3, $80, $00, $CF
                dw      $FBF3, $FBF1
                db      0  ; 13 KYKLOK KANAST 80 MODE 00 R15 CF
                dw      $0135
                db      $D3, $80, $01, $0F
                dw      $FBF3, $FBF1
                db      0  ; 14 KYKLOK KANAST 80 MODE 01 R15 0F
                dw      $0135
                db      $D3, $80, $01, $CF
                dw      $FBF3, $FBF1
                db      0  ; 15 KYKLOK KANAST 80 MODE 01 R15 CF
                dw      $0135
                db      $D3, $FE, $00, $0F
                dw      $FBF3, $FBF1
                db      0  ; 16 KYKLOK KANAST FE MODE 00 R15 0F
                dw      $0135
                db      $D3, $FE, $00, $CF
                dw      $FBF3, $FBF1
                db      0  ; 17 KYKLOK KANAST FE MODE 00 R15 CF
                dw      $0135
                db      $D3, $FE, $01, $0F
                dw      $FBF3, $FBF1
                db      0  ; 18 KYKLOK KANAST FE MODE 01 R15 0F
                dw      $0135
                db      $D3, $FE, $01, $CF
                dw      $FBF3, $FBF1
                db      0  ; 19 KYKLOK KANAST FE MODE 01 R15 CF
                dw      $0135
                db      $D3, $00, $FE, $4F
                dw      $FBF3, $FBF1
                db      0  ; 20 KYKLOK MODE FE
                dw      $0135
                db      $D3, $FF, $FF, $4F
                dw      $FBF3, $FBF1
                db      0  ; 21 KYKLOK MODE FF
                dw      $0135
                db      $00, $FF, $00, $4F
                dw      $FBF3, $FBF1
                db      0  ; 22 KYKLOK KANAST FF, A 00
                dw      $0135
                db      $D3, $00, $00, $CF
                dw      $FBF3, $FBF1
                db      1  ; 23 KYKLOK KANAST 00 EI
                dw      $0135
                db      $D3, $FF, $00, $CF
                dw      $FBF3, $FBF1
                db      1  ; 24 KYKLOK KANAST FF EI
                dw      $0135
                db      $D3, $FF, $01, $4F
                dw      $FBF3, $FBF1
                db      1  ; 25 KYKLOK MODE 01 EI
                dw      $0139
                db      $51, $00, $00, $8F
                dw      $FBF0, $FBF0
                db      0  ; 26 PUTCHR empty
                dw      $0139
                db      $51, $00, $00, $8F
                dw      $FBF0, $FBF0
                db      1  ; 27 PUTCHR empty EI
                dw      $0139
                db      $00, $00, $00, $8F
                dw      $FBF5, $FBF2
                db      0  ; 28 PUTCHR A 00
                dw      $0139
                db      $FF, $00, $00, $8F
                dw      $FBF5, $FBF2
                db      0  ; 29 PUTCHR A FF
                dw      $0139
                db      $41, $00, $00, $8F
                dw      $FC17, $FC00
                db      0  ; 30 PUTCHR wrap
                dw      $0139
                db      $42, $00, $00, $8F
                dw      $FBF5, $FBF6
                db      0  ; 31 PUTCHR full
                dw      $0139
                db      $42, $00, $00, $8F
                dw      $FBF5, $FBF6
                db      1  ; 32 PUTCHR full EI
                dw      $0139
                db      $43, $00, $00, $8F
                dw      $FC17, $FBF0
                db      0  ; 33 PUTCHR full at the wrap
                dw      $0139
                db      $44, $00, $00, $8F
                dw      $FC16, $FC00
                db      0  ; 34 PUTCHR last place
cases_end:

                ds      $8000 - $, $FF
