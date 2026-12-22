; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBBOX3 -- docs/msx2/sub/NVBXLN.md: the commands the sub-ROM's box outline sends to the VDP for the cases
; xsubbox.asm and xsubbox2.asm left open: boxes 1 to 4 high or 1 or 2 wide, points outside the screen, the pages, the
; colour's width, more LOGOPR codes, and SCREEN 2-4. Every OUT to $99 and $9B during the call is logged (@portlog).
; Each case: CHGMOD, the cells (table `cases`: 0, SCRMOD, BC, DE, GXPOS, GYPOS, LOGOPR, ACPAGE, ATRBYT; $F3F3 :=
; $0A; GRPACX 77, GRPACY 33, CLOC $1357, CMASK $24), the call through EXTROM with interrupts off.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 24-byte record from +2:
;   +0 the case, +1 A, +2 IFF2 (read twice), +3 0, +4..+11 GXPOS GYPOS GRPACX GRPACY after, +12 CLOC, +14 CMASK, +15 0,
;   +16 the $99 log's start, +18 its end, +20 the $9B log's start, +22 its end.
; The R#15 selections are dropped from the $99 log: the busy-wait's polls are among them, and their number differs
; from machine to machine. The $99 log runs from $C800, the $9B log from $E000 (inside the capture).
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubbox3.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the probe's own
; OUTs to the VDP observed by the debugger's I/O watch.
;
; @cap C000
; @caplen 28E0
; @portlog 99 E90A E8F4
; @portlog 9B E90C E8F4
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
sv      equ     $E90E                   ; the $99 log's end
sv9B    equ     $E910
st99    equ     $E912
st9B    equ     $E914
rA      equ     $E916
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
                ld      bc, $28DF
                ld      (hl), 0
                ldir
                ld      a, $C9
                ld      (ARMFN), a
                ld      hl, 0
                ld      (LP99), hl
                ld      (LP9B), hl
                ld      hl, $C800
                ld      (sv), hl
                ld      hl, $E000
                ld      (sv9B), hl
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
                ld      ix, $00C9
                ld      hl, (sv)
                ld      (st99), hl
                ld      (LP99), hl
                ld      hl, (sv9B)
                ld      (st9B), hl
                ld      (LP9B), hl
                ld      bc, (cur+2)
                ld      de, (cur+4)
                call    EXTROM
                ld      (rA), a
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
                call    nopoll
                ld      hl, (LP9B)
                ld      (sv9B), hl
                ld      hl, 0
                ld      (LP99), hl
                ld      (LP9B), hl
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
                ld      hl, st99
                ld      bc, 2
                ldir
                ld      hl, sv
                ld      bc, 2
                ldir
                ld      hl, st9B
                ld      bc, 2
                ldir
                ld      hl, sv9B
                ld      bc, 2
                ldir
                ld      (ptr), de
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

; the $99 log from (sv) to (LP99) without its R#15 pairs; (sv) := the new end, and the rest is zeroed
nopoll:
                ld      hl, (sv)
                ld      d, h
                ld      e, l
np_l:
                ld      bc, (LP99)
                ld      a, l
                cp      c
                jr      nz, np_go
                ld      a, h
                cp      b
                jr      z, np_end
np_go:
                ld      b, (hl)
                inc     hl
                ld      a, (hl)
                inc     hl
                cp      $8F
                jr      z, np_l
                ex      de, hl
                ld      (hl), b
                inc     hl
                ld      (hl), a
                inc     hl
                ex      de, hl
                jr      np_l
np_end:
                ld      (sv), de
np_z:
                ld      a, e
                cp      l
                jr      nz, np_z0
                ld      a, d
                cp      h
                ret     z
np_z0:
                xor     a
                ld      (de), a
                inc     de
                jr      np_z

