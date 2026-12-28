; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XDOGRPH -- docs/msx2/sub/DOGRPH.md: the cases xsubbox2.asm left open for the sub-ROM's line ($0085) through EXTROM,
; on the MSX2 / MSX2+ references: which end starts a horizontal line, the major axis at 45 degrees, one point, the
; active page, LOGOPR above bit 3, ends off the screen, SCREEN 2-7, and the registers and interrupt state after.
; Per case (the table `cases`): CHGMOD, ATRBYT ($F3F2) := $05 and $F3F3 := $0A, GRPACX / GRPACY := 77 / 33, ACPAGE and
; LOGOPR as given, HL := $4A5B, interrupts off (or on where the case says so), then the call with every OUT to $98,
; $99 and $9B logged, so the VDP commands (or the VRAM writes) are read, not inferred.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 36-byte record from +2:
;   +0 the case, +1 A, +2 F, +3 IFF2 (read twice), +4 BC, +6 DE, +8 HL, +10 GXPOS GYPOS GRPACX GRPACY, +18 CLOC,
;   +20 CMASK, +21 0, +22 the $99 log's start and end, +26 the $9B log's, +30 the $98 log's, +34 0.
; The logs run from $C400 ($99), $D400 ($98) and $DC00 ($9B), inside the capture. Decoder: evidence/xdogrph_decode.py@75c35e018.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xdogrph.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the machine's
; OUTs to the VDP observed by the debugger's I/O watch.
;
; @cap C000
; @caplen 1F00
; @portlog 99 E90A E8F4
; @portlog 9B E90C E8F4
; @portlog 98 E90E E8F4
; @timeout 180
CHGMOD  equ     $005F
EXTROM  equ     $015F
ATRBYT  equ     $F3F2
CLOC    equ     $F92A
CMASK   equ     $F92C
ACPAGE  equ     $FAF6
LOGOPR  equ     $FB02
GXPOS   equ     $FCB3
DONE    equ     $C000
CAP     equ     $C001
ARMFN   equ     $E8F4
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
LP99    equ     $E90A                   ; the log pointers; 0 logs nothing
LP9B    equ     $E90C
LP98    equ     $E90E
sv99    equ     $E912                   ; where each log goes on
sv9B    equ     $E914
sv98    equ     $E916
rAF     equ     $E920                   ; the registers after the call
rIFF    equ     $E922
rBC     equ     $E924
rDE     equ     $E926
rHL     equ     $E928
cur     equ     $E930                   ; SCRMOD, BC, DE, GXPOS, GYPOS, LOGOPR, ACPAGE, EI = 12
CASELEN equ     12

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $1EFF
                ld      (hl), 0
                ldir
                ld      hl, 0
                ld      (LP99), hl
                ld      (LP9B), hl
                ld      (LP98), hl
                ld      hl, $C400
                ld      (sv99), hl
                ld      hl, $DC00
                ld      (sv9B), hl
                ld      hl, $D400
                ld      (sv98), hl
                ld      a, $C9
                ld      (ARMFN), a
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
                or      a
                jp      z, finish
                ld      de, cur
                ld      bc, CASELEN
                ldir
                ld      (tp), hl
                ld      a, (cur)
                call    CHGMOD
                di
                ld      hl, $0A05
                ld      (ATRBYT), hl
                ld      hl, (cur+5)
                ld      (GXPOS), hl
                ld      hl, (cur+7)
                ld      (GXPOS+2), hl
                ld      hl, 77
                ld      (GXPOS+4), hl
                ld      hl, 33
                ld      (GXPOS+6), hl
                ld      hl, $1234
                ld      (CLOC), hl
                ld      a, $56
                ld      (CMASK), a
                ld      a, (cur+9)
                ld      (LOGOPR), a
                ld      a, (cur+10)
                ld      (ACPAGE), a
                ; the record's index and the logs' starts
                ld      ix, (ptr)
                ld      a, (cidx)
                ld      (ix+0), a
                ld      hl, (sv99)
                ld      (ix+22), l
                ld      (ix+23), h
                ld      (LP99), hl
                ld      hl, (sv9B)
                ld      (ix+26), l
                ld      (ix+27), h
                ld      (LP9B), hl
                ld      hl, (sv98)
                ld      (ix+30), l
                ld      (ix+31), h
                ld      (LP98), hl
                ld      bc, (cur+1)
                ld      de, (cur+3)
                ld      hl, $4A5B
                ld      ix, $0085
                ld      a, (cur+11)
                or      a
                jr      z, c_call
                ei
