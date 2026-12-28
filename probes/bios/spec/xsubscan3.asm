; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBSCAN3 -- docs/msx2/sub/SCANR.md / SCANL.md: what xsubscan2.asm left open for the sub-ROM's PAINT scans at $00C1
; (SCANR) and $00C5 (SCANL), through EXTROM, on the MSX2 / MSX2+ references: ATRBYT already on the line, the screen's
; edges, SCANR's DE bound, the page, LOGOPR, SCREEN 5-7, and SCREEN 2-4.
; Per case (the table `cases`): CHGMOD; the row (Y 50; SCREEN 2-4: multicolour block row 20) all 0, then the listed
; segments (X, length, colour); ACPAGE, LOGOPR, BRDATR as given, ATRBYT $05, CSAVEA / CSAVEM $1357 / $2468; MAPXYC to
; the start; the call with B 1 and interrupts off, every OUT to $98, $99 and $9B logged. Op 2 calls SCANR first and
; logs only the SCANL after it.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 64-byte record from +2:
;   +0 the case, +1 0, +2 0, +3 IFF2 (read twice), +4 C, +5 0, +6 DE, +8 HL, +10 CLOC, +12 CMASK, +13 CSAVEA, +15 CSAVEM,
;   +17 0, +18 the $99 log's start and end, +22 the $9B log's, +26 the $98 log's, +30 0, +32 the row's 32 bytes
;   (SCREEN 2-4 only; in SCREEN 5-8 the logged commands say what was painted).
; A, F and B are scratch on the references and are not recorded. The R#15 selections are dropped from the $99 log: the
; busy-wait's polls are among them, and their number differs from machine to machine.
; The logs run from $CF00 ($99), $E000 ($9B) and $E380 ($98), inside the capture. Decoder: evidence/xsubscan3_decode.py@75c35e018.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubscan3.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; BIOS entries and work-area cells, the VDP's published ports, the machine's OUTs to the VDP
; observed by the debugger's I/O watch.
;
; @cap C000
; @caplen 2600
; @portlog 99 E90A E8F4
; @portlog 9B E90C E8F4
; @portlog 98 E90E E8F4
; @timeout 180
CHGMOD  equ     $005F
EXTROM  equ     $015F
ATRBYT  equ     $F3F2
CLOC    equ     $F92A
CSAVEA  equ     $F942
ACPAGE  equ     $FAF6
LOGOPR  equ     $FB02
BRDATR  equ     $FCB2
DONE    equ     $C000
CAP     equ     $C001
ARMFN   equ     $E8F4
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
LP99    equ     $E90A                   ; the log pointers; 0 logs nothing
LP9B    equ     $E90C
LP98    equ     $E90E
sv      equ     $E912                   ; where each log goes on: $99, $9B, $98
rBC     equ     $E922
rDE     equ     $E924
rHL     equ     $E926
rIFF    equ     $E928
cur     equ     $E930                   ; SCRMOD, op, DE, X, ACPAGE, LOGOPR, BRDATR = 9
seg     equ     $E940                   ; a segment: X, length, colour
cmdb    equ     $E950                   ; R#36-R#46
row     equ     $E960                   ; SCREEN 2-4: 64 blocks

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $25FF
                ld      (hl), 0
                ldir
                ld      hl, 0
                ld      (LP99), hl
                ld      (LP9B), hl
                ld      (LP98), hl
                ld      hl, $CF00
                ld      (sv), hl
                ld      hl, $E000
                ld      (sv+2), hl
                ld      hl, $E380
                ld      (sv+4), hl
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
                ld      bc, 9
                ldir
                ld      (tp), hl
                ld      a, (cur)
                call    CHGMOD
                di
                ; the row, all 0
                ld      hl, row
                ld      de, row+1
                ld      bc, 63
                ld      (hl), 0
                ldir
                ld      hl, 0
                ld      (seg), hl
                ld      (seg+2), hl             ; NX 0: the whole width
                xor     a
                ld      (seg+4), a
                ld      a, (cur)
                cp      5
                call    nc, fill
s_next:
                ld      hl, (tp)
                ld      a, (hl)
                inc     hl
                and     (hl)
                inc     a
                jr      z, s_end
                dec     hl
                ld      de, seg
                ld      bc, 5
                ldir
                ld      (tp), hl
                call    fill
                jr      s_next