cases:
                db      0, 8                    ; 0 thin 11x2
                dw      10, 10, 20, 11
                db      $00, 0, $05
                db      0, 8                    ; 1 11x3
                dw      10, 10, 20, 12
                db      $00, 0, $05
                db      0, 8                    ; 2 11x4
                dw      10, 10, 20, 13
                db      $00, 0, $05
                db      0, 5                    ; 3 horizontal 31x1
                dw      10, 10, 40, 10
                db      $03, 0, $05
                db      0, 5                    ; 4 horizontal, reversed
                dw      40, 10, 10, 10
                db      $03, 0, $05
                db      0, 5                    ; 5 vertical 1x21
                dw      10, 10, 10, 30
                db      $03, 0, $05
                db      0, 5                    ; 6 vertical, reversed
                dw      10, 30, 10, 10
                db      $03, 0, $05
                db      0, 5                    ; 7 2 wide
                dw      10, 10, 11, 30
                db      $03, 0, $05
                db      0, 5                    ; 8 a point
                dw      10, 10, 10, 10
                db      $03, 0, $05
                db      0, 5                    ; 9 2x2
                dw      10, 10, 11, 11
                db      $03, 0, $05
                db      0, 5                    ; 10 SCREEN 5 (40,30)-(10,10), ATRBYT 9
                dw      40, 30, 10, 10
                db      $00, 0, $09
                db      0, 5                    ; 11 SCREEN 5 (-5,10)-(300,250)
                dw      $FFFB, 10, 300, 250
                db      $00, 0, $05
                db      0, 5                    ; 12 SCREEN 5 (10,-5)-(40,30)
                dw      10, $FFFB, 40, 30
                db      $00, 0, $05
                db      0, 6                    ; 13 SCREEN 6 (-5,10)-(600,250)
                dw      $FFFB, 10, 600, 250
                db      $00, 0, $02
                db      0, 5                    ; 14 SCREEN 5 (300,220)-(400,230): all outside
                dw      300, 220, 400, 230
                db      $00, 0, $05
                db      0, 5                    ; 15 SCREEN 5 (10,200)-(40,240)
                dw      10, 200, 40, 240
                db      $00, 0, $05
                db      0, 5                    ; 16 SCREEN 5 (0,0)-(255,211)
                dw      0, 0, 255, 211
                db      $00, 0, $05
                db      0, 5                    ; 17 SCREEN 5 page 1
                dw      10, 10, 40, 30
                db      $00, 1, $05
                db      0, 5                    ; 18 SCREEN 5 page 3
                dw      10, 10, 40, 30
                db      $00, 3, $05
                db      0, 8                    ; 19 SCREEN 8 page 1
                dw      10, 10, 40, 30
                db      $00, 1, $05
                db      0, 6                    ; 20 SCREEN 6 ATRBYT 7
                dw      10, 10, 400, 30
                db      $00, 0, $07
                db      0, 7                    ; 21 SCREEN 7 ATRBYT $1B
                dw      10, 10, 400, 30
                db      $00, 0, $1B
                db      0, 8                    ; 22 SCREEN 8 ATRBYT $C3
                dw      10, 10, 40, 30
                db      $00, 0, $C3
                db      0, 8                    ; 23 LOGOPR 4
                dw      10, 10, 40, 30
                db      $04, 0, $05
                db      0, 8                    ; 24 LOGOPR 5
                dw      10, 10, 40, 30
                db      $05, 0, $05
                db      0, 8                    ; 25 LOGOPR 13
                dw      10, 10, 40, 30
                db      $0D, 0, $05
                db      0, 8                    ; 26 LOGOPR $1B
                dw      10, 10, 40, 30
                db      $1B, 0, $05
                db      0, 2                    ; 27 SCREEN 2 (10,10)-(40,30)
                dw      10, 10, 40, 30
                db      $00, 0, $05
                db      0, 3                    ; 28 SCREEN 3 (10,10)-(40,30)
                dw      10, 10, 40, 30
                db      $00, 0, $05
                db      0, 4                    ; 29 SCREEN 4 (10,10)-(40,30)
                dw      10, 10, 40, 30
                db      $00, 0, $05
                db      $FF

                ds      $8000 - $, $FF
