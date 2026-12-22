; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBCC2 -- docs/msx2/sub/CHGCLR.md: CHGCLR through the sub-ROM's entry ($0111, by EXTROM) and the main ROM's ($0062):
; the masks of FORCLR and BAKCLR in every mode, R#7 and R#12, their copies, SCREEN 1's colour table, A against SCRMOD,
; SCRMOD out of range, the interrupt state after.
; Each case (the table `cases`: 0 sub / 1 main entry, CHGMOD's mode (bit 7: 80 columns), SCRMOD at the call, A, FORCLR,
; BAKCLR, BDRCLR, 1: interrupts on at entry, T32COL, three VRAM windows / 8): CHGMOD, the windows := $5A, R#12 := $5C
; and its copy $6B, the copy of R#7 := $77, the cells, the call.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 40-byte record from +2:
;   +0 the case, +1 IFF2 (read twice), +2 FORCLR, +3 BAKCLR, +4 BDRCLR, +5 SCRMOD, +6 the copy of R#7, +7 that of R#12,
;   +8 R#7, +9 R#12, +10 R#13 (the debugger), +11..15 0, +16 the windows, 8 bytes each.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubcc2.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; read by the debugger.
;
; @cap C000
; @caplen 0A00
; @vdpfull E8F0 E900
; @timeout 120

CHGMOD  equ     $005F
CHGCLR  equ     $0062
EXTROM  equ     $015F
LINL40  equ     $F3AE
T32COL  equ     $F3BF
RG7SAV  equ     $F3E6
FORCLR  equ     $F3E9
SCRMOD  equ     $FCAF
RG12SAV equ     $FFEB
DONE    equ     $C000
CAP     equ     $C001
SNAPFN  equ     $E8F0
SNAPP   equ     $E900
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
rIFF    equ     $E909
cur     equ     $E920                   ; the case: 16 bytes
SNAPB   equ     $E000

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $0A00
                ld      (hl), 0
                ldir
                ld      a, $C9
                ld      (SNAPFN), a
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
                ld      bc, 16
                ldir
                ld      (tp), hl
                ld      hl, $2000
                ld      (T32COL), hl
                ld      hl, $040F
                ld      (FORCLR), hl            ; 15 on 4, border 4: CHGMOD's own colours
                ld      a, 4
                ld      (FORCLR+2), a
                ld      a, (cur+1)
                rlca
                ld      a, 40
                jr      nc, c_width
                add     a, a
c_width:
                ld      (LINL40), a
                ld      a, (cur+1)
                and     $0F
                call    CHGMOD
                di
                ld      a, $5C
                out     ($99), a
                ld      a, $8C
                out     ($99), a
                ld      a, $6B
                ld      (RG12SAV), a
                ld      a, $77
                ld      (RG7SAV), a
                ld      c, $40
                call    windows
                ld      a, (cur+2)
                ld      (SCRMOD), a
                ld      hl, cur+4
                ld      de, FORCLR
                ld      bc, 3
                ldir
                ld      hl, (cur+8)
                ld      (T32COL), hl
                ld      a, (cur+7)
                rrca
                jr      nc, c_go
                ei
c_go:
                ld      a, (cur)
                rrca
                ld      a, (cur+3)
                jr      c, c_main
                ld      ix, $0111
                call    EXTROM
                jr      c_back
c_main:
                call    CHGCLR
c_back:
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
                ld      hl, SNAPB
                ld      (SNAPP), hl
                call    SNAPFN
                ld      de, (ptr)
                ld      a, (cidx)
                ld      (de), a
                inc     de
                ld      a, (rIFF)
                ld      (de), a
                inc     de
                ld      hl, FORCLR
                ld      bc, 3
                ldir
                ld      a, (SCRMOD)
                ld      (de), a
                inc     de
                ld      a, (RG7SAV)
                ld      (de), a
                inc     de
                ld      a, (RG12SAV)
                ld      (de), a
                inc     de
                ld      a, (SNAPB+7)
                ld      (de), a
                inc     de
                ld      a, (SNAPB+12)
                ld      (de), a
                inc     de
                ld      a, (SNAPB+13)
                ld      (de), a
                ld      hl, 6
                add     hl, de
                ex      de, hl
                ld      c, 0
                call    windows
                ld      (ptr), de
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

; the three windows: C $40: := $5A, C 0: read to DE
windows:
                ld      ix, cur+10
                ld      b, 3
