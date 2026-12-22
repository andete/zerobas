; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBCLS2 -- docs/msx2/sub/CLS.md: the sub-ROM's CLS ($0115) through EXTROM: the fill bytes in every mode, the page,
; 192 lines, 80 columns, which cells give the tables, SCRMOD out of range, the interrupt state after.
; Each case (the table `cases`: the mode, BAKCLR, flags (1: interrupts on at entry, 2: 192 lines, 4: 80 columns), two
; cells to change after CHGMOD (address, value; address 0: none), four VRAM windows / 8): CHGMOD, the windows := $5A,
; CSRX and CSRY 5, LINTTB $77, ACPAGE, DPPAGE and LOGOPR 0, CNSDFG $00, the cells, the call.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 64-byte record from +2:
;   +0 the case, +1 IFF2 (read twice), +2 CSRY, +3 CSRX, +4 CNSDFG, +5 LOGOPR, +6 BAKCLR, +7 SCRMOD, +8 LINTTB's 24
;   bytes, +32 the windows, 8 bytes each.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubcls2.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports.
;
; @cap C000
; @caplen 0F00
; @timeout 120

CHGMOD  equ     $005F
EXTROM  equ     $015F
LINL40  equ     $F3AE
CSRY    equ     $F3DC
CNSDFG  equ     $F3DE
FORCLR  equ     $F3E9
DPPAGE  equ     $FAF5
ACPAGE  equ     $FAF6
LOGOPR  equ     $FB02
LINTTB  equ     $FBB2
SCRMOD  equ     $FCAF
RG9SAV  equ     $FFE8
DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
rIFF    equ     $E909
cur     equ     $E920                   ; the case: 17 bytes

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $0F00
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
                ld      bc, 17
                ldir
                ld      (tp), hl
                xor     a
                ld      (CNSDFG), a
                ld      a, (cur+2)
                and     4
                ld      a, 40
                jr      z, c_width
                add     a, a
c_width:
                ld      (LINL40), a
                ld      hl, $0F0F               ; FORCLR 15, BAKCLR 15, BDRCLR 4: CHGMOD's own clear
                ld      (FORCLR), hl
                ld      a, 4
                ld      (FORCLR+2), a
                ld      a, (cur)
                call    CHGMOD
                di
                ld      a, (cur+2)
                and     2
                jr      z, c_lines
                ld      a, (RG9SAV)
                and     $7F
                ld      (RG9SAV), a
                out     ($99), a
                ld      a, $89
                out     ($99), a
c_lines:
                ld      c, $40
                call    windows
                ld      a, (cur+1)
                ld      (FORCLR+1), a
                ld      hl, $0505
                ld      (CSRY), hl
                ld      hl, LINTTB
                ld      b, 24
c_lt:
                ld      (hl), $77
                inc     hl
                djnz    c_lt
                xor     a
                ld      (ACPAGE), a
                ld      (DPPAGE), a
                ld      (LOGOPR), a
                ld      hl, (cur+3)
                ld      a, (cur+5)
                call    poke
                ld      hl, (cur+6)
                ld      a, (cur+8)
                call    poke
                ld      ix, $0115
                ld      a, (cur+2)
                rrca
                jr      nc, c_go
                ei
c_go:
                ld      a, 0                    ; keeps the flags; then Z set, as for the main ROM's CLS
                cp      a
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
                ld      de, (ptr)
                ld      a, (cidx)
                ld      (de), a
                inc     de
                ld      a, (rIFF)
                ld      (de), a
                inc     de
                ld      hl, CSRY
                ldi
                ldi
                ldi
                ld      a, (LOGOPR)
                ld      (de), a
                inc     de
                ld      a, (FORCLR+1)
                ld      (de), a
                inc     de
                ld      a, (SCRMOD)
                ld      (de), a
                inc     de
                ld      hl, LINTTB
                ld      bc, 24
                ldir
                ld      c, 0
                call    windows
                ld      (ptr), de
                xor     a
                ld      (ACPAGE), a
                ld      (DPPAGE), a
                ld      (LOGOPR), a
                ld      hl, $0000               ; the tables' cells back to the start-up values
                ld      ($F3B3), hl
                ld      hl, $0000
                ld      ($F3CB), hl
                ld      ($F3D5), hl
                ld      hl, cidx
                inc     (hl)
                ld      a, (hl)
                ld      (CAP+1), a
                jp      c_next
