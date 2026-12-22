; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBFILL -- docs/msx2/sub/NVBXFL.md: the fill command the sub-ROM's filled box sends to the VDP: every corner
; order, boxes one pixel wide or high, points outside the screen, the pages, the colour's width, LOGOPR codes, SCREEN
; 2-4. The OUTs to $99 and $9B during the call are logged (@portlog), into buffers of 64 bytes that the log does not
; pass: the call polls the VDP until the fill is done, and those polls are logged too.
; Each case: CHGMOD, the cells (table `cases`: 0, SCRMOD, BC, DE, GXPOS, GYPOS, LOGOPR, ACPAGE, ATRBYT; $F3F3 := $0A;
; GRPACX 77, GRPACY 33, CLOC $1357, CMASK $24), the call through EXTROM with interrupts off.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 32-byte record from +2:
;   +0 the case, +1 S#2 bit 0 (CE) right after the call, +2 IFF2 (read twice), +3 0, +4..+11 GXPOS GYPOS GRPACX GRPACY
;   after, +12 CLOC, +14 CMASK, +15 0, +16 the first 8 bytes sent to $9B (R#36-R#43), +24 the first three register
;   writes through $99 other than to R#15 and R#17, as pairs (value, $80 + register), +30 0.
; What the MSX2 references send after the fill (xsubbox2.asm) is not recorded.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubfill.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the probe's own
; OUTs to the VDP observed by the debugger's I/O watch.
;
; @cap C000
; @caplen 0400
; @portlog 99 E90A E8F4 D040
; @portlog 9B E90C E8F4 D140
; @timeout 180

CHGMOD  equ     $005F
EXTROM  equ     $015F
GXPOS   equ     $FCB3
LOGOPR  equ     $FB02
ACPAGE  equ     $FAF6
CLOC    equ     $F92A
CMASK   equ     $F92C
DONE    equ     $C000
CAP     equ     $C001
ARMFN   equ     $E8F4
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
LP99    equ     $E90A
LP9B    equ     $E90C
rA      equ     $E916                   ; S#2 after the call
rIFF    equ     $E917
cur     equ     $E920                   ; the case: 13 bytes

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $03FF
                ld      (hl), 0
                ldir
                ld      a, $C9
                ld      (ARMFN), a
                ld      hl, 0
                ld      (LP99), hl
                ld      (LP9B), hl
                call    ARMFN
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
                ld      bc, 13
                ldir
                ld      (tp), hl
                ld      a, (cur+1)
                call    CHGMOD
                di
                ld      a, (cur+12)
                ld      ($F3F2), a
                ld      a, $0A
                ld      ($F3F3), a
                ld      hl, cur+6
                ld      de, GXPOS
                ld      bc, 4
                ldir
                ld      hl, 77                  ; GRPACX, GRPACY
                ld      (GXPOS+4), hl
                ld      hl, 33
                ld      (GXPOS+6), hl
                ld      hl, $1357
                ld      (CLOC), hl
                ld      a, $24
                ld      (CMASK), a
                ld      a, (cur+10)
                ld      (LOGOPR), a
                ld      a, (cur+11)
                ld      (ACPAGE), a
                ld      hl, $D000
                ld      de, $D001
                ld      bc, $017F
                ld      (hl), 0
                ldir
                ld      hl, $D000
                ld      (LP99), hl
                ld      hl, $D100
                ld      (LP9B), hl
                ld      ix, $00CD
                ld      bc, (cur+2)
                ld      de, (cur+4)
                call    EXTROM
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
                ld      hl, 0
                ld      (LP99), hl
                ld      (LP9B), hl
                ld      a, 2
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                in      a, ($99)
                and     1
                ld      (rA), a
                call    cewait
                ld      de, (ptr)
                ld      a, (cidx)
                ld      (de), a
                inc     de
                ld      a, (rA)
                ld      (de), a
                inc     de
                ld      a, (rIFF)
                ld      (de), a
                inc     de
                inc     de
                ld      hl, GXPOS
                ld      bc, 8
                ldir
                ld      hl, CLOC
                ld      bc, 3
                ldir
                inc     de
                ld      hl, $D100
                ld      bc, 8
                ldir
                ; three register writes of the $99 log
                ld      hl, $D000
                ld      c, 3
c_pair:
                ld      b, (hl)
                inc     hl
                ld      a, (hl)
                inc     hl
                or      a
                jr      z, c_pairs              ; the log's end
                cp      $8F
                jr      z, c_pair
                cp      $91
                jr      z, c_pair
                ex      de, hl
                ld      (hl), b
                inc     hl
                ld      (hl), a
                inc     hl
                ex      de, hl
                dec     c
                jr      nz, c_pair
c_pairs:
                ld      hl, (ptr)
                ld      de, 32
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

; wait for the VDP's command engine: S#2 bit 0 (CE), by hand
cewait:
                ld      a, 2
                out     ($99), a
                ld      a, $8F
                out     ($99), a
cw_lp:
                in      a, ($99)
                rrca
                jr      c, cw_lp
                xor     a
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                ret

cases:
                db      0, 8                    ; 0 (10,10)-(20,15)
                dw      10, 10, 20, 15
                db      $00, 0, $05
                db      0, 8                    ; 1 (20,15)-(10,10)
                dw      20, 15, 10, 10
                db      $00, 0, $05
                db      0, 8                    ; 2 (20,10)-(10,15)
                dw      20, 10, 10, 15
                db      $00, 0, $05
                db      0, 8                    ; 3 (10,15)-(20,10)
                dw      10, 15, 20, 10
                db      $00, 0, $05
                db      0, 5                    ; 4 a point
                dw      10, 10, 10, 10
                db      $03, 0, $05
                db      0, 5                    ; 5 one row
                dw      10, 10, 40, 10
                db      $03, 0, $05
                db      0, 5                    ; 6 one row, reversed
                dw      40, 10, 10, 10
                db      $03, 0, $05
                db      0, 5                    ; 7 one column
                dw      10, 10, 10, 30
                db      $03, 0, $05
                db      0, 5                    ; 8 one column, reversed
                dw      10, 30, 10, 10
                db      $03, 0, $05
                db      0, 5                    ; 9 SCREEN 5 (-5,10)-(300,250)
                dw      $FFFB, 10, 300, 250
                db      $00, 0, $05
                db      0, 5                    ; 10 SCREEN 5 (300,250)-(-5,10)
                dw      300, 250, $FFFB, 10
                db      $00, 0, $05
                db      0, 5                    ; 11 SCREEN 5 (10,-5)-(40,30)
                dw      10, $FFFB, 40, 30
                db      $00, 0, $05
                db      0, 6                    ; 12 SCREEN 6 (600,250)-(-5,10)
                dw      600, 250, $FFFB, 10
                db      $00, 0, $02
                db      0, 5                    ; 13 SCREEN 5 (300,220)-(400,230): all outside
                dw      300, 220, 400, 230
                db      $00, 0, $05
                db      0, 8                    ; 14 SCREEN 8 (0,0)-(255,211)
                dw      0, 0, 255, 211
                db      $00, 0, $05
                db      0, 5                    ; 15 SCREEN 5 page 1
                dw      10, 10, 40, 30
                db      $00, 1, $05
                db      0, 5                    ; 16 SCREEN 5 page 3
                dw      40, 30, 10, 10
                db      $00, 3, $05
                db      0, 8                    ; 17 SCREEN 8 page 1
                dw      10, 10, 40, 30
                db      $00, 1, $05
                db      0, 6                    ; 18 SCREEN 6 ATRBYT 7
                dw      10, 10, 400, 30
                db      $00, 0, $07
                db      0, 7                    ; 19 SCREEN 7 ATRBYT $1B
                dw      10, 10, 400, 30
                db      $00, 0, $1B
                db      0, 8                    ; 20 SCREEN 8 ATRBYT $C3
                dw      10, 10, 40, 30
                db      $00, 0, $C3
                db      0, 8                    ; 21 LOGOPR 5
                dw      10, 10, 40, 30
                db      $05, 0, $05
                db      0, 8                    ; 22 LOGOPR 13
                dw      10, 10, 40, 30
                db      $0D, 0, $05
                db      0, 8                    ; 23 LOGOPR $1B
                dw      10, 10, 40, 30
                db      $1B, 0, $05
                db      0, 2                    ; 24 SCREEN 2 (10,10)-(40,30)
                dw      10, 10, 40, 30
                db      $00, 0, $05
                db      0, 2                    ; 25 SCREEN 2 (40,30)-(10,10)
                dw      40, 30, 10, 10
                db      $00, 0, $05
                db      0, 3                    ; 26 SCREEN 3 (10,10)-(40,30)
                dw      10, 10, 40, 30
                db      $00, 0, $05
                db      0, 4                    ; 27 SCREEN 4 (10,10)-(40,30)
                dw      10, 10, 40, 30
                db      $00, 0, $05
                db      $FF

                ds      $8000 - $, $FF