w_win:
                push    bc
                ld      l, (ix+0)
                ld      h, (ix+1)
                inc     ix
                inc     ix
                add     hl, hl
                add     hl, hl
                add     hl, hl                  ; x 8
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
                db      0, $00, $00, $00, $3A, $C5, $F9, 0  ; 0 SCREEN 0
                dw      $2000, $0400, $0403, $0404
                db      0, $01, $01, $00, $3A, $C5, $F9, 0  ; 1 SCREEN 1
                dw      $2000, $0400, $0403, $0404
                db      0, $02, $02, $00, $3A, $C5, $F9, 0  ; 2 SCREEN 2
                dw      $2000, $0400, $0403, $0404
                db      0, $03, $03, $00, $3A, $C5, $F9, 0  ; 3 SCREEN 3
                dw      $2000, $0400, $0403, $0404
                db      0, $04, $04, $00, $3A, $C5, $F9, 0  ; 4 SCREEN 4
                dw      $2000, $0400, $0403, $0404
                db      0, $05, $05, $00, $3A, $C5, $F9, 0  ; 5 SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      0, $06, $06, $00, $3A, $C5, $F9, 0  ; 6 SCREEN 6
                dw      $2000, $0400, $0403, $0404
                db      0, $07, $07, $00, $3A, $C5, $F9, 0  ; 7 SCREEN 7
                dw      $2000, $0400, $0403, $0404
                db      0, $08, $08, $00, $3A, $C5, $F9, 0  ; 8 SCREEN 8
                dw      $2000, $0400, $0403, $0404
                db      0, $80, $00, $00, $3A, $C5, $F9, 0  ; 9 SCREEN 0, 80 columns
                dw      $2000, $0400, $0403, $0404
                db      0, $00, $00, $00, $3A, $C5, $F9, 1  ; 10 SCREEN 0 EI
                dw      $2000, $0400, $0403, $0404
                db      0, $05, $05, $00, $3A, $C5, $F9, 1  ; 11 SCREEN 5 EI
                dw      $2000, $0400, $0403, $0404
                db      0, $00, $00, $05, $3A, $C5, $F9, 0  ; 12 SCREEN 0, A 5
                dw      $2000, $0400, $0403, $0404
                db      0, $05, $05, $00, $3A, $C5, $F9, 0  ; 13 SCREEN 5, A 0
                dw      $2000, $0400, $0403, $0404
                db      0, $05, $05, $08, $3A, $C5, $F9, 0  ; 14 SCREEN 5, A 8
                dw      $2000, $0400, $0403, $0404
                db      0, $08, $08, $01, $3A, $C5, $F9, 0  ; 15 SCREEN 8, A 1
                dw      $2000, $0400, $0403, $0404
                db      0, $06, $06, $00, $3A, $C5, $01, 0  ; 16 SCREEN 6 BDRCLR 1
                dw      $2000, $0400, $0403, $0404
                db      0, $06, $06, $00, $3A, $C5, $0E, 0  ; 17 SCREEN 6 BDRCLR $0E
                dw      $2000, $0400, $0403, $0404
                db      0, $01, $01, $00, $3A, $C5, $F9, 0  ; 18 SCREEN 1 T32COL $2100
                dw      $2100, $0400, $0420, $0424
                db      0, $01, $01, $00, $3A, $C5, $F9, 0  ; 19 SCREEN 1 T32COL $3FF0
                dw      $3FF0, $0000, $07FE, $0800
                db      0, $05, $09, $00, $3A, $C5, $F9, 0  ; 20 SCRMOD 9 in SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      0, $08, $0A, $00, $3A, $C5, $F9, 0  ; 21 SCRMOD 10 in SCREEN 8
                dw      $2000, $0400, $0403, $0404
                db      0, $08, $0C, $00, $3A, $C5, $F9, 0  ; 22 SCRMOD 12 in SCREEN 8
                dw      $2000, $0400, $0403, $0404
                db      0, $05, $80, $00, $3A, $C5, $F9, 0  ; 23 SCRMOD $80 in SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      0, $05, $81, $00, $3A, $C5, $F9, 0  ; 24 SCRMOD $81 in SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      0, $05, $FF, $00, $3A, $C5, $F9, 0  ; 25 SCRMOD $FF in SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      0, $00, $00, $00, $FF, $FF, $FF, 0  ; 26 SCREEN 0 $FF $FF $FF
                dw      $2000, $0400, $0403, $0404
                db      1, $00, $00, $00, $3A, $C5, $F9, 0  ; 27 main SCREEN 0
                dw      $2000, $0400, $0403, $0404
                db      1, $01, $01, $00, $3A, $C5, $F9, 0  ; 28 main SCREEN 1
                dw      $2000, $0400, $0403, $0404
                db      1, $02, $02, $00, $3A, $C5, $F9, 0  ; 29 main SCREEN 2
                dw      $2000, $0400, $0403, $0404
                db      1, $03, $03, $00, $3A, $C5, $F9, 0  ; 30 main SCREEN 3
                dw      $2000, $0400, $0403, $0404
                db      1, $04, $04, $00, $3A, $C5, $F9, 0  ; 31 main SCREEN 4
                dw      $2000, $0400, $0403, $0404
                db      1, $05, $05, $00, $3A, $C5, $F9, 0  ; 32 main SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      1, $06, $06, $00, $3A, $C5, $F9, 0  ; 33 main SCREEN 6
                dw      $2000, $0400, $0403, $0404
                db      1, $07, $07, $00, $3A, $C5, $F9, 0  ; 34 main SCREEN 7
                dw      $2000, $0400, $0403, $0404
                db      1, $08, $08, $00, $3A, $C5, $F9, 0  ; 35 main SCREEN 8
                dw      $2000, $0400, $0403, $0404
                db      1, $80, $00, $00, $3A, $C5, $F9, 0  ; 36 main SCREEN 0, 80 columns
                dw      $2000, $0400, $0403, $0404
                db      1, $00, $00, $00, $3A, $C5, $F9, 1  ; 37 main SCREEN 0 EI
                dw      $2000, $0400, $0403, $0404
                db      1, $05, $05, $00, $3A, $C5, $F9, 1  ; 38 main SCREEN 5 EI
                dw      $2000, $0400, $0403, $0404
                db      1, $00, $00, $05, $3A, $C5, $F9, 0  ; 39 main SCREEN 0, A 5
                dw      $2000, $0400, $0403, $0404
                db      1, $05, $05, $00, $3A, $C5, $F9, 0  ; 40 main SCREEN 5, A 0
                dw      $2000, $0400, $0403, $0404
                db      1, $05, $05, $08, $3A, $C5, $F9, 0  ; 41 main SCREEN 5, A 8
                dw      $2000, $0400, $0403, $0404
                db      1, $08, $08, $01, $3A, $C5, $F9, 0  ; 42 main SCREEN 8, A 1
                dw      $2000, $0400, $0403, $0404
                db      1, $06, $06, $00, $3A, $C5, $01, 0  ; 43 main SCREEN 6 BDRCLR 1
                dw      $2000, $0400, $0403, $0404
                db      1, $06, $06, $00, $3A, $C5, $0E, 0  ; 44 main SCREEN 6 BDRCLR $0E
                dw      $2000, $0400, $0403, $0404
                db      1, $01, $01, $00, $3A, $C5, $F9, 0  ; 45 main SCREEN 1 T32COL $2100
                dw      $2100, $0400, $0420, $0424
                db      1, $01, $01, $00, $3A, $C5, $F9, 0  ; 46 main SCREEN 1 T32COL $3FF0
                dw      $3FF0, $0000, $07FE, $0800
                db      1, $05, $09, $00, $3A, $C5, $F9, 0  ; 47 main SCRMOD 9 in SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      1, $08, $0A, $00, $3A, $C5, $F9, 0  ; 48 main SCRMOD 10 in SCREEN 8
                dw      $2000, $0400, $0403, $0404
                db      1, $08, $0C, $00, $3A, $C5, $F9, 0  ; 49 main SCRMOD 12 in SCREEN 8
                dw      $2000, $0400, $0403, $0404
                db      1, $05, $80, $00, $3A, $C5, $F9, 0  ; 50 main SCRMOD $80 in SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      1, $05, $81, $00, $3A, $C5, $F9, 0  ; 51 main SCRMOD $81 in SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      1, $05, $FF, $00, $3A, $C5, $F9, 0  ; 52 main SCRMOD $FF in SCREEN 5
                dw      $2000, $0400, $0403, $0404
                db      1, $00, $00, $00, $FF, $FF, $FF, 0  ; 53 main SCREEN 0 $FF $FF $FF
                dw      $2000, $0400, $0403, $0404
                db      $FF

                ds      $8000 - $, $FF