s_end:
                inc     hl
                ld      (tp), hl
                ld      a, (cur)
                cp      5
                call    c, putrow
                ; the cells
                ld      a, 5
                ld      (ATRBYT), a
                ld      a, (cur+6)
                ld      (ACPAGE), a
                ld      a, (cur+7)
                ld      (LOGOPR), a
                ld      a, (cur+8)
                ld      (BRDATR), a
                ld      hl, $1357
                ld      (CSAVEA), hl
                ld      hl, $2468
                ld      (CSAVEA+2), hl
                call    start
                ld      a, (cur+1)
                cp      2
                jr      nz, c_go
                ld      b, 1
                ld      de, 1
                ld      ix, $00C1
                call    EXTROM
                di
                call    cewait
                call    start
c_go:
                ld      hl, (sv)
                ld      (LP99), hl
                ld      hl, (sv+2)
                ld      (LP9B), hl
                ld      hl, (sv+4)
                ld      (LP98), hl
                ld      ix, (ptr)
                ld      hl, sv
                push    ix
                pop     de
                ld      a, e
                add     a, 18                   ; the logs' starts, 4 bytes apart
                ld      e, a
                call    putptrs
                ld      ix, $00C1
                ld      a, (cur+1)
                or      a
                jr      z, c_call
                ld      ix, $00C5
c_call:
                ld      bc, $01A5
                ld      de, (cur+2)
                ld      hl, $4A5B
                call    EXTROM
                ld      b, 0
                ld      (rBC), bc
                ld      (rDE), de
                ld      (rHL), hl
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
                ld      (sv+2), hl
                ld      hl, (LP98)
                ld      (sv+4), hl
                ld      hl, 0
                ld      (LP99), hl
                ld      (LP9B), hl
                ld      (LP98), hl
                call    cewait
                ld      ix, (ptr)
                push    ix
                pop     de
                ld      a, e
                add     a, 20
                ld      e, a
                ld      hl, sv
                call    putptrs
                ld      a, (cidx)
                ld      (ix+0), a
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
                ld      hl, CLOC
                ld      bc, 3
                ldir
                ld      hl, CSAVEA
                ld      bc, 4
                ldir
                ld      hl, (ptr)
                ld      bc, 32
                add     hl, bc
                ld      a, (cur)
                cp      5
                call    c, getrow
                ld      hl, (ptr)
                ld      bc, 64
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

; three words from HL to DE, DE + 4, DE + 8 (a record never crosses a page there: 64-byte records from CAP+2
; keep E + 28 below 256 for every start)
putptrs:
                ld      b, 3
pp_l:
                ld      a, (hl)
                ld      (de), a
                inc     hl
                inc     de
                ld      a, (hl)
                ld      (de), a
                inc     hl
                inc     de
                inc     de
                inc     de
                djnz    pp_l
                ret

; MAPXYC to the start: Y 50, or block row 20 in SCREEN 2-4
start:
                ld      bc, (cur+4)
                ld      de, 50
                ld      a, (cur)
                cp      5
                jr      nc, st_go
                ; the sub-ROM's MAPXYC takes the block's own coordinates
                ld      de, 20
st_go:
                ld      ix, $0091
                call    EXTROM
                di
                ret

; a segment: LMMV on row 50 of page cur+6, or into `row` in SCREEN 2-4
fill:
                ld      a, (cur)
                cp      5
                jr      nc, f_vdp
                ld      hl, (seg)
                ld      de, row
                add     hl, de
                ld      a, (seg+2)
                ld      b, a
                ld      a, (seg+4)
f_l:
                ld      (hl), a
                inc     hl
                djnz    f_l
                ret
f_vdp:
                call    cewait
                ld      hl, (seg)
                ld      (cmdb), hl
                ld      a, 50
                ld      (cmdb+2), a
                ld      a, (cur+6)
                ld      (cmdb+3), a
                ld      hl, (seg+2)
                ld      (cmdb+4), hl
                ld      hl, 1
                ld      (cmdb+6), hl
                ld      a, (seg+4)
                ld      (cmdb+8), a
                xor     a
                ld      (cmdb+9), a
                ld      a, $80
                ld      (cmdb+10), a
                ld      a, 36
                out     ($99), a
                ld      a, $80+17
                out     ($99), a
                ld      hl, cmdb
                ld      bc, $0B9B
                otir
                call    cewait
                ret

; block row 20 of the multicolour grid: byte column c at $0204 + 8 x c, the left block in the high nibble
putrow:
                ld      hl, row
                ld      de, $0204
                ld      b, 32
pr_l:
                ld      c, $40
                call    vset
                ld      a, (hl)
                inc     hl
                rlca
                rlca
                rlca
                rlca
                or      (hl)
                inc     hl
                out     ($98), a
                ld      a, e
                add     a, 8
                ld      e, a
                djnz    pr_l
                ret
getrow:
                ld      de, $0204
                ld      b, 32
gr_l:
                ld      c, 0
                call    vset
                nop
                nop
                in      a, ($98)
                ld      (hl), a
                inc     hl
                ld      a, e
                add     a, 8
                ld      e, a
                djnz    gr_l
                ret
