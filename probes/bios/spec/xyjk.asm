; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XYJK -- docs/msx2/concepts/screen-modes.md: the screen calls in SCREEN 10, 11 and 12 of the MSX2+, against SCREEN 8.
; BASIC's SCREEN 10-12 is SCREEN 8 (SCRMOD 8) with R#25 and RG25SAV $18, $18, $08 and bit 5 of MODE 0, 1, 1
; (evidence/AE_scrmod10_wsx.out). Each case (the table `cases`, 12 bytes): the entry (word, bit 15: main ROM, else the
; sub-ROM through EXTROM), A, BC, DE, HL, R#25, MODE's bit 5, what is left out
; (1 F, 2 A, 4 B, 8 C, DE and HL: scratch). On an MSX2 R#25 is left alone.
; Before the call: CHGMOD 8 with FORCLR, BAKCLR, BDRCLR $5A, $C5, $3C; VRAM := a pattern of its address, all 128 KB; the
; palette := a pattern;
; CLOC 100, CMASK 50, ATRBYT $5A, BDRATR $77, GRPACX, GRPACY 60, 70, LINTTB[i] $C0 + i, GXPOS, GYPOS 80, 90, LOGOPR 0.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case a 32-byte record from +3:
;   +0 A, F, +2 bit 7 IFF2 (read twice), +3 B, C, D, E, H, L, +9 RG25SAV, R#25, +11 MODE AND $20, SCRMOD,
;   +13 a sum of RG0SAV-RG7SAV, of RG8SAV-RG9SAV, of the VDP's R#0-R#9 (words), +19 of the palette (word), +21 of CLOC,
;   CMASK, ATRBYT, GRPACX, GRPACY and LINTTB (word), +23 the bytes of VRAM that are not the pattern's (24 bits) and a
;   sum that depends on their places (word), +28 0 (3), +31 $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xyjk.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; and palette read by the debugger.
;
; @cap C000
; @caplen 22A0
; @vdpfull E8F0 E900
; @timeout 5000
; @hostvram patt

CHGMOD  equ     $005F
EXTROM  equ     $015F
RG25SAV equ     $FFFA
MODE    equ     $FAFC
SCRMOD  equ     $FCAF
ACPAGE  equ     $FAF6
LINTTB  equ     $FBB2
DONE    equ     $C000
CAP     equ     $C001
SNAPFN  equ     $E8F0
SNAPP   equ     $E900
ptr     equ     $E904
tp      equ     $E906
rAF     equ     $E908
rBC     equ     $E90A
rDE     equ     $E90C
rHL     equ     $E90E
rFLG    equ     $E910
sum     equ     $E912
cnt     equ     $E914
plus    equ     $E917                   ; not 0: a V9958
modes   equ     $E918                   ; MODE at boot
cur     equ     $E920
SNAPB   equ     $E940
SAVE2   equ     $EA00                   ; $FFE7-$FFFC of the boot
BOOT    equ     $EB00                   ; $F380-$F3F5 of the boot

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $22A0
                ld      (hl), 0
                ldir
                ld      a, $C9
                ld      (SNAPFN), a
                ld      a, ($002D)
                sub     2
                sbc     a, a
                cpl
                ld      (plus), a
                ld      a, (MODE)
                and     $DF
                ld      (modes), a
                ld      hl, $F380
                ld      de, BOOT
                ld      bc, $76
                ldir
                ld      hl, $FFE7
                ld      de, SAVE2
                ld      bc, $16
                ldir
                in      a, ($A8)                ; this cartridge's slot
                rrca
                rrca
                and     3
                ld      c, a
                ld      b, 0
                ld      hl, $FCC1
                add     hl, bc
                ld      a, (hl)
                and     $80
                or      c
                ld      c, a
                jp      p, c_slot
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a, (hl)
                and     $0C
                or      c
c_slot:
                ld      ($F91F), a              ; CGPNT: the font is $4400-$4BFF here, so that
                ld      hl, $4400               ; every machine has the same one
                ld      ($F920), hl
                ld      hl, CAP+3
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
c_next:
                di
                ld      hl, (tp)
                ld      de, cur
                ld      bc, 12
                ldir
                ld      (tp), hl
                call    restore
                ld      hl, $C55A
                ld      ($F3E9), hl             ; FORCLR, BAKCLR
                ld      a, $3C
                ld      ($F3EB), a
                ld      a, 8
                call    CHGMOD
                di
                call    vfill
                xor     a
                out     ($99), a
                ld      a, $80 + 16
                out     ($99), a
                ld      b, 16
                ld      a, $12
