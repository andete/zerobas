; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBPAG -- docs/msx2/sub/SETPAG.md: the sub-ROM's SETPAG ($013D) through EXTROM in every mode: each display page,
; SCRMOD against the VDP's mode, the registers' copies, the table cells.
; Each case (the table `cases`: CHGMOD's mode (bit 7: 80 columns), DPPAGE, ACPAGE, SCRMOD at the call ($FF: as is), the
; copies $F3DF-$F3E6 and $FFEA (R#11) preset (flag, value), 1: interrupts on at entry, two word cells to change after
; CHGMOD (address, value; address 0: none)): CHGMOD, the copies of R#9-R#23 and R#25-R#27 0, R#3's $5A, R#14 := 5, R#17 := $AA, the call with F $D7.
; The presets keep bits 4 and 5 clear: R#0 bit 4 would start line interrupts, which the BIOS never acknowledges.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 64-byte record from +2:
;   +0 the case, +1 A, +2 F, +3 changed: bit 0 BC, 1 DE, 2 HL, 3 IY, +4 IFF2 (read twice), +5 DPPAGE, +6 ACPAGE,
;   +7 SCRMOD, +8 R#0-R#23 (the debugger), +32 the copies of R#0-R#7, +40 those of R#8-R#23, +56 R#24-R#27,
;   +60 the four cells $FFFA-$FFFD.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubpag.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; read by the debugger.
;
; @cap C000
; @caplen 28E0
; @vdpfull E8F0 E900
; @timeout 120

CHGMOD  equ     $005F
EXTROM  equ     $015F
LINL40  equ     $F3AE
TABLES  equ     $F3B3                   ; TXTNAM to MLTPAT: 40 bytes
RG0SAV  equ     $F3DF
DPPAGE  equ     $FAF5
ACPAGE  equ     $FAF6
SCRMOD  equ     $FCAF
RG8SAV  equ     $FFE7
DONE    equ     $C000
CAP     equ     $C001
SNAPB   equ     $E940
TSAVE   equ     $EA00
RSAVE   equ     $EA40
SNAPFN  equ     $E8F0
SNAPP   equ     $E900
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
rAF     equ     $E90A
rKEEP   equ     $E90C
rIFF    equ     $E90D
cur     equ     $E920                   ; the case: 15 bytes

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
                ld      (SNAPFN), a
                ld      hl, TABLES
                ld      de, TSAVE
                ld      bc, 40
                ldir
                ld      hl, RSAVE               ; R#8 $08, the other copies 0
                ld      (hl), $08
                ld      de, RSAVE+1
                inc     hl
                ld      (hl), 0
                inc     de
                ld      bc, 22
                ldir
                ld      hl, $0800
                ld      (TSAVE+2), hl           ; TXTCOL
                ld      hl, RSAVE
                ld      de, RG8SAV
                ld      bc, 24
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
                ld      bc, 15
                ldir
                ld      (tp), hl
                ld      hl, TSAVE
                ld      de, TABLES
                ld      bc, 40
                ldir
                ld      a, (cur)
                rlca
                ld      a, 40
                jr      nc, c_width
                add     a, a
c_width:
                ld      (LINL40), a
                ld      a, (cur)
                and     $0F
                call    CHGMOD
                di
                xor     a                       ; R#9 := 0, 50 and 60 Hz machines alike
                ld      (RG8SAV+1), a
                ld      c, $89
                call    vreg
                ld      a, $5A                  ; R#3: not what CHGMOD leaves
                ld      (RG0SAV+3), a
                ld      hl, (cur+1)
                ld      (DPPAGE), hl            ; DPPAGE, ACPAGE
                ld      a, (cur+3)
                cp      $FF
                jr      nz, c_scr
                ld      a, (cur+4)              ; $FF as a value: flag bit 1
                bit     1, a
                jr      z, c_noscr
                ld      a, $FF
c_scr:
                ld      (SCRMOD), a
c_noscr:
                ld      a, (cur+4)
                rrca
                jr      nc, c_nocopy
                ld      a, (cur+5)
                ld      hl, RG0SAV
                ld      b, 8
c_cp:
                ld      (hl), a
                inc     hl
                djnz    c_cp
                ld      (RG8SAV+3), a
c_nocopy:
                ld      hl, (cur+7)
                ld      de, (cur+9)
                call    poke
                ld      hl, (cur+11)
                ld      de, (cur+13)
                call    poke
                ld      a, 5
                ld      c, $8E
                call    vreg
                ld      a, $AA
                ld      c, $91
                call    vreg
                ld      hl, $B7D7               ; A, F
                push    hl
                pop     af
                ex      af, af'
                ld      a, (cur+6)
                or      a
                jr      z, c_go
                ei
c_go:
                ex      af, af'
                ld      bc, $B1C2
                ld      de, $D1E2
                ld      hl, $4A5B
                ld      ix, $013D
                ld      iy, $9786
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
                ex      (sp), hl
                ld      (rAF), hl
                pop     hl
                xor     a
                ld      (rKEEP), a
                push    iy
                push    hl
                push    de
                push    bc
                pop     de
                ld      hl, $B1C2
                ld      a, 1
                call    keep
                pop     de
                ld      hl, $D1E2
                ld      a, 2
                call    keep
                pop     de
                ld      hl, $4A5B
                ld      a, 4
                call    keep
                pop     de
                ld      hl, $9786
                ld      a, 8
                call    keep
                ld      hl, SNAPB
                ld      (SNAPP), hl
                call    SNAPFN
                ld      de, (ptr)
                ld      a, (cidx)
                ld      (de), a
                inc     de
                ld      a, (rAF+1)
                ld      (de), a
                inc     de
                ld      a, (rAF)
                ld      (de), a
                inc     de
                ld      a, (rKEEP)
                ld      (de), a
                inc     de
                ld      a, (rIFF)
                ld      (de), a
                inc     de
                ld      hl, DPPAGE
                ldi
                ldi
                ld      a, (SCRMOD)
                ld      (de), a
                inc     de
                ld      hl, SNAPB
                ld      bc, 24
                ldir
                ld      hl, RG0SAV
                ld      bc, 8
                ldir
                ld      hl, RG8SAV
                ld      bc, 16
                ldir
                ld      hl, SNAPB+24
                ld      bc, 4
                ldir
                ld      hl, RG8SAV+19
                ld      bc, 4
                ldir
                ld      (ptr), de
                ld      a, (cur)                ; a SCRMOD the next CHGMOD knows
                and     $0F
                ld      (SCRMOD), a
                ld      hl, RSAVE               ; the copies as they were at the start
                ld      de, RG8SAV
                ld      bc, 24
                ldir
                xor     a
                ld      (ACPAGE), a
                ld      (DPPAGE), a
                ld      hl, cidx
                inc     (hl)
                ld      a, (hl)
                ld      (CAP+1), a
                jp      c_next
finish:
                ld      hl, TSAVE
                ld      de, TABLES
                ld      bc, 40
                ldir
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

; the word at HL := DE, unless HL is 0
poke:
                ld      a, h
                or      l
                ret     z
                ld      (hl), e
                inc     hl
                ld      (hl), d
                ret

; sets the bits A in rKEEP if DE is not HL
keep:
                or      a
                sbc     hl, de
                ret     z
                ld      hl, rKEEP
                or      (hl)
                ld      (hl), a
                ret

; VDP register C - $80 := A
vreg:
                out     ($99), a
                ld      a, c
                out     ($99), a
                ret

cases:
                db      $00, $00, 0, $FF, 0, $00, 0  ; 0 SCREEN 0 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $00, $01, 0, $FF, 0, $00, 0  ; 1 SCREEN 0 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $00, $02, 0, $FF, 0, $00, 0  ; 2 SCREEN 0 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $00, $03, 0, $FF, 0, $00, 0  ; 3 SCREEN 0 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $01, $00, 0, $FF, 0, $00, 0  ; 4 SCREEN 1 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $01, $01, 0, $FF, 0, $00, 0  ; 5 SCREEN 1 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $01, $02, 0, $FF, 0, $00, 0  ; 6 SCREEN 1 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $01, $03, 0, $FF, 0, $00, 0  ; 7 SCREEN 1 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $02, $00, 0, $FF, 0, $00, 0  ; 8 SCREEN 2 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $02, $01, 0, $FF, 0, $00, 0  ; 9 SCREEN 2 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $02, $02, 0, $FF, 0, $00, 0  ; 10 SCREEN 2 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $02, $03, 0, $FF, 0, $00, 0  ; 11 SCREEN 2 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $03, $00, 0, $FF, 0, $00, 0  ; 12 SCREEN 3 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $03, $01, 0, $FF, 0, $00, 0  ; 13 SCREEN 3 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $03, $02, 0, $FF, 0, $00, 0  ; 14 SCREEN 3 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $03, $03, 0, $FF, 0, $00, 0  ; 15 SCREEN 3 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $04, $00, 0, $FF, 0, $00, 0  ; 16 SCREEN 4 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $04, $01, 0, $FF, 0, $00, 0  ; 17 SCREEN 4 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $04, $02, 0, $FF, 0, $00, 0  ; 18 SCREEN 4 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $04, $03, 0, $FF, 0, $00, 0  ; 19 SCREEN 4 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $05, $00, 0, $FF, 0, $00, 0  ; 20 SCREEN 5 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $05, $01, 0, $FF, 0, $00, 0  ; 21 SCREEN 5 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $05, $02, 0, $FF, 0, $00, 0  ; 22 SCREEN 5 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $05, $03, 0, $FF, 0, $00, 0  ; 23 SCREEN 5 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $06, $00, 0, $FF, 0, $00, 0  ; 24 SCREEN 6 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $06, $01, 0, $FF, 0, $00, 0  ; 25 SCREEN 6 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $06, $02, 0, $FF, 0, $00, 0  ; 26 SCREEN 6 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $06, $03, 0, $FF, 0, $00, 0  ; 27 SCREEN 6 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $07, $00, 0, $FF, 0, $00, 0  ; 28 SCREEN 7 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $07, $01, 0, $FF, 0, $00, 0  ; 29 SCREEN 7 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $07, $02, 0, $FF, 0, $00, 0  ; 30 SCREEN 7 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $07, $03, 0, $FF, 0, $00, 0  ; 31 SCREEN 7 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $08, $00, 0, $FF, 0, $00, 0  ; 32 SCREEN 8 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $08, $01, 0, $FF, 0, $00, 0  ; 33 SCREEN 8 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $08, $02, 0, $FF, 0, $00, 0  ; 34 SCREEN 8 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $08, $03, 0, $FF, 0, $00, 0  ; 35 SCREEN 8 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $80, $00, 0, $FF, 0, $00, 0  ; 36 SCREEN 0 80 DPPAGE 0
                dw      $0000, $0000, $0000, $0000
                db      $80, $01, 0, $FF, 0, $00, 0  ; 37 SCREEN 0 80 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $80, $02, 0, $FF, 0, $00, 0  ; 38 SCREEN 0 80 DPPAGE 2
                dw      $0000, $0000, $0000, $0000
                db      $80, $03, 0, $FF, 0, $00, 0  ; 39 SCREEN 0 80 DPPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $05, $04, 0, $FF, 0, $00, 0  ; 40 SCREEN 5 DPPAGE $04
                dw      $0000, $0000, $0000, $0000
                db      $05, $07, 0, $FF, 0, $00, 0  ; 41 SCREEN 5 DPPAGE $07
                dw      $0000, $0000, $0000, $0000
                db      $05, $80, 0, $FF, 0, $00, 0  ; 42 SCREEN 5 DPPAGE $80
                dw      $0000, $0000, $0000, $0000
                db      $05, $FF, 0, $FF, 0, $00, 0  ; 43 SCREEN 5 DPPAGE $FF
                dw      $0000, $0000, $0000, $0000
                db      $07, $02, 0, $FF, 0, $00, 0  ; 44 SCREEN 7 DPPAGE $02
                dw      $0000, $0000, $0000, $0000
                db      $07, $04, 0, $FF, 0, $00, 0  ; 45 SCREEN 7 DPPAGE $04
                dw      $0000, $0000, $0000, $0000
                db      $05, $00, 1, $FF, 0, $00, 0  ; 46 SCREEN 5 DPPAGE 0 ACPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $05, $02, 3, $FF, 0, $00, 0  ; 47 SCREEN 5 DPPAGE 2 ACPAGE 3
                dw      $0000, $0000, $0000, $0000
                db      $08, $00, 1, $FF, 0, $00, 0  ; 48 SCREEN 8 DPPAGE 0 ACPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $00, $01, 0, $FF, 1, $00, 0  ; 49 SCREEN 0 DPPAGE 1 copies $00
                dw      $0000, $0000, $0000, $0000
                db      $00, $01, 0, $FF, 1, $CF, 0  ; 50 SCREEN 0 DPPAGE 1 copies $CF
                dw      $0000, $0000, $0000, $0000
                db      $01, $01, 0, $FF, 1, $00, 0  ; 51 SCREEN 1 DPPAGE 1 copies $00
                dw      $0000, $0000, $0000, $0000
                db      $01, $01, 0, $FF, 1, $CF, 0  ; 52 SCREEN 1 DPPAGE 1 copies $CF
                dw      $0000, $0000, $0000, $0000
                db      $02, $01, 0, $FF, 1, $00, 0  ; 53 SCREEN 2 DPPAGE 1 copies $00
                dw      $0000, $0000, $0000, $0000
                db      $02, $01, 0, $FF, 1, $CF, 0  ; 54 SCREEN 2 DPPAGE 1 copies $CF
                dw      $0000, $0000, $0000, $0000
                db      $03, $01, 0, $FF, 1, $00, 0  ; 55 SCREEN 3 DPPAGE 1 copies $00
                dw      $0000, $0000, $0000, $0000
                db      $03, $01, 0, $FF, 1, $CF, 0  ; 56 SCREEN 3 DPPAGE 1 copies $CF
                dw      $0000, $0000, $0000, $0000
                db      $05, $01, 0, $FF, 1, $00, 0  ; 57 SCREEN 5 DPPAGE 1 copies $00
                dw      $0000, $0000, $0000, $0000
                db      $05, $01, 0, $FF, 1, $CF, 0  ; 58 SCREEN 5 DPPAGE 1 copies $CF
                dw      $0000, $0000, $0000, $0000
                db      $08, $01, 0, $FF, 1, $00, 0  ; 59 SCREEN 8 DPPAGE 1 copies $00
                dw      $0000, $0000, $0000, $0000
                db      $08, $01, 0, $FF, 1, $CF, 0  ; 60 SCREEN 8 DPPAGE 1 copies $CF
                dw      $0000, $0000, $0000, $0000
                db      $05, $01, 0, $07, 0, $00, 0  ; 61 SCRMOD $07 in SCREEN 5 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $07, $01, 0, $05, 0, $00, 0  ; 62 SCRMOD $05 in SCREEN 7 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $05, $01, 0, $00, 0, $00, 0  ; 63 SCRMOD $00 in SCREEN 5 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $00, $01, 0, $05, 0, $00, 0  ; 64 SCRMOD $05 in SCREEN 0 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $05, $01, 0, $01, 0, $00, 0  ; 65 SCRMOD $01 in SCREEN 5 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $05, $01, 0, $02, 0, $00, 0  ; 66 SCRMOD $02 in SCREEN 5 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $05, $01, 0, $04, 0, $00, 0  ; 67 SCRMOD $04 in SCREEN 5 DPPAGE 1
                dw      $0000, $0000, $0000, $0000
                db      $00, $01, 0, $FF, 0, $00, 0  ; 68 SCREEN 0 DPPAGE 1, NAMBAS=$2400 CGPBAS=$1800
                dw      $F922, $2400, $F924, $1800
                db      $00, $01, 0, $FF, 0, $00, 0  ; 69 SCREEN 0 DPPAGE 1, PATBAS=$3000 ATRBAS=$2A80
                dw      $F926, $3000, $F928, $2A80
                db      $00, $00, 0, $FF, 0, $00, 0  ; 70 SCREEN 0 DPPAGE 0, PATBAS=$B800 ATRBAS=$DE80
                dw      $F926, $B800, $F928, $DE80
                db      $01, $01, 0, $FF, 0, $00, 0  ; 71 SCREEN 1 DPPAGE 1, NAMBAS=$2400 CGPBAS=$1800
                dw      $F922, $2400, $F924, $1800
                db      $01, $01, 0, $FF, 0, $00, 0  ; 72 SCREEN 1 DPPAGE 1, PATBAS=$3000 ATRBAS=$2A80
                dw      $F926, $3000, $F928, $2A80
                db      $01, $00, 0, $FF, 0, $00, 0  ; 73 SCREEN 1 DPPAGE 0, PATBAS=$B800 ATRBAS=$DE80
                dw      $F926, $B800, $F928, $DE80
                db      $02, $01, 0, $FF, 0, $00, 0  ; 74 SCREEN 2 DPPAGE 1, NAMBAS=$2400 CGPBAS=$1800
                dw      $F922, $2400, $F924, $1800
                db      $02, $01, 0, $FF, 0, $00, 0  ; 75 SCREEN 2 DPPAGE 1, PATBAS=$3000 ATRBAS=$2A80
                dw      $F926, $3000, $F928, $2A80
                db      $02, $00, 0, $FF, 0, $00, 0  ; 76 SCREEN 2 DPPAGE 0, PATBAS=$B800 ATRBAS=$DE80
                dw      $F926, $B800, $F928, $DE80
                db      $03, $01, 0, $FF, 0, $00, 0  ; 77 SCREEN 3 DPPAGE 1, NAMBAS=$2400 CGPBAS=$1800
                dw      $F922, $2400, $F924, $1800
                db      $03, $01, 0, $FF, 0, $00, 0  ; 78 SCREEN 3 DPPAGE 1, PATBAS=$3000 ATRBAS=$2A80
                dw      $F926, $3000, $F928, $2A80
                db      $03, $00, 0, $FF, 0, $00, 0  ; 79 SCREEN 3 DPPAGE 0, PATBAS=$B800 ATRBAS=$DE80
                dw      $F926, $B800, $F928, $DE80
                db      $05, $01, 0, $FF, 0, $00, 0  ; 80 SCREEN 5 DPPAGE 1, NAMBAS=$2400 CGPBAS=$1800
                dw      $F922, $2400, $F924, $1800
                db      $05, $01, 0, $FF, 0, $00, 0  ; 81 SCREEN 5 DPPAGE 1, PATBAS=$3000 ATRBAS=$2A80
                dw      $F926, $3000, $F928, $2A80
                db      $05, $00, 0, $FF, 0, $00, 0  ; 82 SCREEN 5 DPPAGE 0, PATBAS=$B800 ATRBAS=$DE80
                dw      $F926, $B800, $F928, $DE80
                db      $07, $01, 0, $FF, 0, $00, 0  ; 83 SCREEN 7 DPPAGE 1, NAMBAS=$2400 CGPBAS=$1800
                dw      $F922, $2400, $F924, $1800
                db      $07, $01, 0, $FF, 0, $00, 0  ; 84 SCREEN 7 DPPAGE 1, PATBAS=$3000 ATRBAS=$2A80
                dw      $F926, $3000, $F928, $2A80
                db      $07, $00, 0, $FF, 0, $00, 0  ; 85 SCREEN 7 DPPAGE 0, PATBAS=$B800 ATRBAS=$DE80
                dw      $F926, $B800, $F928, $DE80
                db      $00, $00, 0, $FF, 0, $00, 0  ; 86 SCREEN 0 DPPAGE 0, TXTNAM=$2400 TXTCGP=$1800
                dw      $F3B3, $2400, $F3B7, $1800
                db      $00, $00, 0, $FF, 0, $00, 0  ; 87 SCREEN 0 DPPAGE 0, TXTATR=$2A80 TXTPAT=$3000
                dw      $F3B9, $2A80, $F3BB, $3000
                db      $00, $00, 0, $FF, 0, $00, 0  ; 88 SCREEN 0 DPPAGE 0, TXTCOL=$2AC0
                dw      $F3B5, $2AC0, $0000, $0000
                db      $01, $00, 0, $FF, 0, $00, 0  ; 89 SCREEN 1 DPPAGE 0, T32NAM=$2400 T32CGP=$1800
                dw      $F3BD, $2400, $F3C1, $1800
                db      $01, $00, 0, $FF, 0, $00, 0  ; 90 SCREEN 1 DPPAGE 0, T32ATR=$2A80 T32PAT=$3000
                dw      $F3C3, $2A80, $F3C5, $3000
                db      $01, $00, 0, $FF, 0, $00, 0  ; 91 SCREEN 1 DPPAGE 0, T32COL=$2AC0
                dw      $F3BF, $2AC0, $0000, $0000
                db      $02, $00, 0, $FF, 0, $00, 0  ; 92 SCREEN 2 DPPAGE 0, GRPNAM=$2400 GRPCGP=$2000
                dw      $F3C7, $2400, $F3CB, $2000
                db      $02, $00, 0, $FF, 0, $00, 0  ; 93 SCREEN 2 DPPAGE 0, GRPATR=$2A80 GRPPAT=$3000
                dw      $F3CD, $2A80, $F3CF, $3000
                db      $02, $00, 0, $FF, 0, $00, 0  ; 94 SCREEN 2 DPPAGE 0, GRPCOL=$0000
                dw      $F3C9, $0000, $0000, $0000
                db      $05, $00, 0, $FF, 0, $00, 0  ; 95 SCREEN 5 DPPAGE 0, GRPNAM=$2400 GRPCGP=$2000
                dw      $F3C7, $2400, $F3CB, $2000
                db      $05, $00, 0, $FF, 0, $00, 0  ; 96 SCREEN 5 DPPAGE 0, GRPATR=$2A80 GRPPAT=$3000
                dw      $F3CD, $2A80, $F3CF, $3000
                db      $05, $00, 0, $FF, 0, $00, 0  ; 97 SCREEN 5 DPPAGE 0, GRPCOL=$0000
                dw      $F3C9, $0000, $0000, $0000
                db      $03, $00, 0, $FF, 0, $00, 0  ; 98 SCREEN 3 DPPAGE 0, MLTNAM=$2400 MLTCGP=$1800
                dw      $F3D1, $2400, $F3D5, $1800
                db      $03, $00, 0, $FF, 0, $00, 0  ; 99 SCREEN 3 DPPAGE 0, MLTATR=$2A80 MLTPAT=$3000
                dw      $F3D7, $2A80, $F3D9, $3000
                db      $03, $00, 0, $FF, 0, $00, 0  ; 100 SCREEN 3 DPPAGE 0, MLTCOL=$2AC0
                dw      $F3D3, $2AC0, $0000, $0000
                db      $00, $00, 0, $FF, 0, $00, 1  ; 101 SCREEN 0 DPPAGE 0, EI
                dw      $0000, $0000, $0000, $0000
                db      $05, $01, 0, $FF, 0, $00, 1  ; 102 SCREEN 5 DPPAGE 1, EI
                dw      $0000, $0000, $0000, $0000
                db      $00, $04, 0, $FF, 0, $00, 0  ; 103 SCREEN 0 DPPAGE $04
                dw      $0000, $0000, $0000, $0000
                db      $00, $07, 0, $FF, 0, $00, 0  ; 104 SCREEN 0 DPPAGE $07
                dw      $0000, $0000, $0000, $0000
                db      $00, $80, 0, $FF, 0, $00, 0  ; 105 SCREEN 0 DPPAGE $80
                dw      $0000, $0000, $0000, $0000
                db      $00, $FF, 0, $FF, 0, $00, 0  ; 106 SCREEN 0 DPPAGE $FF
                dw      $0000, $0000, $0000, $0000
                db      $80, $04, 0, $FF, 0, $00, 0  ; 107 SCREEN 0 80 DPPAGE $04
                dw      $0000, $0000, $0000, $0000
                db      $80, $07, 0, $FF, 0, $00, 0  ; 108 SCREEN 0 80 DPPAGE $07
                dw      $0000, $0000, $0000, $0000
                db      $80, $80, 0, $FF, 0, $00, 0  ; 109 SCREEN 0 80 DPPAGE $80
                dw      $0000, $0000, $0000, $0000
                db      $80, $FF, 0, $FF, 0, $00, 0  ; 110 SCREEN 0 80 DPPAGE $FF
                dw      $0000, $0000, $0000, $0000
                db      $01, $04, 0, $FF, 0, $00, 0  ; 111 SCREEN 1 DPPAGE $04
                dw      $0000, $0000, $0000, $0000
                db      $01, $07, 0, $FF, 0, $00, 0  ; 112 SCREEN 1 DPPAGE $07
                dw      $0000, $0000, $0000, $0000
                db      $01, $80, 0, $FF, 0, $00, 0  ; 113 SCREEN 1 DPPAGE $80
                dw      $0000, $0000, $0000, $0000
                db      $01, $FF, 0, $FF, 0, $00, 0  ; 114 SCREEN 1 DPPAGE $FF
                dw      $0000, $0000, $0000, $0000
                db      $02, $04, 0, $FF, 0, $00, 0  ; 115 SCREEN 2 DPPAGE $04
                dw      $0000, $0000, $0000, $0000
                db      $02, $07, 0, $FF, 0, $00, 0  ; 116 SCREEN 2 DPPAGE $07
                dw      $0000, $0000, $0000, $0000
                db      $02, $80, 0, $FF, 0, $00, 0  ; 117 SCREEN 2 DPPAGE $80
                dw      $0000, $0000, $0000, $0000
                db      $02, $FF, 0, $FF, 0, $00, 0  ; 118 SCREEN 2 DPPAGE $FF
                dw      $0000, $0000, $0000, $0000
                db      $03, $FF, 0, $FF, 0, $00, 0  ; 119 SCREEN 3 DPPAGE $FF
                dw      $0000, $0000, $0000, $0000
                db      $04, $04, 0, $FF, 0, $00, 0  ; 120 SCREEN 4 DPPAGE $04
                dw      $0000, $0000, $0000, $0000
                db      $04, $07, 0, $FF, 0, $00, 0  ; 121 SCREEN 4 DPPAGE $07
                dw      $0000, $0000, $0000, $0000
                db      $04, $80, 0, $FF, 0, $00, 0  ; 122 SCREEN 4 DPPAGE $80
                dw      $0000, $0000, $0000, $0000
                db      $04, $FF, 0, $FF, 0, $00, 0  ; 123 SCREEN 4 DPPAGE $FF
                dw      $0000, $0000, $0000, $0000
                db      $04, $00, 0, $FF, 0, $00, 0  ; 124 SCREEN 4 DPPAGE 0, ATRBAS=$2880
                dw      $F928, $2880, $0000, $0000
                db      $04, $01, 0, $FF, 0, $00, 0  ; 125 SCREEN 4 DPPAGE 1, ATRBAS=$DC00 PATBAS=$F800
                dw      $F928, $DC00, $F926, $F800
                db      $05, $00, 0, $FF, 0, $00, 0  ; 126 SCREEN 5 DPPAGE 0, ATRBAS=$2880
                dw      $F928, $2880, $0000, $0000
                db      $05, $01, 0, $FF, 0, $00, 0  ; 127 SCREEN 5 DPPAGE 1, ATRBAS=$DC00 PATBAS=$F800
                dw      $F928, $DC00, $F926, $F800
                db      $08, $00, 0, $FF, 0, $00, 0  ; 128 SCREEN 8 DPPAGE 0, ATRBAS=$2880
                dw      $F928, $2880, $0000, $0000
                db      $08, $01, 0, $FF, 0, $00, 0  ; 129 SCREEN 8 DPPAGE 1, ATRBAS=$DC00 PATBAS=$F800
                dw      $F928, $DC00, $F926, $F800
                db      $00, $01, 0, $FF, 0, $00, 0  ; 130 SCREEN 0 DPPAGE 1, TXTNAM=$1400 TXTCGP=$1800
                dw      $F3B3, $1400, $F3B7, $1800
                db      $00, $01, 0, $FF, 0, $00, 0  ; 131 SCREEN 0 DPPAGE 1, TXTNAM=$FC00 TXTCGP=$F800
                dw      $F3B3, $FC00, $F3B7, $F800
                db      $80, $00, 0, $FF, 0, $00, 0  ; 132 SCREEN 0 80 DPPAGE 0, TXTNAM=$3400 TXTCGP=$7800
                dw      $F3B3, $3400, $F3B7, $7800
                db      $80, $00, 0, $FF, 0, $00, 0  ; 133 SCREEN 0 80 DPPAGE 0, TXTCOL=$F2C0
                dw      $F3B5, $F2C0, $0000, $0000
                db      $80, $01, 0, $FF, 0, $00, 0  ; 134 SCREEN 0 80 DPPAGE 1, TXTNAM=$3400 TXTCGP=$7800
                dw      $F3B3, $3400, $F3B7, $7800
                db      $80, $01, 0, $FF, 0, $00, 0  ; 135 SCREEN 0 80 DPPAGE 1, TXTCOL=$F2C0
                dw      $F3B5, $F2C0, $0000, $0000
                db      $01, $01, 0, $FF, 0, $00, 0  ; 136 SCREEN 1 DPPAGE 1, T32NAM=$5400 T32CGP=$7800
                dw      $F3BD, $5400, $F3C1, $7800
                db      $01, $01, 0, $FF, 0, $00, 0  ; 137 SCREEN 1 DPPAGE 1, T32ATR=$DE80 T32PAT=$F800
                dw      $F3C3, $DE80, $F3C5, $F800
                db      $01, $01, 0, $FF, 0, $00, 0  ; 138 SCREEN 1 DPPAGE 1, T32COL=$F2C0
                dw      $F3BF, $F2C0, $0000, $0000
                db      $02, $01, 0, $FF, 0, $00, 0  ; 139 SCREEN 2 DPPAGE 1, GRPNAM=$5400 GRPCGP=$7800
                dw      $F3C7, $5400, $F3CB, $7800
                db      $02, $01, 0, $FF, 0, $00, 0  ; 140 SCREEN 2 DPPAGE 1, GRPATR=$DE80 GRPPAT=$F800
                dw      $F3CD, $DE80, $F3CF, $F800
                db      $02, $01, 0, $FF, 0, $00, 0  ; 141 SCREEN 2 DPPAGE 1, GRPCOL=$F2C0
                dw      $F3C9, $F2C0, $0000, $0000
                db      $03, $01, 0, $FF, 0, $00, 0  ; 142 SCREEN 3 DPPAGE 1, MLTNAM=$5400 MLTCGP=$7800
                dw      $F3D1, $5400, $F3D5, $7800
                db      $03, $01, 0, $FF, 0, $00, 0  ; 143 SCREEN 3 DPPAGE 1, MLTATR=$DE80 MLTPAT=$F800
                dw      $F3D7, $DE80, $F3D9, $F800
                db      $03, $01, 0, $FF, 0, $00, 0  ; 144 SCREEN 3 DPPAGE 1, MLTCOL=$F2C0
                dw      $F3D3, $F2C0, $0000, $0000
                db      $04, $01, 0, $FF, 0, $00, 0  ; 145 SCREEN 4 DPPAGE 1, GRPNAM=$5400 GRPPAT=$F800
                dw      $F3C7, $5400, $F3CF, $F800
                db      $04, $01, 0, $FF, 0, $00, 0  ; 146 SCREEN 4 DPPAGE 1, GRPCGP=$5800 GRPCOL=$42C0
                dw      $F3CB, $5800, $F3C9, $42C0
                db      $00, $01, 0, $FF, 0, $00, 0  ; 147 SCREEN 0 DPPAGE 1, LINL40=80
                dw      $F3AE, $1D50, $0000, $0000
                db      $80, $01, 0, $FF, 0, $00, 0  ; 148 SCREEN 0 80 DPPAGE 1, LINL40=40
                dw      $F3AE, $1D28, $0000, $0000
                db      $80, $01, 0, $FF, 0, $00, 0  ; 149 SCREEN 0 80 DPPAGE 1, CGPBAS=$3000 NAMBAS=$2400
                dw      $F924, $3000, $F922, $2400
                db      $00, $01, 0, $FF, 0, $00, 0  ; 150 SCREEN 0 DPPAGE 1, LINLEN=40
                dw      $F3B0, $1828, $0000, $0000
                db      $00, $01, 0, $FF, 0, $00, 0  ; 151 SCREEN 0 DPPAGE 1, LINLEN=41
                dw      $F3B0, $1829, $0000, $0000
                db      $05, $00, 0, $FF, 0, $00, 0  ; 152 SCREEN 5 DPPAGE 0, copies R#12=$A4 R#13=$31 R#18=$E1 R#19=$77
                dw      $FFEB, $31A4, $FFF1, $77E1
                db      $05, $00, 0, $FF, 0, $00, 0  ; 153 SCREEN 5 DPPAGE 0, copies R#14=$02 R#16=$07 R#17=$05
                dw      $FFED, $0002, $FFEF, $0507
                db      $05, $00, 0, $FF, 0, $00, 0  ; 154 SCREEN 5 DPPAGE 0, copies R#20=$11 R#21=$22 R#22=$33 R#23=$44
                dw      $FFF3, $2211, $FFF5, $4433
                db      $05, $00, 0, $FF, 0, $00, 0  ; 155 SCREEN 5 DPPAGE 0, copies R#8=$2A R#9=$80
                dw      $FFE7, $802A, $0000, $0000
                db      $05, $00, 0, $FF, 0, $00, 0  ; 156 SCREEN 5 DPPAGE 0, copies R#25=$02 R#26=$05 R#27=$03
                dw      $FFFA, $0502, $FFFB, $0305
                db      $01, $01, 0, $FF, 0, $00, 0  ; 157 SCREEN 1 DPPAGE 1, R#9's copy $BE
                dw      $FFE7, $BE08, $0000, $0000
                db      $05, $01, 0, $FF, 0, $00, 0  ; 158 SCREEN 5 DPPAGE 1, R#9's copy $3E
                dw      $FFE7, $3E08, $0000, $0000
                db      $05, $01, 0, $00, 0, $00, 0  ; 159 SCRMOD $00 in SCREEN 5, R#9's copy $80
                dw      $FFE7, $8008, $0000, $0000
                db      $00, $01, 0, $FF, 0, $00, 0  ; 160 SCREEN 0 DPPAGE 1, LINLEN=80
                dw      $F3B0, $1850, $0000, $0000
                db      $80, $01, 0, $FF, 0, $00, 0  ; 161 SCREEN 0 80 DPPAGE 1, LINLEN=40
                dw      $F3B0, $1828, $0000, $0000
                db      $FF

                ds      $8000 - $, $FF