finish:
                ld      a, 40
                ld      (LINL40), a
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
                xor     a
                call    CHGMOD
                ei
fin:
                jr      fin

poke:
                ld      b, a
                ld      a, h
                or      l
                ret     z
                ld      (hl), b
                ret

; the four windows: C $40: := $5A, C 0: read to DE, once the VDP is ready
windows:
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
                ld      ix, cur+9
                ld      b, 4
w_win:
                push    bc
                ld      l, (ix+0)
                ld      h, (ix+1)
                inc     ix
                inc     ix
                xor     a
                add     hl, hl
                add     hl, hl
                add     hl, hl                  ; x 8: carry = address bit 16
                rla
                ld      b, a
                ld      a, h
                rlca
                rlca
                and     3
                sla     b
                sla     b
                or      b
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                ld      a, l
                out     ($99), a
                ld      a, h
                and     $3F
                or      c
                out     ($99), a
                ld      b, 8
w_b:
                ld      a, c
                or      a
                jr      z, w_rd
                ld      a, $5A
                out     ($98), a
                jr      w_nx
w_rd:
                in      a, ($98)
                ld      (de), a
                inc     de
w_nx:
                nop
                nop
                djnz    w_b
                pop     bc
                djnz    w_win
                xor     a
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                ret

cases:
                db      0, $C5, 0                 ; 0 SCREEN 0, DI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0077, $0078, $0100
                db      1, $C5, 0                 ; 1 SCREEN 1, DI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0300, $035F, $0360, $0400
                db      2, $C5, 0                 ; 2 SCREEN 2, DI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $02FF, $0400, $06FF
                db      3, $C5, 0                 ; 3 SCREEN 3, DI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $00BF, $00C0, $0100
                db      4, $C5, 0                 ; 4 SCREEN 4, DI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $02FF, $0400, $06FF
                db      5, $C5, 0                 ; 5 SCREEN 5, DI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      6, $C5, 0                 ; 6 SCREEN 6, DI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      7, $C5, 0                 ; 7 SCREEN 7, DI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $1A7F, $1A80, $2000
                db      8, $C5, 0                 ; 8 SCREEN 8, DI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $1A7F, $1A80, $2000
                db      0, $C5, 1                 ; 9 SCREEN 0, EI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0077, $0078, $0100
                db      1, $C5, 1                 ; 10 SCREEN 1, EI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0300, $035F, $0360, $0400
                db      2, $C5, 1                 ; 11 SCREEN 2, EI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $02FF, $0400, $06FF
                db      3, $C5, 1                 ; 12 SCREEN 3, EI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $00BF, $00C0, $0100
                db      4, $C5, 1                 ; 13 SCREEN 4, EI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $02FF, $0400, $06FF
                db      5, $C5, 1                 ; 14 SCREEN 5, EI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      6, $C5, 1                 ; 15 SCREEN 6, EI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      7, $C5, 1                 ; 16 SCREEN 7, EI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $1A7F, $1A80, $2000
                db      8, $C5, 1                 ; 17 SCREEN 8, EI
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $1A7F, $1A80, $2000
                db      5, $0F, 0                 ; 18 SCREEN 5 BAKCLR $0F
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      5, $4A, 0                 ; 19 SCREEN 5 BAKCLR $4A
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      6, $01, 0                 ; 20 SCREEN 6 BAKCLR $01
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      6, $02, 0                 ; 21 SCREEN 6 BAKCLR $02
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      6, $04, 0                 ; 22 SCREEN 6 BAKCLR $04
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      6, $08, 0                 ; 23 SCREEN 6 BAKCLR $08
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      6, $4A, 0                 ; 24 SCREEN 6 BAKCLR $4A
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      7, $4A, 0                 ; 25 SCREEN 7 BAKCLR $4A
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $1A7F, $1A80, $2000
                db      8, $FF, 0                 ; 26 SCREEN 8 BAKCLR $FF
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $1A7F, $1A80, $2000
                db      5, $06, 0                 ; 27 SCREEN 5 ACPAGE 1
                dw      $FAF6
                db      $01
                dw      $0000
                db      $00
                dw      $0000, $1000, $1D3F, $1D40
                db      5, $06, 0                 ; 28 SCREEN 5 ACPAGE 3 DPPAGE 2
                dw      $FAF6
                db      $03
                dw      $FAF5
                db      $02
                dw      $0000, $2000, $3000, $3D3F
                db      5, $06, 0                 ; 29 SCREEN 5 DPPAGE 1
                dw      $FAF5
                db      $01
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $1000, $1D3F
                db      7, $06, 0                 ; 30 SCREEN 7 ACPAGE 1
                dw      $FAF6
                db      $01
                dw      $0000
                db      $00
                dw      $0000, $2000, $3A7F, $3A80
                db      5, $06, 2                 ; 31 SCREEN 5 192 lines
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0BFF, $0C00, $0D3F, $0D40
                db      8, $06, 2                 ; 32 SCREEN 8 192 lines
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $17FF, $1800, $1A7F, $1A80
                db      8, $06, 0                 ; 33 SCREEN 8 LOGOPR 3
                dw      $FB02
                db      $03
                dw      $0000
                db      $00
                dw      $0000, $1A7F, $1A80, $2000
                db      0, $06, 4                 ; 34 SCREEN 0 80 columns
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $00EF, $00F0, $0100
                db      0, $06, 4                 ; 35 SCREEN 0 80 columns, 212 to 216 cells on
                dw      $0000
                db      $00
                dw      $0000
                db      $00
                dw      $0101, $010C, $010D, $011D
                db      0, $06, 0                 ; 36 SCREEN 0 LINLEN 37
                dw      $F3B0
                db      $25
                dw      $0000
                db      $00
                dw      $0000, $0077, $0078, $0100
                db      0, $06, 0                 ; 37 SCREEN 0 LINLEN 41
                dw      $F3B0
                db      $29
                dw      $0000
                db      $00
                dw      $0077, $0078, $00EF, $00F0
                db      0, $06, 0                 ; 38 SCREEN 0 NAMBAS $2000
                dw      $F923
                db      $20
                dw      $0000
                db      $00
                dw      $0000, $0077, $0400, $0477
                db      0, $06, 0                 ; 39 SCREEN 0 TXTNAM $2000
                dw      $F3B4
                db      $20
                dw      $0000
                db      $00
                dw      $0000, $0077, $0400, $0477
                db      2, $06, 0                 ; 40 SCREEN 2 GRPCGP $2000
                dw      $F3CC
                db      $20
                dw      $0000
                db      $00
                dw      $0000, $02FF, $0400, $06FF
                db      3, $06, 0                 ; 41 SCREEN 3 MLTCGP $1000
                dw      $F3D6
                db      $10
                dw      $0000
                db      $00
                dw      $0000, $00BF, $0200, $02BF
                db      0, $06, 0                 ; 42 SCREEN 0 key line on
                dw      $F3DE
                db      $FF
                dw      $0000
                db      $00
                dw      $0000, $0077, $0078, $0100
                db      0, $06, 0                 ; 43 SCREEN 0 key line off
                dw      $F3DE
                db      $00
                dw      $0000
                db      $00
                dw      $0000, $0077, $0078, $0100
                db      5, $06, 0                 ; 44 SCRMOD 9 in SCREEN 5
                dw      $FCAF
                db      $09
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      5, $06, 0                 ; 45 SCRMOD $FF in SCREEN 5
                dw      $FCAF
                db      $FF
                dw      $0000
                db      $00
                dw      $0000, $0D3F, $0D40, $1000
                db      8, $06, 0                 ; 46 SCRMOD 10 in SCREEN 8
                dw      $FCAF
                db      $0A
                dw      $0000
                db      $00
                dw      $0000, $1A7F, $1A80, $2000
                db      8, $06, 0                 ; 47 SCRMOD 12 in SCREEN 8
                dw      $FCAF
                db      $0C
                dw      $0000
                db      $00
                dw      $0000, $1A7F, $1A80, $2000
                db      7, $06, 0                 ; 48 SCRMOD 9 in SCREEN 7
                dw      $FCAF
                db      $09
                dw      $0000
                db      $00
                dw      $0000, $000F, $0010, $1A7F
                db      2, $06, 0                 ; 49 SCRMOD 9 in SCREEN 2
                dw      $FCAF
                db      $09
                dw      $0000
                db      $00
                dw      $0000, $02FF, $0400, $06FF
                db      7, $06, 0                 ; 50 SCRMOD 5 in SCREEN 7
                dw      $FCAF
                db      $05
                dw      $0000
                db      $00
                dw      $0000, $000F, $0010, $1A7F
                db      $FF

                ds      $8000 - $, $FF