c_pal:
                out     ($9A), a                ; the palette before the call
                push    af
                and     7
                out     ($9A), a
                pop     af
                add     a, $15
                djnz    c_pal
                ld      a, (cur+9)
                call    set25
                ld      a, (cur+10)
                ld      b, a
                ld      a, (modes)
                or      b
                ld      (MODE), a
                ld      hl, 100
                ld      ($F92A), hl             ; CLOC
                ld      a, 50
                ld      ($F92C), a              ; CMASK
                ld      a, $5A
                ld      ($F3F2), a              ; ATRBYT
                ld      a, $77
                ld      ($FCB2), a              ; BDRATR
                ld      hl, 80
                ld      ($FCB3), hl             ; GXPOS
                ld      l, 90
                ld      ($FCB5), hl             ; GYPOS
                ld      l, 60
                ld      ($FCB7), hl             ; GRPACX
                ld      l, 70
                ld      ($FCB9), hl             ; GRPACY
                xor     a
                ld      ($FB02), a              ; LOGOPR
                ld      hl, LINTTB
                ld      a, $C0
c_links:
                ld      (hl), a
                inc     hl
                inc     a
                cp      $C0 + 24
                jr      nz, c_links
                ld      a, $FF                  ; no key scan during a case
                ld      ($F3F6), a
                ld      hl, c_back
                push    hl
                ld      a, (cur+2)
                ld      h, a
                ld      l, $D7
                push    hl
                ld      hl, (cur)
                ld      a, h
                res     7, h
                push    hl
                pop     ix
                ld      bc, (cur+3)
                ld      de, (cur+5)
                ld      hl, (cur+7)
                add     a, a
                jr      c, c_main
                pop     af
                jp      EXTROM                  ; it returns to c_back
c_main:
                pop     af
                jp      (ix)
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
                ld      hl, SNAPB
                ld      (SNAPP), hl
                call    SNAPFN
                ld      a, (cur+11)
                ld      hl, rAF
                call    leave
                inc     hl
                call    leave
                ld      hl, rBC+1
                call    leave
                ld      hl, rBC
                rrca
                jr      nc, c_keep
                ld      (hl), 0
                ld      hl, 0
                ld      (rDE), hl
                ld      (rHL), hl
c_keep:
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
                ld      a, (plus)
                ld      b, a
                ld      a, (RG25SAV)
                and     b
                call    one
                ld      a, (SNAPB+25)
                and     b
                call    one
                ld      a, (MODE)
                and     $20
                call    one
                ld      a, (SCRMOD)
                call    one
                ld      hl, 0
                ld      (sum), hl
                ld      hl, $F3DF
                ld      b, 8
                call    mix
                call    putsum
                ld      hl, $FFE7
                ld      b, 2
                call    mix
                call    putsum
                ld      hl, SNAPB
                ld      b, 10
                call    mix
                call    putsum
                ld      hl, SNAPB+82
                ld      b, 32
                call    mix
                call    putsum
                ld      hl, $F92A
                ld      b, 3
                call    mix
                ld      hl, $F3F2
                ld      b, 1
                call    mix
                ld      hl, $FCB7
                ld      b, 4
                call    mix
                ld      hl, LINTTB
                ld      b, 24
                call    mix
                call    putsum
                ld      a, (cur+11)
                and     16
                jr      z, c_scan
                xor     a
                ld      b, 5
c_noscan:
                call    one
                djnz    c_noscan
                jr      c_scanned
c_scan:
                call    vsum
c_scanned:
                xor     a
                call    one
                call    one
                call    one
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
                call    restore
                xor     a
                call    CHGMOD
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
                ei
fin:
                jr      fin

restore:
                ld      hl, BOOT
                ld      de, $F380
                ld      bc, $76
                ldir
                ld      hl, SAVE2
                ld      de, $FFE7
                ld      bc, $16
                ldir
                xor     a
                ld      (ACPAGE), a
                ld      (ACPAGE-1), a
                ld      ($F3DE), a              ; CNSDFG: no function keys
                ld      a, (modes)
                ld      (MODE), a
                xor     a

; R#25 and its copy := A on a V9958
set25:
                ld      b, a
                ld      a, (plus)
                or      a
                ret     z
                ld      a, b
                ld      (RG25SAV), a
                out     ($99), a
                ld      a, $80 + 25
                out     ($99), a
                ret

; adds B bytes at HL to the sum
mix:
                push    de
mx_l:
                push    hl
                ld      e, (hl)
                ld      d, 0
                ld      hl, (sum)
                add     hl, hl
                jr      nc, mx_nc
                inc     hl
mx_nc:
                add     hl, de
                ld      (sum), hl
                pop     hl
                inc     hl
                djnz    mx_l
                pop     de
                ret

; the sum to DE on, then 0
putsum:
                ld      hl, sum
                ldi
                ldi
                ld      hl, 0
                ld      (sum), hl
                ret

; the next bit of A: the byte at HL := 0
leave:
                rrca
                ret     nc
                ld      (hl), 0
                ret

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

