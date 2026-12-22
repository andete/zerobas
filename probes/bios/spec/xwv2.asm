; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XWV2 -- docs/msx2/sub/WRTVDP.md: WRTVDP through the sub-ROM's entry ($012D, by EXTROM) and the main ROM's ($0047):
; every register 0-46 and numbers above, the RAM copies, R#9 as R#0's companion, what comes back, the interrupt state.
; Each case (the table `cases`: 0 sub / 1 main entry, C, B, R#9's copy before, 1: interrupts on at entry, R#0's copy
; before, AVCSAV before): the copies $F3E0-$F3E6, $FFE7-$FFF6 and $FFFA-$FFFC := $77, $F3DF and $FFE8 := the case's; the call; the VDP and the copies put back as
; CHGMOD 0 left them. The VDP's interrupt (R#1 bit 5) is off all the time.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 28-byte record from +2:
;   +0 the case, +1 A, +2 F, +3 B XOR B before, +4 C XOR C before, +5 changed: bit 0 DE, 1 HL, 2 IX, 3 IY,
;   +6 IFF2 (read twice), +7 the number of bytes written to port $99, +8..13 the first six, +14 register C (C below
;   64, else 0), +15 R#9 (the debugger), +16 the changed bytes in $F380-$FFFE, +17..22 the first two (address, value), +23 AVCSAV,
;   +24 the number of bytes written to port $F7, +25, +26 the first two. F is left 0 for the main ROM's C 0-7, where it
;   varies from machine to machine and case to case.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xwv2.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; read by the debugger.
;
; @cap C000
; @caplen 1800
; @vdpfull E8F0 E900
; @portlog 99 E902 E8F4 E140
; @portlog F7 E914 E8F4 E1C0
; @timeout 120

WRTVDP  equ     $0047
CHGMOD  equ     $005F
EXTROM  equ     $015F
RG0SAV  equ     $F3DF
RG8SAV  equ     $FFE7
RG25SAV equ     $FFFA
DONE    equ     $C000
CAP     equ     $C001
WORK    equ     $F380                   ; the area compared, to $FFFE
WLEN    equ     $FFFF - WORK
WCOPY   equ     $9000
SNAPB   equ     $E000
LOGB    equ     $E100
LOGF    equ     $E180
LOGFP   equ     $E914
AVCSAV  equ     $FAF7
SAVE    equ     $E200                   ; the copies as CHGMOD left them: 8, 16, 3 bytes
SNAPFN  equ     $E8F0
ARMFN   equ     $E8F4
SNAPP   equ     $E900
LOGP    equ     $E902
dptr    equ     $E912
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
rAF     equ     $E90A
rBC     equ     $E90C
rKEEP   equ     $E90E
rIFF    equ     $E90F
LOGN    equ     $E910
LOGFN   equ     $E911
cur     equ     $E918                   ; the case: 7 bytes

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $17FF
                ld      (hl), 0
                ldir
                ld      a, $C9
                ld      (SNAPFN), a
                ld      (ARMFN), a
                ld      hl, 0
                ld      (LOGP), hl
                ld      (LOGFP), hl
                call    ARMFN
                xor     a
                call    CHGMOD
                di
                ld      hl, RG0SAV+1
                res     5, (hl)
                ld      a, (hl)
                ld      c, $81
                call    vreg
                xor     a                       ; R#9 := 0, 50 and 60 Hz machines alike
                ld      (RG8SAV+1), a
                ld      c, $89
                call    vreg
                ld      hl, RG0SAV
                ld      de, SAVE
                ld      bc, 8
                ldir
                ld      hl, RG8SAV
                ld      bc, 16
                ldir
                ld      hl, RG25SAV
                ld      bc, 3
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
                ld      bc, 7
                ldir
                ld      (tp), hl
                ld      hl, RG0SAV
                ld      b, 8
                call    mark
                ld      hl, RG8SAV
                ld      b, 16
                call    mark
                ld      hl, RG25SAV
                ld      b, 3
                call    mark
                ld      a, (cur+3)
                ld      (RG8SAV+1), a
                ld      a, (cur+5)
                ld      (RG0SAV), a
                ld      a, (cur+6)
                ld      (AVCSAV), a
                ld      hl, WORK
                ld      de, WCOPY
                ld      bc, WLEN
                ldir
                ld      hl, LOGB
                ld      de, LOGB+1
                ld      bc, 15
                ld      (hl), 0
                ldir
                ld      hl, 0
                ld      (LOGF), hl
                ld      hl, LOGF
                ld      (LOGFP), hl
                ld      hl, LOGB
                ld      (LOGP), hl
                ld      hl, (cur+1)             ; L = C, H = B
                ld      b, h
                ld      c, l
                ld      de, $D1E2
                ld      hl, $4A5B
                ld      ix, $012D
                ld      iy, $9786
                ld      a, (cur+4)
                rrca
                jr      nc, c_go
                ei