c_call:
                call    EXTROM
                ld      (rBC), bc
                ld      (rDE), de
                ld      (rHL), hl
                push    af
                pop     hl
                ld      (rAF), hl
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
                ; the logs' ends
                ld      ix, (ptr)
                ld      hl, (LP99)
                ld      (sv99), hl
                ld      (ix+24), l
                ld      (ix+25), h
                ld      hl, (LP9B)
                ld      (sv9B), hl
                ld      (ix+28), l
                ld      (ix+29), h
                ld      hl, (LP98)
                ld      (sv98), hl
                ld      (ix+32), l
                ld      (ix+33), h
                ld      hl, 0
                ld      (LP99), hl
                ld      (LP9B), hl
                ld      (LP98), hl
                xor     a                       ; STOP: case 10's command byte is not a LINE
                out     ($99), a
                ld      a, $80+46
                out     ($99), a
                call    cewait
                ld      a, (rAF+1)
                ld      (ix+1), a
                ld      a, (rAF)
                ld      (ix+2), a
                ld      a, (rIFF)
                ld      (ix+3), a
                push    ix
                pop     hl
                ld      de, 4
                add     hl, de
                ex      de, hl
                ld      hl, rBC
                ld      bc, 6
                ldir
                ld      hl, GXPOS
                ld      bc, 8
                ldir
                ld      hl, CLOC
                ld      bc, 3
                ldir
                ld      hl, (ptr)
                ld      bc, 36
                add     hl, bc
                ld      (ptr), hl
                ld      a, (cidx)
                inc     a
                ld      (cidx), a
                ld      (CAP+1), a
                jp      c_next
finish:
                xor     a
                ld      (LOGOPR), a
                ld      (ACPAGE), a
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

; SCRMOD / BC, DE, GXPOS, GYPOS / LOGOPR, ACPAGE, entered with EI
cases:
                db      8
                dw      10, 12, 20, 12
                db      $00, 0, 0               ; 0 horizontal, BC/DE the left end
                db      8
                dw      20, 12, 10, 12
                db      $00, 0, 0               ; 1 horizontal, BC/DE the right end
                db      8
                dw      12, 9, 12, 15
                db      $00, 0, 0               ; 2 vertical, BC/DE the top end
                db      8
                dw      12, 15, 12, 9
                db      $00, 0, 0               ; 3 vertical, BC/DE the bottom end
                db      8
                dw      10, 10, 15, 15
                db      $00, 0, 0               ; 4 45 degrees, down-right
                db      8
                dw      15, 15, 10, 10
                db      $00, 0, 0               ; 5 45 degrees, the same, swapped
                db      8
                dw      10, 15, 15, 10
                db      $00, 0, 0               ; 6 45 degrees, up-right
                db      8
                dw      10, 9, 12, 15
                db      $00, 0, 0               ; 7 steep, down-right
                db      8
                dw      12, 9, 10, 15
                db      $00, 0, 0               ; 8 steep, down-left
                db      8
                dw      10, 10, 10, 10
                db      $00, 0, 0               ; 9 one point
                db      8
                dw      10, 10, 20, 12
                db      $8B, 0, 0               ; 10 LOGOPR $8B: a bit $70 does not have
                db      8
                dw      10, 10, 20, 12
                db      $00, 1, 0               ; 11 ACPAGE 1
                db      8
                dw      10, 12, 20, 10
                db      $00, 1, 0               ; 12 ACPAGE 1, GXPOS / GYPOS the top end
                db      8
                dw      10, 10, 20, 12
                db      $00, 0, 1               ; 13 entered with interrupts on
                db      8
                dw      10, 250, 20, 260
                db      $00, 0, 0               ; 14 Y past 255
                db      8
                dw      65531, 10, 20, 12
                db      $00, 0, 0               ; 15 X -5
                db      8
                dw      10, 65533, 20, 12
                db      $00, 0, 0               ; 16 Y -3
                db      5
                dw      10, 10, 20, 12
                db      $00, 2, 0               ; 17 SCREEN 5, ACPAGE 2
                db      5
                dw      20, 12, 10, 12
                db      $00, 3, 0               ; 18 SCREEN 5, ACPAGE 3, horizontal, right end first
                db      6
                dw      10, 10, 500, 12
                db      $00, 0, 0               ; 19 SCREEN 6, X 500
                db      7
                dw      500, 10, 10, 12
                db      $00, 1, 0               ; 20 SCREEN 7, X 500, ACPAGE 1
                db      2
                dw      10, 10, 13, 11
                db      $00, 0, 0               ; 21 SCREEN 2
                db      2
                dw      13, 11, 10, 10
                db      $00, 0, 0               ; 22 SCREEN 2, swapped
                db      3
                dw      10, 10, 13, 11
                db      $00, 0, 0               ; 23 SCREEN 3
                db      4
                dw      10, 10, 13, 11
                db      $00, 0, 0               ; 24 SCREEN 4
                db      4
                dw      10, 10, 13, 10
                db      $00, 0, 0               ; 25 SCREEN 4, horizontal
                db      0

                ds      $8000 - $, $FF