; sets the VRAM address to HL (0-$3FFF, plus $4000 for writing), 16 KB block A
vaddr:
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                ld      a, l
                out     ($99), a
                ld      a, h
                out     ($99), a
                ret

; E := the pattern's key for the page H (0-$3F) of block C: the byte at HL is L XOR E
patt:
                ld      a, h
                add     a, a
                add     a, a
                add     a, h
                xor     c
                xor     $5A
                ld      e, a
                ret

; VRAM := the pattern, all 128 KB
vfill:
                ld      c, 0
f_block:
                ld      hl, $4000
                ld      a, c
                call    vaddr
                ld      hl, 0
f_page:
                call    patt
f_byte:
                ld      a, l
                xor     e
                out     ($98), a
                inc     l
                jp      nz, f_byte
                inc     h
                bit     6, h
                jr      z, f_page
                inc     c
                ld      a, c
                cp      8
                jr      nz, f_block
f_end:
                xor     a
                ld      hl, 0
                jr      vaddr

; of the bytes that are not the pattern's, the count and the sum to DE on
vsum:
                push    de
                ld      hl, 0
                ld      (cnt), hl
                ld      (cnt+1), hl
                ld      (sum), hl
                ld      c, 0
v_block:
                ld      hl, 0                   ; before vaddr: a read address, so that the VDP fetches ahead
                ld      a, c
                call    vaddr
v_page:
                call    patt
v_byte:
                in      a, ($98)
                ld      b, a
                xor     l
                cp      e
                jp      nz, v_diff
v_next:
                inc     l
                jp      nz, v_byte
                inc     h
                bit     6, h
                jr      z, v_page
v_end:
                inc     c
                ld      a, c
                cp      8
                jr      nz, v_block
                pop     de
                ld      hl, cnt
                ldi
                ldi
                ldi
                ld      hl, sum
                ldi
                ldi
                ret

; B is the byte at HL, block C
v_diff:
                push    de
                push    hl
v_count:
                ld      hl, (cnt)
                inc     hl
                ld      (cnt), hl
                ld      a, h
                or      l
                jr      nz, v_c16
                ld      hl, cnt+2
                inc     (hl)
v_c16:
                ld      hl, (sum)
                add     hl, hl
                jr      nc, v_nc
                inc     hl
v_nc:
                ld      e, b
                ld      d, 0
                add     hl, de
                pop     de                      ; the address, mixed in: runs of one byte
                push    de                      ; would cancel out otherwise
                ld      a, l
                xor     e
                ld      l, a
                ld      a, h
                xor     d
                ld      h, a
                ld      (sum), hl
v_done:
                pop     hl
                pop     de
                jp      v_next