c_go:
                ld      a, (cur)
                rrca
                ld      a, $A7
                jr      c, c_main
                call    EXTROM
                jr      c_back
c_main:
                call    WRTVDP
c_back:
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
                ld      (rBC), bc
                pop     bc
                ld      (rAF), bc
                ld      a, (LOGP)               ; the log is at $E100: the low byte is the count
                ld      (LOGN), a
                ld      a, (LOGFP)
                sub     $80
                ld      (LOGFN), a
                ld      bc, 0
                ld      (LOGP), bc
                ld      (LOGFP), bc
                xor     a
                ld      (rKEEP), a
                push    iy
                push    ix
                push    hl
                ld      hl, $D1E2
                ld      a, 1
                call    keep
                pop     de
                ld      hl, $4A5B
                ld      a, 2
                call    keep
                pop     de
                ld      hl, $012D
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
                ld      a, (cur)                ; the main ROM's C 0-7: F left out
                or      a
                jr      z, c_f
                ld      a, (cur+1)
                cp      8
                ld      a, 0
                jr      c, c_f0
c_f:
                ld      a, (rAF)
c_f0:
                ld      (de), a
                inc     de
                ld      hl, cur+2
                ld      a, (rBC+1)
                xor     (hl)
                ld      (de), a
                inc     de
                dec     hl
                ld      a, (rBC)
                xor     (hl)
                ld      (de), a
                inc     de
                ld      a, (rKEEP)
                ld      (de), a
                inc     de
                ld      a, (rIFF)
                ld      (de), a
                inc     de
                ld      hl, LOGB
                ld      a, (LOGN)
                ld      (de), a
                inc     de
                ld      bc, 6
                ldir
                ld      hl, SNAPB
                ld      a, (cur+1)
                cp      64
                jr      nc, c_noreg
                ld      c, a
                ld      b, 0
                add     hl, bc
                ld      a, (hl)
                jr      c_reg
c_noreg:
                xor     a
c_reg:
                ld      (de), a
                inc     de
                ld      a, (SNAPB+9)
                ld      (de), a
                inc     de
                call    diff
                ld      hl, (ptr)
                ld      bc, 23
                add     hl, bc
                ld      a, (AVCSAV)
                ld      (hl), a
                inc     hl
                ld      a, (LOGFN)
                ld      (hl), a
                inc     hl
                ld      a, (LOGF)
                ld      (hl), a
                inc     hl
                ld      a, (LOGF+1)
                ld      (hl), a
                inc     hl
                inc     hl
                ld      (ptr), hl
                call    putback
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

; sets the bits A in rKEEP if DE is not HL
keep:
                or      a
                sbc     hl, de
                ret     z
                ld      hl, rKEEP
                or      (hl)
                ld      (hl), a
                ret

; B bytes from HL := $77
mark:
                ld      (hl), $77
                inc     hl
                djnz    mark
                ret

; the changed bytes of the work area: the count and the first two to DE
diff:
                ld      (dptr), de
                xor     a
                ld      (de), a
                inc     de
                ld      ix, WCOPY
                ld      hl, WORK
                ld      bc, WLEN
d_lp:
                ld      a, (ix+0)
                cp      (hl)
                jr      z, d_same
                push    hl
                ld      hl, (dptr)
                inc     (hl)
                ld      a, (hl)
                pop     hl
                cp      3
                jr      nc, d_same
                ld      a, l
                ld      (de), a
                inc     de
                ld      a, h
                ld      (de), a
                inc     de
                ld      a, (hl)
                ld      (de), a
                inc     de