; the VRAM address DE (below $4000), C $40 to write
vset:
                xor     a
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                ld      a, e
                out     ($99), a
                ld      a, d
                or      c
                out     ($99), a
                ret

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

; SCRMOD, op (0 SCANR, 1 SCANL, 2 SCANR then SCANL) / DE, start X / ACPAGE, LOGOPR, BRDATR / segments X, length,
; colour, up to $FFFF
cases:
                db      8, 0                    ; 0 SCANR from 60: the run all ATRBYT
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      60, 40
                db      $05
                dw      $FFFF
                db      8, 0                    ; 1 SCANR from 60: ATRBYT at 80
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      80, 1
                db      $05
                dw      $FFFF
                db      8, 0                    ; 2 SCANR from 60: ATRBYT at the start
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      60, 1
                db      $05
                dw      $FFFF
                db      8, 0                    ; 3 SCANR from 60: ATRBYT at 60-70
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      60, 11
                db      $05
                dw      $FFFF
                db      8, 0                    ; 4 SCANR from 60: ATRBYT at 99
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      99, 1
                db      $05
                dw      $FFFF
                db      8, 0                    ; 5 SCANR from 60: ATRBYT past the border, 110
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      110, 1
                db      $05
                dw      $FFFF
                db      8, 0                    ; 6 SCANR from 60: no border to the right
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 7 SCANR from 60: no border, all ATRBYT
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      60, 196
                db      $05
                dw      $FFFF
                db      8, 0                    ; 8 SCANR from 60: no border, ATRBYT at 255
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      255, 1
                db      $05
                dw      $FFFF
                db      8, 0                    ; 9 SCANR from 60: border from 60 to 255, DE 1000
                dw      $03E8, 60
                db      0, 0, $0F
                dw      60, 196
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 10 SCANR from 60: border at 255
                dw      $0001, 60
                db      0, 0, $0F
                dw      255, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 11 SCANR from 255: start X 255
                dw      $0001, 255
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 12 SCANR from 255: start X 255 on the border, DE 5
                dw      $0005, 255
                db      0, 0, $0F
                dw      255, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 13 SCANR from 60: DE $FFC4
                dw      $FFC4, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 14 SCANR from 60: DE $FFC3
                dw      $FFC3, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 15 SCANR from 0: start X 0, DE $FFFF
                dw      $FFFF, 0
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 16 SCANR from 0: start X 0, DE $FFFE
                dw      $FFFE, 0
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 17 SCANR from 60: skip 60-62, ATRBYT 63-99, DE 4
                dw      $0004, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      60, 3
                db      $0F
                dw      63, 37
                db      $05
                dw      $FFFF
                db      8, 0                    ; 18 SCANR from 60: ACPAGE 1
                dw      $0001, 60
                db      1, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 19 SCANR from 60: LOGOPR 3
                dw      $0001, 60
                db      0, 3, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 0                    ; 20 SCANR from 60: BRDATR = ATRBYT
                dw      $0001, 60
                db      0, 0, $05
                dw      30, 1
                db      $05
                dw      100, 1
                db      $05
                dw      $FFFF
                db      5, 0                    ; 21 SCANR from 61: SCREEN 5 page 2, 61 to 98
                dw      $0001, 61
                db      2, 0, $0F
                dw      30, 1
                db      $0F
                dw      99, 1
                db      $0F
                dw      $FFFF
                db      5, 0                    ; 22 SCANR from 60: SCREEN 5, 60 to 99
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      6, 0                    ; 23 SCANR from 300: SCREEN 6, no border
                dw      $0001, 300
                db      0, 0, $03
                dw      30, 1
                db      $03
                dw      $FFFF
                db      6, 0                    ; 24 SCANR from 300: SCREEN 6, border at 400
                dw      $0001, 300
                db      0, 0, $03
                dw      30, 1
                db      $03
                dw      400, 1
                db      $03
                dw      $FFFF
                db      7, 0                    ; 25 SCANR from 301: SCREEN 7 page 1, 301 to 409
                dw      $0001, 301
                db      1, 0, $0F
                dw      410, 1
                db      $0F
                dw      $FFFF
                db      8, 1                    ; 26 SCANL from 60: the run all ATRBYT
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      31, 29
                db      $05
                dw      $FFFF
                db      8, 1                    ; 27 SCANL from 60: ATRBYT at 45
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      45, 1
                db      $05
                dw      $FFFF
                db      8, 1                    ; 28 SCANL from 60: ATRBYT at 59
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      59, 1
                db      $05
                dw      $FFFF
                db      8, 1                    ; 29 SCANL from 60: ATRBYT at 31
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      31, 1
                db      $05
                dw      $FFFF
                db      8, 1                    ; 30 SCANL from 60: ATRBYT at 50-59
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      50, 10
                db      $05
                dw      $FFFF
                db      8, 1                    ; 31 SCANL from 60: no border to the left
                dw      $0001, 60
                db      0, 0, $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 1                    ; 32 SCANL from 60: no border, all ATRBYT
                dw      $0001, 60
                db      0, 0, $0F
                dw      0, 60
                db      $05
                dw      $FFFF
                db      8, 1                    ; 33 SCANL from 0: start X 0
                dw      $0001, 0
                db      0, 0, $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 1                    ; 34 SCANL from 1: start X 1
                dw      $0001, 1
                db      0, 0, $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 1                    ; 35 SCANL from 60: border at 59
                dw      $0001, 60
                db      0, 0, $0F
                dw      59, 1
                db      $0F
                dw      $FFFF
                db      8, 2                    ; 36 SCANL from 60: after SCANR
                dw      $0001, 60
                db      0, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 1                    ; 37 SCANL from 60: ACPAGE 1, LOGOPR 3
                dw      $0001, 60
                db      1, 3, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      8, 1                    ; 38 SCANL from 60: BRDATR = ATRBYT
                dw      $0001, 60
                db      0, 0, $05
                dw      30, 1
                db      $05
                dw      100, 1
                db      $05
                dw      $FFFF
                db      5, 1                    ; 39 SCANL from 61: SCREEN 5 page 2, 31 to 60
                dw      $0001, 61
                db      2, 0, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      7, 1                    ; 40 SCANL from 301: SCREEN 7 page 1, no border
                dw      $0001, 301
                db      1, 0, $0F
                dw      410, 1
                db      $0F
                dw      $FFFF
                db      2, 0                    ; 41 SCANR from 19: SCREEN 2, border 16 and 23
                dw      $0001, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      $FFFF
                db      2, 0                    ; 42 SCANR from 19: SCREEN 2, skip 19-20, DE 3
                dw      $0003, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      19, 2
                db      $0F
                dw      $FFFF
                db      2, 0                    ; 43 SCANR from 19: SCREEN 2, skip 19-20, DE 2
                dw      $0002, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      19, 2
                db      $0F
                dw      $FFFF
                db      2, 0                    ; 44 SCANR from 60: SCREEN 2, no border
                dw      $0001, 60
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      $FFFF
                db      2, 0                    ; 45 SCANR from 19: SCREEN 2, ATRBYT all
                dw      $0001, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      19, 4
                db      $05
                dw      $FFFF
                db      3, 0                    ; 46 SCANR from 19: SCREEN 3
                dw      $0001, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      $FFFF
                db      4, 0                    ; 47 SCANR from 19: SCREEN 4
                dw      $0001, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      $FFFF
                db      2, 1                    ; 48 SCANL from 19: SCREEN 2, border 16 and 23
                dw      $0001, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      $FFFF
                db      2, 2                    ; 49 SCANL from 19: SCREEN 2, after SCANR
                dw      $0001, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      $FFFF
                db      2, 1                    ; 50 SCANL from 3: SCREEN 2, no border
                dw      $0001, 3
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      $FFFF
                db      4, 1                    ; 51 SCANL from 19: SCREEN 4
                dw      $0001, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      $FFFF
                db      8, 1                    ; 52 SCANL from 0: SCREEN 8, DE $1234
                dw      $1234, 0
                db      0, 0, $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      5, 0                    ; 53 SCANR from 60: SCREEN 5, LOGOPR 3
                dw      $0001, 60
                db      0, 3, $0F
                dw      30, 1
                db      $0F
                dw      100, 1
                db      $0F
                dw      $FFFF
                db      2, 1                    ; 54 SCANL from 0: SCREEN 2, DE $1234
                dw      $1234, 0
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      $FFFF
                db      2, 1                    ; 55 SCANL from 19: SCREEN 2, ATRBYT 17-18
                dw      $0001, 19
                db      0, 0, $0F
                dw      16, 1
                db      $0F
                dw      17, 2
                db      $05
                dw      $FFFF
                db      2, 0                    ; 56 SCANR from 60: SCREEN 2, border 60-63, DE 100
                dw      $0064, 60
                db      0, 0, $0F
                dw      60, 4
                db      $0F
                dw      $FFFF
                db      2, 0                    ; 57 SCANR from 19: SCREEN 2, DE 0 on a border at 19
                dw      $0000, 19
                db      0, 0, $0F
                dw      19, 1
                db      $0F
                dw      23, 1
                db      $0F
                dw      $FFFF
                db      0

                ds      $8000 - $, $FF