cases:
                dw      $0085
                db      $35
                dw      $0078, $003C, $0503
                db      $00, $00, 0  ; 0 DOGRPH, SCREEN 8
                dw      $0085
                db      $35
                dw      $0078, $003C, $0503
                db      $18, $00, 0  ; 1 DOGRPH, SCREEN 10
                dw      $0085
                db      $35
                dw      $0078, $003C, $0503
                db      $18, $20, 0  ; 2 DOGRPH, SCREEN 11
                dw      $0085
                db      $35
                dw      $0078, $003C, $0503
                db      $08, $20, 0  ; 3 DOGRPH, SCREEN 12
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 4 GRPPRT, SCREEN 8
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 5 GRPPRT, SCREEN 10
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 6 GRPPRT, SCREEN 11
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 7 GRPPRT, SCREEN 12
                dw      $008D
                db      $35
                dw      $0190, $00F0, $0503
                db      $00, $00, 1  ; 8 SCALXY, SCREEN 8
                dw      $008D
                db      $35
                dw      $0190, $00F0, $0503
                db      $18, $00, 1  ; 9 SCALXY, SCREEN 10
                dw      $008D
                db      $35
                dw      $0190, $00F0, $0503
                db      $18, $20, 1  ; 10 SCALXY, SCREEN 11
                dw      $008D
                db      $35
                dw      $0190, $00F0, $0503
                db      $08, $20, 1  ; 11 SCALXY, SCREEN 12
                dw      $0091
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 12 MAPXYC, SCREEN 8
                dw      $0091
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 13 MAPXYC, SCREEN 10
                dw      $0091
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 14 MAPXYC, SCREEN 11
                dw      $0091
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 15 MAPXYC, SCREEN 12
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 1  ; 16 READC, SCREEN 8
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 1  ; 17 READC, SCREEN 10
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 1  ; 18 READC, SCREEN 11
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 1  ; 19 READC, SCREEN 12
                dw      $0099
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 1  ; 20 SETATR, SCREEN 8
                dw      $0099
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 1  ; 21 SETATR, SCREEN 10
                dw      $0099
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 1  ; 22 SETATR, SCREEN 11
                dw      $0099
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 1  ; 23 SETATR, SCREEN 12
                dw      $0099
                db      $FF
                dw      $0064, $0032, $0503
                db      $00, $00, 1  ; 24 SETATR FF, SCREEN 8
                dw      $0099
                db      $FF
                dw      $0064, $0032, $0503
                db      $18, $00, 1  ; 25 SETATR FF, SCREEN 10
                dw      $0099
                db      $FF
                dw      $0064, $0032, $0503
                db      $18, $20, 1  ; 26 SETATR FF, SCREEN 11
                dw      $0099
                db      $FF
                dw      $0064, $0032, $0503
                db      $08, $20, 1  ; 27 SETATR FF, SCREEN 12
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 28 SETC, SCREEN 8
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 29 SETC, SCREEN 10
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 30 SETC, SCREEN 11
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 31 SETC, SCREEN 12
                dw      $00A1
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 32 TRIGHT, SCREEN 8
                dw      $00A1
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 33 TRIGHT, SCREEN 10
                dw      $00A1
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 34 TRIGHT, SCREEN 11
                dw      $00A1
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 35 TRIGHT, SCREEN 12
                dw      $00A5
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 36 RIGHTC, SCREEN 8
                dw      $00A5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 37 RIGHTC, SCREEN 10
                dw      $00A5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 38 RIGHTC, SCREEN 11
                dw      $00A5
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 39 RIGHTC, SCREEN 12
                dw      $00A9
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 40 TLEFTC, SCREEN 8
                dw      $00A9
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 41 TLEFTC, SCREEN 10
                dw      $00A9
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 42 TLEFTC, SCREEN 11
                dw      $00A9
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 43 TLEFTC, SCREEN 12
                dw      $00AD
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 44 LEFTC, SCREEN 8
                dw      $00AD
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 45 LEFTC, SCREEN 10
                dw      $00AD
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 46 LEFTC, SCREEN 11
                dw      $00AD
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 47 LEFTC, SCREEN 12
                dw      $00B1
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 48 TDOWNC, SCREEN 8
                dw      $00B1
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 49 TDOWNC, SCREEN 10
                dw      $00B1
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 50 TDOWNC, SCREEN 11
                dw      $00B1
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 51 TDOWNC, SCREEN 12
                dw      $00B5
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 52 DOWNC, SCREEN 8
                dw      $00B5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 53 DOWNC, SCREEN 10
                dw      $00B5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 54 DOWNC, SCREEN 11
                dw      $00B5
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 55 DOWNC, SCREEN 12
                dw      $00B9
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 56 TUPC, SCREEN 8
                dw      $00B9
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 57 TUPC, SCREEN 10
                dw      $00B9
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 58 TUPC, SCREEN 11
                dw      $00B9
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 59 TUPC, SCREEN 12
                dw      $00BD
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 60 UPC, SCREEN 8
                dw      $00BD
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 61 UPC, SCREEN 10
                dw      $00BD
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 62 UPC, SCREEN 11
                dw      $00BD
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 63 UPC, SCREEN 12
                dw      $00C1
                db      $35
                dw      $FF10, $0010, $0503
                db      $00, $00, 5  ; 64 SCANR, SCREEN 8
                dw      $00C1
                db      $35
                dw      $FF10, $0010, $0503
                db      $18, $00, 5  ; 65 SCANR, SCREEN 10
                dw      $00C1
                db      $35
                dw      $FF10, $0010, $0503
                db      $18, $20, 5  ; 66 SCANR, SCREEN 11
                dw      $00C1
                db      $35
                dw      $FF10, $0010, $0503
                db      $08, $20, 5  ; 67 SCANR, SCREEN 12
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 5  ; 68 SCANL, SCREEN 8
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 5  ; 69 SCANL, SCREEN 10
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 5  ; 70 SCANL, SCREEN 11
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 5  ; 71 SCANL, SCREEN 12
                dw      $00C9
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 72 NVBXLN, SCREEN 8
                dw      $00C9
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 73 NVBXLN, SCREEN 10
                dw      $00C9
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 74 NVBXLN, SCREEN 11
                dw      $00C9
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 75 NVBXLN, SCREEN 12
                dw      $00CD
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 15  ; 76 NVBXFL, SCREEN 8
                dw      $00CD
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 15  ; 77 NVBXFL, SCREEN 10
                dw      $00CD
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 15  ; 78 NVBXFL, SCREEN 11
                dw      $00CD
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 15  ; 79 NVBXFL, SCREEN 12
                dw      $00D1
                db      $08
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 80 CHGMOD 8, SCREEN 8
                dw      $00D1
                db      $08
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 81 CHGMOD 8, SCREEN 10
                dw      $00D1
                db      $08
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 82 CHGMOD 8, SCREEN 11
                dw      $00D1
                db      $08
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 83 CHGMOD 8, SCREEN 12
                dw      $00D1
                db      $05
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 84 CHGMOD 5, SCREEN 8
                dw      $00D1
                db      $05
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 85 CHGMOD 5, SCREEN 10
                dw      $00D1
                db      $05
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 86 CHGMOD 5, SCREEN 11
                dw      $00D1
                db      $05
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 87 CHGMOD 5, SCREEN 12
                dw      $00D1
                db      $00
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 88 CHGMOD 0, SCREEN 8
                dw      $00D1
                db      $00
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 89 CHGMOD 0, SCREEN 10
                dw      $00D1
                db      $00
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 90 CHGMOD 0, SCREEN 11
                dw      $00D1
                db      $00
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 91 CHGMOD 0, SCREEN 12
                dw      $00D1
                db      $09
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 92 CHGMOD 9, SCREEN 8
                dw      $00D1
                db      $09
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 93 CHGMOD 9, SCREEN 10
                dw      $00D1
                db      $09
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 94 CHGMOD 9, SCREEN 11
                dw      $00D1
                db      $09
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 95 CHGMOD 9, SCREEN 12
                dw      $00D1
                db      $0C
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 96 CHGMOD 12, SCREEN 8
                dw      $00D1
                db      $0C
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 97 CHGMOD 12, SCREEN 10
                dw      $00D1
                db      $0C
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 98 CHGMOD 12, SCREEN 11
                dw      $00D1
                db      $0C
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 99 CHGMOD 12, SCREEN 12
                dw      $805F
                db      $01
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 100 CHGMOD 1 in main, SCREEN 8
                dw      $805F
                db      $01
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 101 CHGMOD 1 in main, SCREEN 10
                dw      $805F
                db      $01
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 102 CHGMOD 1 in main, SCREEN 11
                dw      $805F
                db      $01
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 103 CHGMOD 1 in main, SCREEN 12
                dw      $00D5
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 104 INITXT, SCREEN 8
                dw      $00D5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 105 INITXT, SCREEN 10
                dw      $00D5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 106 INITXT, SCREEN 11
                dw      $00D5
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 107 INITXT, SCREEN 12
                dw      $00D9
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 108 INIT32, SCREEN 8
                dw      $00D9
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 109 INIT32, SCREEN 10
                dw      $00D9
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 110 INIT32, SCREEN 11
                dw      $00D9
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 111 INIT32, SCREEN 12
                dw      $00DD
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 112 INIGRP, SCREEN 8
                dw      $00DD
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 113 INIGRP, SCREEN 10
                dw      $00DD
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 114 INIGRP, SCREEN 11
                dw      $00DD
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 115 INIGRP, SCREEN 12
                dw      $00E1
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 116 INIMLT, SCREEN 8
                dw      $00E1
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 117 INIMLT, SCREEN 10
                dw      $00E1
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 118 INIMLT, SCREEN 11
                dw      $00E1
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 119 INIMLT, SCREEN 12
                dw      $00E5
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 120 SETTXT, SCREEN 8
                dw      $00E5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 121 SETTXT, SCREEN 10
                dw      $00E5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 122 SETTXT, SCREEN 11
                dw      $00E5
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 123 SETTXT, SCREEN 12
                dw      $00ED
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 124 SETGRP, SCREEN 8
                dw      $00ED
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 125 SETGRP, SCREEN 10
                dw      $00ED
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 126 SETGRP, SCREEN 11
                dw      $00ED
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 127 SETGRP, SCREEN 12
                dw      $00F5
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 128 CLRSPR, SCREEN 8
                dw      $00F5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 129 CLRSPR, SCREEN 10
                dw      $00F5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 130 CLRSPR, SCREEN 11
                dw      $00F5
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 131 CLRSPR, SCREEN 12
                dw      $00F9
                db      $09
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 132 CALPAT, SCREEN 8
                dw      $00F9
                db      $09
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 133 CALPAT, SCREEN 10
                dw      $00F9
                db      $09
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 134 CALPAT, SCREEN 11
                dw      $00F9
                db      $09
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 135 CALPAT, SCREEN 12
                dw      $00FD
                db      $09
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 136 CALATR, SCREEN 8
                dw      $00FD
                db      $09
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 137 CALATR, SCREEN 10
                dw      $00FD
                db      $09
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 138 CALATR, SCREEN 11
                dw      $00FD
                db      $09
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 139 CALATR, SCREEN 12
                dw      $0101
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 140 GSPSIZ, SCREEN 8
                dw      $0101
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 141 GSPSIZ, SCREEN 10
                dw      $0101
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 142 GSPSIZ, SCREEN 11
                dw      $0101
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 143 GSPSIZ, SCREEN 12
                dw      $0109
                db      $35
                dw      $0064, $0032, $C123
                db      $00, $00, 0  ; 144 WRTVRM, SCREEN 8
                dw      $0109
                db      $35
                dw      $0064, $0032, $C123
                db      $18, $00, 0  ; 145 WRTVRM, SCREEN 10
                dw      $0109
                db      $35
                dw      $0064, $0032, $C123
                db      $18, $20, 0  ; 146 WRTVRM, SCREEN 11
                dw      $0109
                db      $35
                dw      $0064, $0032, $C123
                db      $08, $20, 0  ; 147 WRTVRM, SCREEN 12
                dw      $010D
                db      $35
                dw      $0064, $0032, $C123
                db      $00, $00, 0  ; 148 RDVRM, SCREEN 8
                dw      $010D
                db      $35
                dw      $0064, $0032, $C123
                db      $18, $00, 0  ; 149 RDVRM, SCREEN 10
                dw      $010D
                db      $35
                dw      $0064, $0032, $C123
                db      $18, $20, 0  ; 150 RDVRM, SCREEN 11
                dw      $010D
                db      $35
                dw      $0064, $0032, $C123
                db      $08, $20, 0  ; 151 RDVRM, SCREEN 12
                dw      $0111
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 15  ; 152 CHGCLR, SCREEN 8
                dw      $0111
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 15  ; 153 CHGCLR, SCREEN 10
                dw      $0111
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 15  ; 154 CHGCLR, SCREEN 11
                dw      $0111
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 15  ; 155 CHGCLR, SCREEN 12
                dw      $0115
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 15  ; 156 CLS, SCREEN 8
                dw      $0115
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 15  ; 157 CLS, SCREEN 10
                dw      $0115
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 15  ; 158 CLS, SCREEN 11
                dw      $0115
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 15  ; 159 CLS, SCREEN 12
                dw      $0119
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 160 CLRTXT, SCREEN 8
                dw      $0119
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 161 CLRTXT, SCREEN 10
                dw      $0119
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 162 CLRTXT, SCREEN 11
                dw      $0119
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 163 CLRTXT, SCREEN 12
                dw      $0121
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 164 DELLNO, SCREEN 8
                dw      $0121
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 165 DELLNO, SCREEN 10
                dw      $0121
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 166 DELLNO, SCREEN 11
                dw      $0121
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 167 DELLNO, SCREEN 12
                dw      $0125
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 168 INSLNO, SCREEN 8
                dw      $0125
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 169 INSLNO, SCREEN 10
                dw      $0125
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 170 INSLNO, SCREEN 11
                dw      $0125
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 171 INSLNO, SCREEN 12
                dw      $0129
                db      $35
                dw      $1357, $0032, $0503
                db      $00, $00, 0  ; 172 PUTVRM, SCREEN 8
                dw      $0129
                db      $35
                dw      $1357, $0032, $0503
                db      $18, $00, 0  ; 173 PUTVRM, SCREEN 10
                dw      $0129
                db      $35
                dw      $1357, $0032, $0503
                db      $18, $20, 0  ; 174 PUTVRM, SCREEN 11
                dw      $0129
                db      $35
                dw      $1357, $0032, $0503
                db      $08, $20, 0  ; 175 PUTVRM, SCREEN 12
                dw      $013D
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 176 SETPAG, SCREEN 8
                dw      $013D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 177 SETPAG, SCREEN 10
                dw      $013D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 178 SETPAG, SCREEN 11
                dw      $013D
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 179 SETPAG, SCREEN 12
                dw      $0141
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 180 INIPLT, SCREEN 8
                dw      $0141
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 181 INIPLT, SCREEN 10
                dw      $0141
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 182 INIPLT, SCREEN 11
                dw      $0141
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 183 INIPLT, SCREEN 12
                dw      $0145
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 184 RSTPLT, SCREEN 8
                dw      $0145
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 185 RSTPLT, SCREEN 10
                dw      $0145
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 186 RSTPLT, SCREEN 11
                dw      $0145
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 187 RSTPLT, SCREEN 12
                dw      $0149
                db      $05
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 188 GETPLT, SCREEN 8
                dw      $0149
                db      $05
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 189 GETPLT, SCREEN 10
                dw      $0149
                db      $05
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 190 GETPLT, SCREEN 11
                dw      $0149
                db      $05
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 191 GETPLT, SCREEN 12
                dw      $014D
                db      $73
                dw      $0064, $0504, $0503
                db      $00, $00, 0  ; 192 SETPLT, SCREEN 8
                dw      $014D
                db      $73
                dw      $0064, $0504, $0503
                db      $18, $00, 0  ; 193 SETPLT, SCREEN 10
                dw      $014D
                db      $73
                dw      $0064, $0504, $0503
                db      $18, $20, 0  ; 194 SETPLT, SCREEN 11
                dw      $014D
                db      $73
                dw      $0064, $0504, $0503
                db      $08, $20, 0  ; 195 SETPLT, SCREEN 12
                dw      $01B5
                db      $08
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 196 CHGMDP 8, SCREEN 8
                dw      $01B5
                db      $08
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 197 CHGMDP 8, SCREEN 10
                dw      $01B5
                db      $08
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 198 CHGMDP 8, SCREEN 11
                dw      $01B5
                db      $08
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 199 CHGMDP 8, SCREEN 12
                dw      $01B5
                db      $05
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 200 CHGMDP 5, SCREEN 8
                dw      $01B5
                db      $05
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 201 CHGMDP 5, SCREEN 10
                dw      $01B5
                db      $05
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 202 CHGMDP 5, SCREEN 11
                dw      $01B5
                db      $05
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 203 CHGMDP 5, SCREEN 12
                dw      $01B5
                db      $09
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 204 CHGMDP 9, SCREEN 8
                dw      $01B5
                db      $09
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 205 CHGMDP 9, SCREEN 10
                dw      $01B5
                db      $09
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 206 CHGMDP 9, SCREEN 11
                dw      $01B5
                db      $09
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 207 CHGMDP 9, SCREEN 12
                dw      $8062
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 15  ; 208 CHGCLR in main, SCREEN 8
                dw      $8062
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 15  ; 209 CHGCLR in main, SCREEN 10
                dw      $8062
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 15  ; 210 CHGCLR in main, SCREEN 11
                dw      $8062
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 15  ; 211 CHGCLR in main, SCREEN 12
                dw      $80C3
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 15  ; 212 CLS in main, SCREEN 8
                dw      $80C3
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 15  ; 213 CLS in main, SCREEN 10
                dw      $80C3
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 15  ; 214 CLS in main, SCREEN 11
                dw      $80C3
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 15  ; 215 CLS in main, SCREEN 12
                dw      $8168
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 0  ; 216 EOL in main, SCREEN 8
                dw      $8168
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 0  ; 217 EOL in main, SCREEN 10
                dw      $8168
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 0  ; 218 EOL in main, SCREEN 11
                dw      $8168
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 0  ; 219 EOL in main, SCREEN 12
                dw      $816B
                db      $35
                dw      $0123, $0032, $2345
                db      $00, $00, 0  ; 220 BIGFIL in main, SCREEN 8
                dw      $816B
                db      $35
                dw      $0123, $0032, $2345
                db      $18, $00, 0  ; 221 BIGFIL in main, SCREEN 10
                dw      $816B
                db      $35
                dw      $0123, $0032, $2345
                db      $18, $20, 0  ; 222 BIGFIL in main, SCREEN 11
                dw      $816B
                db      $35
                dw      $0123, $0032, $2345
                db      $08, $20, 0  ; 223 BIGFIL in main, SCREEN 12
                dw      $806C
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 224 INITXT in main, SCREEN 8
                dw      $806C
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 225 INITXT in main, SCREEN 10
                dw      $806C
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 226 INITXT in main, SCREEN 11
                dw      $806C
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 227 INITXT in main, SCREEN 12
                dw      $806F
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 228 INIT32 in main, SCREEN 8
                dw      $806F
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 229 INIT32 in main, SCREEN 10
                dw      $806F
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 230 INIT32 in main, SCREEN 11
                dw      $806F
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 231 INIT32 in main, SCREEN 12
                dw      $8072
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 232 INIGRP in main, SCREEN 8
                dw      $8072
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 233 INIGRP in main, SCREEN 10
                dw      $8072
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 234 INIGRP in main, SCREEN 11
                dw      $8072
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 235 INIGRP in main, SCREEN 12
                dw      $8075
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 236 INIMLT in main, SCREEN 8
                dw      $8075
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 237 INIMLT in main, SCREEN 10
                dw      $8075
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 238 INIMLT in main, SCREEN 11
                dw      $8075
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 239 INIMLT in main, SCREEN 12
                dw      $805F
                db      $08
                dw      $0064, $0032, $0503
                db      $00, $00, 12  ; 240 CHGMOD 8 in main, SCREEN 8
                dw      $805F
                db      $08
                dw      $0064, $0032, $0503
                db      $18, $00, 12  ; 241 CHGMOD 8 in main, SCREEN 10
                dw      $805F
                db      $08
                dw      $0064, $0032, $0503
                db      $18, $20, 12  ; 242 CHGMOD 8 in main, SCREEN 11
                dw      $805F
                db      $08
                dw      $0064, $0032, $0503
                db      $08, $20, 12  ; 243 CHGMOD 8 in main, SCREEN 12
                dw      $012D
                db      $35
                dw      $5A07, $0032, $0503
                db      $00, $00, 1  ; 244 WRTVDP R#7, SCREEN 8
                dw      $012D
                db      $35
                dw      $5A07, $0032, $0503
                db      $18, $00, 1  ; 245 WRTVDP R#7, SCREEN 10
                dw      $012D
                db      $35
                dw      $5A07, $0032, $0503
                db      $18, $20, 1  ; 246 WRTVDP R#7, SCREEN 11
                dw      $012D
                db      $35
                dw      $5A07, $0032, $0503
                db      $08, $20, 1  ; 247 WRTVDP R#7, SCREEN 12
                dw      $012D
                db      $35
                dw      $0419, $0032, $0503
                db      $00, $00, 1  ; 248 WRTVDP R#25, SCREEN 8
                dw      $012D
                db      $35
                dw      $0419, $0032, $0503
                db      $18, $00, 1  ; 249 WRTVDP R#25, SCREEN 10
                dw      $012D
                db      $35
                dw      $0419, $0032, $0503
                db      $18, $20, 1  ; 250 WRTVDP R#25, SCREEN 11
                dw      $012D
                db      $35
                dw      $0419, $0032, $0503
                db      $08, $20, 1  ; 251 WRTVDP R#25, SCREEN 12
                dw      $00D1
                db      $08
                dw      $0064, $0032, $0503
                db      $07, $00, 12  ; 252 CHGMOD 8, R#25 07
                dw      $00D1
                db      $08
                dw      $0064, $0032, $0503
                db      $47, $00, 12  ; 253 CHGMOD 8, R#25 47
                dw      $00D1
                db      $08
                dw      $0064, $0032, $0503
                db      $E7, $00, 12  ; 254 CHGMOD 8, R#25 E7
                dw      $00D1
                db      $08
                dw      $0064, $0032, $0503
                db      $FF, $00, 12  ; 255 CHGMOD 8, R#25 FF
                dw      $00D1
                db      $05
                dw      $0064, $0032, $0503
                db      $07, $00, 12  ; 256 CHGMOD 5, R#25 07
                dw      $00D1
                db      $05
                dw      $0064, $0032, $0503
                db      $47, $00, 12  ; 257 CHGMOD 5, R#25 47
                dw      $00D1
                db      $05
                dw      $0064, $0032, $0503
                db      $E7, $00, 12  ; 258 CHGMOD 5, R#25 E7
                dw      $00D1
                db      $05
                dw      $0064, $0032, $0503
                db      $FF, $00, 12  ; 259 CHGMOD 5, R#25 FF
                dw      $00D1
                db      $00
                dw      $0064, $0032, $0503
                db      $07, $00, 12  ; 260 CHGMOD 0, R#25 07
                dw      $00D1
                db      $00
                dw      $0064, $0032, $0503
                db      $47, $00, 12  ; 261 CHGMOD 0, R#25 47
                dw      $00D1
                db      $00
                dw      $0064, $0032, $0503
                db      $E7, $00, 12  ; 262 CHGMOD 0, R#25 E7
                dw      $00D1
                db      $00
                dw      $0064, $0032, $0503
                db      $FF, $00, 12  ; 263 CHGMOD 0, R#25 FF
                dw      $00DD
                db      $35
                dw      $0064, $0032, $0503
                db      $07, $00, 12  ; 264 INIGRP, R#25 07
                dw      $00DD
                db      $35
                dw      $0064, $0032, $0503
                db      $47, $00, 12  ; 265 INIGRP, R#25 47
                dw      $00DD
                db      $35
                dw      $0064, $0032, $0503
                db      $E7, $00, 12  ; 266 INIGRP, R#25 E7
                dw      $00DD
                db      $35
                dw      $0064, $0032, $0503
                db      $FF, $00, 12  ; 267 INIGRP, R#25 FF
                dw      $00ED
                db      $35
                dw      $0064, $0032, $0503
                db      $07, $00, 12  ; 268 SETGRP, R#25 07
                dw      $00ED
                db      $35
                dw      $0064, $0032, $0503
                db      $47, $00, 12  ; 269 SETGRP, R#25 47
                dw      $00ED
                db      $35
                dw      $0064, $0032, $0503
                db      $E7, $00, 12  ; 270 SETGRP, R#25 E7
                dw      $00ED
                db      $35
                dw      $0064, $0032, $0503
                db      $FF, $00, 12  ; 271 SETGRP, R#25 FF
                dw      $013D
                db      $35
                dw      $0064, $0032, $0503
                db      $07, $00, 0  ; 272 SETPAG, R#25 07
                dw      $013D
                db      $35
                dw      $0064, $0032, $0503
                db      $47, $00, 0  ; 273 SETPAG, R#25 47
                dw      $013D
                db      $35
                dw      $0064, $0032, $0503
                db      $E7, $00, 0  ; 274 SETPAG, R#25 E7
                dw      $013D
                db      $35
                dw      $0064, $0032, $0503
                db      $FF, $00, 0  ; 275 SETPAG, R#25 FF
cases_end:

                ds      $8000 - $, $FF