d_same:
                inc     ix
                inc     hl
                dec     bc
                ld      a, b
                or      c
                jr      nz, d_lp
                ret

; the work area and the registers as they were
putback:
                ld      hl, WCOPY
                ld      de, WORK
                ld      bc, WLEN
                ldir
                ld      hl, SAVE
                ld      de, RG0SAV
                ld      bc, 8
                ldir
                ld      de, RG8SAV
                ld      bc, 16
                ldir
                ld      de, RG25SAV
                ld      bc, 3
                ldir
                ld      hl, SAVE
                ld      c, $80
p_lo:
                ld      a, (hl)
                call    vreg
                inc     hl
                inc     c
                ld      a, c
                cp      $98
                jr      nz, p_lo
                ld      c, $99                  ; R#25-R#27 := 0 (nothing on a V9938)
p_hi:
                xor     a
                call    vreg
                inc     c
                ld      a, c
                cp      $9C
                jr      nz, p_hi
                xor     a
                ld      c, $8F
                call    vreg
                ret

; VDP register C - $80 := A
vreg:
                out     ($99), a
                ld      a, c
                out     ($99), a
                ret

cases:
                db      0, $00, $0A, $77, 0, $77, $13  ; 0 R#0
                db      0, $01, $5A, $77, 0, $77, $13  ; 1 R#1
                db      0, $02, $5A, $77, 0, $77, $13  ; 2 R#2
                db      0, $03, $5A, $77, 0, $77, $13  ; 3 R#3
                db      0, $04, $5A, $77, 0, $77, $13  ; 4 R#4
                db      0, $05, $5A, $77, 0, $77, $13  ; 5 R#5
                db      0, $06, $5A, $77, 0, $77, $13  ; 6 R#6
                db      0, $07, $5A, $77, 0, $77, $13  ; 7 R#7
                db      0, $08, $5A, $77, 0, $77, $13  ; 8 R#8
                db      0, $09, $5A, $77, 0, $77, $13  ; 9 R#9
                db      0, $0A, $5A, $77, 0, $77, $13  ; 10 R#10
                db      0, $0B, $5A, $77, 0, $77, $13  ; 11 R#11
                db      0, $0C, $5A, $77, 0, $77, $13  ; 12 R#12
                db      0, $0D, $5A, $77, 0, $77, $13  ; 13 R#13
                db      0, $0E, $5A, $77, 0, $77, $13  ; 14 R#14
                db      0, $0F, $5A, $77, 0, $77, $13  ; 15 R#15
                db      0, $10, $5A, $77, 0, $77, $13  ; 16 R#16
                db      0, $11, $5A, $77, 0, $77, $13  ; 17 R#17
                db      0, $12, $5A, $77, 0, $77, $13  ; 18 R#18
                db      0, $13, $5A, $77, 0, $77, $13  ; 19 R#19
                db      0, $14, $5A, $77, 0, $77, $13  ; 20 R#20
                db      0, $15, $5A, $77, 0, $77, $13  ; 21 R#21
                db      0, $16, $5A, $77, 0, $77, $13  ; 22 R#22
                db      0, $17, $5A, $77, 0, $77, $13  ; 23 R#23
                db      0, $18, $5A, $77, 0, $77, $13  ; 24 R#24
                db      0, $19, $5A, $77, 0, $77, $13  ; 25 R#25
                db      0, $1A, $5A, $77, 0, $77, $13  ; 26 R#26
                db      0, $1B, $5A, $77, 0, $77, $13  ; 27 R#27
                db      0, $1C, $5A, $77, 0, $77, $13  ; 28 R#28
                db      0, $1D, $5A, $77, 0, $77, $13  ; 29 R#29
                db      0, $1E, $5A, $77, 0, $77, $13  ; 30 R#30
                db      0, $1F, $5A, $77, 0, $77, $13  ; 31 R#31
                db      0, $20, $5A, $77, 0, $77, $13  ; 32 R#32
                db      0, $21, $5A, $77, 0, $77, $13  ; 33 R#33
                db      0, $22, $5A, $77, 0, $77, $13  ; 34 R#34
                db      0, $23, $5A, $77, 0, $77, $13  ; 35 R#35
                db      0, $24, $5A, $77, 0, $77, $13  ; 36 R#36
                db      0, $25, $5A, $77, 0, $77, $13  ; 37 R#37
                db      0, $26, $5A, $77, 0, $77, $13  ; 38 R#38
                db      0, $27, $5A, $77, 0, $77, $13  ; 39 R#39
                db      0, $28, $5A, $77, 0, $77, $13  ; 40 R#40
                db      0, $29, $5A, $77, 0, $77, $13  ; 41 R#41
                db      0, $2A, $5A, $77, 0, $77, $13  ; 42 R#42
                db      0, $2B, $5A, $77, 0, $77, $13  ; 43 R#43
                db      0, $2C, $5A, $77, 0, $77, $13  ; 44 R#44
                db      0, $2D, $5A, $77, 0, $77, $13  ; 45 R#45
                db      0, $2E, $00, $77, 0, $77, $13  ; 46 R#46
                db      0, $2F, $5A, $77, 0, $77, $13  ; 47 C $2F
                db      0, $3F, $5A, $77, 0, $77, $13  ; 48 C $3F
                db      0, $40, $0A, $77, 0, $77, $13  ; 49 C $40
                db      0, $49, $02, $77, 0, $77, $13  ; 50 C $49
                db      0, $80, $0A, $77, 0, $77, $13  ; 51 C $80
                db      0, $80, $0B, $77, 0, $77, $13  ; 52 C $80
                db      0, $87, $5A, $77, 0, $77, $13  ; 53 C $87
                db      0, $89, $02, $77, 0, $77, $13  ; 54 C $89
                db      0, $A0, $5A, $77, 0, $77, $13  ; 55 C $A0
                db      0, $FF, $5A, $77, 0, $77, $13  ; 56 C $FF
                db      0, $00, $00, $77, 0, $77, $13  ; 57 R#0 := $00, R#9's copy $77
                db      0, $00, $01, $00, 0, $77, $13  ; 58 R#0 := $01, R#9's copy $00
                db      0, $00, $01, $02, 0, $77, $13  ; 59 R#0 := $01, R#9's copy $02
                db      0, $00, $01, $80, 0, $77, $13  ; 60 R#0 := $01, R#9's copy $80
                db      0, $00, $01, $10, 0, $77, $13  ; 61 R#0 := $01, R#9's copy $10
                db      0, $00, $0F, $00, 0, $77, $13  ; 62 R#0 := $0F, R#9's copy $00
                db      0, $00, $0E, $12, 0, $77, $13  ; 63 R#0 := $0E, R#9's copy $12
                db      0, $00, $81, $00, 0, $77, $13  ; 64 R#0 := $81, R#9's copy $00
                db      0, $00, $41, $00, 0, $77, $13  ; 65 R#0 := $41, R#9's copy $00
                db      0, $00, $00, $12, 0, $77, $13  ; 66 R#0 := $00, R#9's copy $12
                db      0, $00, $01, $00, 0, $00, $13  ; 67 R#0 := $01 from $00, R#9's copy $00
                db      0, $00, $01, $02, 0, $00, $13  ; 68 R#0 := $01 from $00, R#9's copy $02
                db      0, $00, $01, $20, 0, $00, $13  ; 69 R#0 := $01 from $00, R#9's copy $20
                db      0, $00, $01, $77, 0, $00, $13  ; 70 R#0 := $01 from $00, R#9's copy $77
                db      0, $00, $01, $FF, 0, $00, $13  ; 71 R#0 := $01 from $00, R#9's copy $FF
                db      0, $00, $00, $77, 0, $00, $13  ; 72 R#0 := $00 from $00, R#9's copy $77
                db      0, $00, $0F, $80, 0, $00, $13  ; 73 R#0 := $0F from $00, R#9's copy $80
                db      0, $00, $0E, $77, 0, $0E, $13  ; 74 R#0 := $0E from $0E, R#9's copy $77
                db      0, $00, $0B, $77, 0, $0E, $13  ; 75 R#0 := $0B from $0E, R#9's copy $77
                db      0, $00, $00, $FF, 0, $01, $13  ; 76 R#0 := $00 from $01, R#9's copy $FF
                db      0, $00, $00, $20, 0, $01, $13  ; 77 R#0 := $00 from $01, R#9's copy $20
                db      0, $00, $00, $00, 0, $01, $13  ; 78 R#0 := $00 from $01, R#9's copy $00
                db      0, $00, $01, $77, 0, $01, $13  ; 79 R#0 := $01 from $01, R#9's copy $77
                db      0, $00, $01, $00, 0, $FE, $13  ; 80 R#0 := $01 from $FE, R#9's copy $00
                db      0, $00, $00, $77, 0, $FE, $13  ; 81 R#0 := $00 from $FE, R#9's copy $77
                db      0, $00, $01, $00, 0, $00, $00  ; 82 R#0 := $01 from $00, AVCSAV $00
                db      0, $00, $01, $00, 0, $00, $FF  ; 83 R#0 := $01 from $00, AVCSAV $FF
                db      0, $00, $01, $00, 0, $00, $6C  ; 84 R#0 := $01 from $00, AVCSAV $6C
                db      0, $00, $00, $00, 0, $01, $00  ; 85 R#0 := $00 from $01, AVCSAV $00
                db      0, $00, $00, $00, 0, $01, $FF  ; 86 R#0 := $00 from $01, AVCSAV $FF
                db      0, $00, $00, $00, 0, $01, $93  ; 87 R#0 := $00 from $01, AVCSAV $93
                db      0, $00, $00, $00, 0, $01, $6C  ; 88 R#0 := $00 from $01, AVCSAV $6C
                db      0, $00, $00, $00, 0, $00, $FF  ; 89 R#0 := $00 from $00, AVCSAV $FF
                db      0, $00, $01, $00, 0, $01, $00  ; 90 R#0 := $01 from $01, AVCSAV $00
                db      0, $00, $0A, $00, 1, $77, $13  ; 91 R#0 := $0A, interrupts on
                db      0, $00, $01, $00, 1, $77, $13  ; 92 R#0 := $01, interrupts on
                db      0, $02, $5A, $00, 1, $77, $13  ; 93 R#2 := $5A, interrupts on
                db      0, $09, $02, $00, 1, $77, $13  ; 94 R#9 := $02, interrupts on
                db      0, $0E, $00, $00, 1, $77, $13  ; 95 R#14 := $00, interrupts on
                db      0, $20, $5A, $00, 1, $77, $13  ; 96 R#32 := $5A, interrupts on
                db      1, $00, $0A, $77, 0, $77, $13  ; 97 main R#0
                db      1, $01, $5A, $77, 0, $77, $13  ; 98 main R#1
                db      1, $02, $5A, $77, 0, $77, $13  ; 99 main R#2
                db      1, $03, $5A, $77, 0, $77, $13  ; 100 main R#3
                db      1, $04, $5A, $77, 0, $77, $13  ; 101 main R#4
                db      1, $05, $5A, $77, 0, $77, $13  ; 102 main R#5
                db      1, $06, $5A, $77, 0, $77, $13  ; 103 main R#6
                db      1, $07, $5A, $77, 0, $77, $13  ; 104 main R#7
                db      1, $08, $5A, $77, 0, $77, $13  ; 105 main R#8
                db      1, $09, $5A, $77, 0, $77, $13  ; 106 main R#9
                db      1, $0A, $5A, $77, 0, $77, $13  ; 107 main R#10
                db      1, $0B, $5A, $77, 0, $77, $13  ; 108 main R#11
                db      1, $0C, $5A, $77, 0, $77, $13  ; 109 main R#12
                db      1, $0D, $5A, $77, 0, $77, $13  ; 110 main R#13
                db      1, $0E, $5A, $77, 0, $77, $13  ; 111 main R#14
                db      1, $0F, $5A, $77, 0, $77, $13  ; 112 main R#15
                db      1, $10, $5A, $77, 0, $77, $13  ; 113 main R#16
                db      1, $11, $5A, $77, 0, $77, $13  ; 114 main R#17
                db      1, $12, $5A, $77, 0, $77, $13  ; 115 main R#18
                db      1, $13, $5A, $77, 0, $77, $13  ; 116 main R#19
                db      1, $14, $5A, $77, 0, $77, $13  ; 117 main R#20
                db      1, $15, $5A, $77, 0, $77, $13  ; 118 main R#21
                db      1, $16, $5A, $77, 0, $77, $13  ; 119 main R#22
                db      1, $17, $5A, $77, 0, $77, $13  ; 120 main R#23
                db      1, $18, $5A, $77, 0, $77, $13  ; 121 main R#24
                db      1, $19, $5A, $77, 0, $77, $13  ; 122 main R#25
                db      1, $1A, $5A, $77, 0, $77, $13  ; 123 main R#26
                db      1, $1B, $5A, $77, 0, $77, $13  ; 124 main R#27
                db      1, $1C, $5A, $77, 0, $77, $13  ; 125 main R#28
                db      1, $1D, $5A, $77, 0, $77, $13  ; 126 main R#29
                db      1, $1E, $5A, $77, 0, $77, $13  ; 127 main R#30
                db      1, $1F, $5A, $77, 0, $77, $13  ; 128 main R#31
                db      1, $20, $5A, $77, 0, $77, $13  ; 129 main R#32
                db      1, $21, $5A, $77, 0, $77, $13  ; 130 main R#33
                db      1, $22, $5A, $77, 0, $77, $13  ; 131 main R#34
                db      1, $23, $5A, $77, 0, $77, $13  ; 132 main R#35
                db      1, $24, $5A, $77, 0, $77, $13  ; 133 main R#36
                db      1, $25, $5A, $77, 0, $77, $13  ; 134 main R#37
                db      1, $26, $5A, $77, 0, $77, $13  ; 135 main R#38
                db      1, $27, $5A, $77, 0, $77, $13  ; 136 main R#39
                db      1, $28, $5A, $77, 0, $77, $13  ; 137 main R#40
                db      1, $29, $5A, $77, 0, $77, $13  ; 138 main R#41
                db      1, $2A, $5A, $77, 0, $77, $13  ; 139 main R#42
                db      1, $2B, $5A, $77, 0, $77, $13  ; 140 main R#43
                db      1, $2C, $5A, $77, 0, $77, $13  ; 141 main R#44
                db      1, $2D, $5A, $77, 0, $77, $13  ; 142 main R#45
                db      1, $2E, $00, $77, 0, $77, $13  ; 143 main R#46
                db      1, $2F, $5A, $77, 0, $77, $13  ; 144 main C $2F
                db      1, $3F, $5A, $77, 0, $77, $13  ; 145 main C $3F
                db      1, $40, $0A, $77, 0, $77, $13  ; 146 main C $40
                db      1, $49, $02, $77, 0, $77, $13  ; 147 main C $49
                db      1, $80, $0A, $77, 0, $77, $13  ; 148 main C $80
                db      1, $80, $0B, $77, 0, $77, $13  ; 149 main C $80
                db      1, $87, $5A, $77, 0, $77, $13  ; 150 main C $87
                db      1, $89, $02, $77, 0, $77, $13  ; 151 main C $89
                db      1, $A0, $5A, $77, 0, $77, $13  ; 152 main C $A0
                db      1, $FF, $5A, $77, 0, $77, $13  ; 153 main C $FF
                db      1, $00, $00, $77, 0, $77, $13  ; 154 main R#0 := $00, R#9's copy $77
                db      1, $00, $01, $00, 0, $77, $13  ; 155 main R#0 := $01, R#9's copy $00
                db      1, $00, $01, $02, 0, $77, $13  ; 156 main R#0 := $01, R#9's copy $02
                db      1, $00, $01, $80, 0, $77, $13  ; 157 main R#0 := $01, R#9's copy $80
                db      1, $00, $01, $10, 0, $77, $13  ; 158 main R#0 := $01, R#9's copy $10
                db      1, $00, $0F, $00, 0, $77, $13  ; 159 main R#0 := $0F, R#9's copy $00
                db      1, $00, $0E, $12, 0, $77, $13  ; 160 main R#0 := $0E, R#9's copy $12
                db      1, $00, $81, $00, 0, $77, $13  ; 161 main R#0 := $81, R#9's copy $00
                db      1, $00, $41, $00, 0, $77, $13  ; 162 main R#0 := $41, R#9's copy $00
                db      1, $00, $00, $12, 0, $77, $13  ; 163 main R#0 := $00, R#9's copy $12
                db      1, $00, $01, $00, 0, $00, $13  ; 164 main R#0 := $01 from $00, R#9's copy $00
                db      1, $00, $01, $02, 0, $00, $13  ; 165 main R#0 := $01 from $00, R#9's copy $02
                db      1, $00, $01, $20, 0, $00, $13  ; 166 main R#0 := $01 from $00, R#9's copy $20
                db      1, $00, $01, $77, 0, $00, $13  ; 167 main R#0 := $01 from $00, R#9's copy $77
                db      1, $00, $01, $FF, 0, $00, $13  ; 168 main R#0 := $01 from $00, R#9's copy $FF
                db      1, $00, $00, $77, 0, $00, $13  ; 169 main R#0 := $00 from $00, R#9's copy $77
                db      1, $00, $0F, $80, 0, $00, $13  ; 170 main R#0 := $0F from $00, R#9's copy $80
                db      1, $00, $0E, $77, 0, $0E, $13  ; 171 main R#0 := $0E from $0E, R#9's copy $77
                db      1, $00, $0B, $77, 0, $0E, $13  ; 172 main R#0 := $0B from $0E, R#9's copy $77
                db      1, $00, $00, $FF, 0, $01, $13  ; 173 main R#0 := $00 from $01, R#9's copy $FF
                db      1, $00, $00, $20, 0, $01, $13  ; 174 main R#0 := $00 from $01, R#9's copy $20
                db      1, $00, $00, $00, 0, $01, $13  ; 175 main R#0 := $00 from $01, R#9's copy $00
                db      1, $00, $01, $77, 0, $01, $13  ; 176 main R#0 := $01 from $01, R#9's copy $77
                db      1, $00, $01, $00, 0, $FE, $13  ; 177 main R#0 := $01 from $FE, R#9's copy $00
                db      1, $00, $00, $77, 0, $FE, $13  ; 178 main R#0 := $00 from $FE, R#9's copy $77
                db      1, $00, $01, $00, 0, $00, $00  ; 179 main R#0 := $01 from $00, AVCSAV $00
                db      1, $00, $01, $00, 0, $00, $FF  ; 180 main R#0 := $01 from $00, AVCSAV $FF
                db      1, $00, $01, $00, 0, $00, $6C  ; 181 main R#0 := $01 from $00, AVCSAV $6C
                db      1, $00, $00, $00, 0, $01, $00  ; 182 main R#0 := $00 from $01, AVCSAV $00
                db      1, $00, $00, $00, 0, $01, $FF  ; 183 main R#0 := $00 from $01, AVCSAV $FF
                db      1, $00, $00, $00, 0, $01, $93  ; 184 main R#0 := $00 from $01, AVCSAV $93
                db      1, $00, $00, $00, 0, $01, $6C  ; 185 main R#0 := $00 from $01, AVCSAV $6C
                db      1, $00, $00, $00, 0, $00, $FF  ; 186 main R#0 := $00 from $00, AVCSAV $FF
                db      1, $00, $01, $00, 0, $01, $00  ; 187 main R#0 := $01 from $01, AVCSAV $00
                db      1, $00, $0A, $00, 1, $77, $13  ; 188 main R#0 := $0A, interrupts on
                db      1, $00, $01, $00, 1, $77, $13  ; 189 main R#0 := $01, interrupts on
                db      1, $02, $5A, $00, 1, $77, $13  ; 190 main R#2 := $5A, interrupts on
                db      1, $09, $02, $00, 1, $77, $13  ; 191 main R#9 := $02, interrupts on
                db      1, $0E, $00, $00, 1, $77, $13  ; 192 main R#14 := $00, interrupts on
                db      1, $20, $5A, $00, 1, $77, $13  ; 193 main R#32 := $5A, interrupts on
                db      $FF

                ds      $8000 - $, $FF
