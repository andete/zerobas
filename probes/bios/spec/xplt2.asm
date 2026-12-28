; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XPLT2 -- docs/msx2/sub/INIPLT.md, RSTPLT.md, GETPLT.md, SETPLT.md and CHGMDP.md: the sub-ROM's palette calls, through
; EXTROM, in every mode.
; Each case (the table `cases`, 12 bytes): the entry (word), A, E, D, the mode set by the main CHGMOD, LINL40, LINLEN
; after CHGMOD (0: as set), ACPAGE, DPPAGE, SCRMOD, 1 for EI. VRAM := a pattern of its address, all 128 KB; the
; VDP's palette := another pattern; R#16 := 7; BC $1357, HL $2468, F $D7 at the call.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case an 80-byte record from +3:
;   +0 A, F, +2 bit 7 IFF2 (read twice), +3 B, C, D, E, H, L (CHGMDP: 0), +9 R#16, +10 SCRMOD, ACPAGE, DPPAGE, +13 0,
;   +14 the VDP's palette (32 bytes, the debugger), +46 per 16 KB block of VRAM the bytes that are not the pattern's
;   and a sum that depends on their places (8 x 2 words; CHGMDP in SCREEN 0 and 1: without the 2048 bytes at
;   CGPBAS), +78 0, $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xplt2.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; and palette read by the debugger.
;
; @cap C000
; @caplen 2370
; @vdpfull E8F0 E900
; @timeout 900
; @hostvram patt

CHGMOD  equ     $005F
EXTROM  equ     $015F
CGPBAS  equ     $F924
ACPAGE  equ     $FAF6                   ; DPPAGE is the byte before it
LINLEN  equ     $F3B0
SCRMOD  equ     $FCAF
DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $E904
tp      equ     $E906
rAF     equ     $E908
rBC     equ     $E90A
rDE     equ     $E90C
rHL     equ     $E90E
rFLG    equ     $E910
sum     equ     $E912
cnt     equ     $E914
cur     equ     $E920
SNAPFN  equ     $E8F0
SNAPP   equ     $E900
SNAPB   equ     $E940
BOOT    equ     $EB00                   ; $F380-$F3F5 of the boot

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $2370
                ld      (hl), 0
                ldir
                ld      a, $C9
                ld      (SNAPFN), a
                ld      hl, $F380
                ld      de, BOOT
                ld      bc, $76
                ldir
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
                ld      a, (cur+6)
                ld      ($F3AE), a              ; LINL40
                ld      a, (cur+5)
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
                ld      a, 7
                out     ($99), a
                ld      a, $80 + 16
                out     ($99), a
                ld      a, (cur+7)
                or      a
                jr      z, c_width
                ld      (LINLEN), a
c_width:
                ld      a, (cur+8)
                ld      (ACPAGE), a
                ld      a, (cur+9)
                ld      (ACPAGE-1), a
                ld      a, (cur+10)
                ld      (SCRMOD), a
                ld      a, $FF                  ; no key scan during a case
                ld      ($F3F6), a
                ld      hl, c_back
                push    hl
                ld      a, (cur+2)
                ld      h, a
                ld      l, $D7
                push    hl
                pop     af
                ex      af, af'
                ld      ix, (cur)
                ld      a, (cur+11)
                ld      bc, $1357
                ld      de, (cur+3)             ; E, D in the table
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
                ld      hl, SNAPB
                ld      (SNAPP), hl
                call    SNAPFN
                ld      a, (cur)                ; CHGMDP: the registers are scratch
                cp      $B5
                jr      nz, c_regs
                ld      hl, 0
                ld      (rBC), hl
                ld      (rDE), hl
                ld      (rHL), hl
c_regs:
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
                ld      a, (SNAPB+16)
                call    one
                ld      a, (SCRMOD)
                call    one
                ld      a, (ACPAGE)
                call    one
                ld      a, (ACPAGE-1)
                call    one
                xor     a
                call    one
                ld      hl, SNAPB+82
                ld      bc, 32
                ldir
                call    vsum
                xor     a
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
                ld      (ACPAGE), a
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
                xor     a
                ld      (ACPAGE), a
                ld      ($F3DE), a              ; CNSDFG: no function keys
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

; per 16 KB block, of the bytes that are not the pattern's, the count and the sum to DE on
vsum:
                ld      c, 0
v_block:
                push    de
                ld      hl, 0
                ld      (cnt), hl
                ld      (sum), hl
                ld      a, c
                call    vaddr
                ld      hl, 0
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
                pop     de
                push    bc
                ld      hl, cnt
                ldi
                ldi
                ld      hl, sum
                ldi
                ldi
                pop     bc
                inc     c
                ld      a, c
                cp      8
                jr      nz, v_block
                ret

; B is the byte at HL, block C
v_diff:
                push    de
                push    hl
                ld      a, c
                or      a
                jr      nz, v_count
                ld      a, (cur)
                cp      $B5
                jr      nz, v_count             ; only CHGMDP writes the font
                ld      a, (SCRMOD)
                cp      2
                jr      nc, v_count
                ld      de, (CGPBAS)            ; the font is left out
                or      a
                sbc     hl, de
                ld      a, h
                cp      8
                jr      c, v_done
v_count:
                ld      hl, (cnt)
                inc     hl
                ld      (cnt), hl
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
                dw      $0141
                db      $05, $04, $05, 0, 40, 0, 0, 0, 0, 0  ; 0 INIPLT SCREEN 0
                dw      $0141
                db      $05, $04, $05, 1, 40, 0, 0, 0, 1, 0  ; 1 INIPLT SCREEN 1
                dw      $0141
                db      $05, $04, $05, 2, 40, 0, 0, 0, 2, 0  ; 2 INIPLT SCREEN 2
                dw      $0141
                db      $05, $04, $05, 3, 40, 0, 0, 0, 3, 0  ; 3 INIPLT SCREEN 3
                dw      $0141
                db      $05, $04, $05, 4, 40, 0, 0, 0, 4, 0  ; 4 INIPLT SCREEN 4
                dw      $0141
                db      $05, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 5 INIPLT SCREEN 5
                dw      $0141
                db      $05, $04, $05, 6, 40, 0, 0, 0, 6, 0  ; 6 INIPLT SCREEN 6
                dw      $0141
                db      $05, $04, $05, 7, 40, 0, 0, 0, 7, 0  ; 7 INIPLT SCREEN 7
                dw      $0141
                db      $05, $04, $05, 8, 40, 0, 0, 0, 8, 0  ; 8 INIPLT SCREEN 8
                dw      $0141
                db      $05, $04, $05, 0, 80, 0, 0, 0, 0, 0  ; 9 INIPLT SCREEN 0 width 80
                dw      $0141
                db      $05, $04, $05, 0, 41, 0, 0, 0, 0, 0  ; 10 INIPLT SCREEN 0 width 41
                dw      $0141
                db      $05, $04, $05, 0, 39, 0, 0, 0, 0, 0  ; 11 INIPLT SCREEN 0 width 39
                dw      $0141
                db      $05, $04, $05, 0, 80, 40, 0, 0, 0, 0  ; 12 INIPLT SCREEN 0 width 80, LINLEN 40
                dw      $0141
                db      $05, $04, $05, 0, 40, 80, 0, 0, 0, 0  ; 13 INIPLT SCREEN 0 width 40, LINLEN 80
                dw      $0141
                db      $05, $04, $05, 5, 40, 0, 1, 0, 5, 0  ; 14 INIPLT SCREEN 5 ACPAGE 1
                dw      $0141
                db      $05, $04, $05, 5, 40, 0, 0, 1, 5, 0  ; 15 INIPLT SCREEN 5 DPPAGE 1
                dw      $0141
                db      $05, $04, $05, 8, 40, 0, 1, 0, 8, 0  ; 16 INIPLT SCREEN 8 ACPAGE 1
                dw      $0141
                db      $05, $04, $05, 1, 40, 0, 1, 0, 1, 0  ; 17 INIPLT SCREEN 1 ACPAGE 1
                dw      $0141
                db      $05, $04, $05, 5, 40, 0, 0, 0, 1, 0  ; 18 INIPLT SCREEN 5, SCRMOD 1
                dw      $0141
                db      $05, $04, $05, 1, 40, 0, 0, 0, 7, 0  ; 19 INIPLT SCREEN 1, SCRMOD 7
                dw      $0141
                db      $05, $04, $05, 5, 40, 0, 0, 0, 5, 1  ; 20 INIPLT SCREEN 5 EI
                dw      $0145
                db      $05, $04, $05, 0, 40, 0, 0, 0, 0, 0  ; 21 RSTPLT SCREEN 0
                dw      $0145
                db      $05, $04, $05, 1, 40, 0, 0, 0, 1, 0  ; 22 RSTPLT SCREEN 1
                dw      $0145
                db      $05, $04, $05, 2, 40, 0, 0, 0, 2, 0  ; 23 RSTPLT SCREEN 2
                dw      $0145
                db      $05, $04, $05, 3, 40, 0, 0, 0, 3, 0  ; 24 RSTPLT SCREEN 3
                dw      $0145
                db      $05, $04, $05, 4, 40, 0, 0, 0, 4, 0  ; 25 RSTPLT SCREEN 4
                dw      $0145
                db      $05, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 26 RSTPLT SCREEN 5
                dw      $0145
                db      $05, $04, $05, 6, 40, 0, 0, 0, 6, 0  ; 27 RSTPLT SCREEN 6
                dw      $0145
                db      $05, $04, $05, 7, 40, 0, 0, 0, 7, 0  ; 28 RSTPLT SCREEN 7
                dw      $0145
                db      $05, $04, $05, 8, 40, 0, 0, 0, 8, 0  ; 29 RSTPLT SCREEN 8
                dw      $0145
                db      $05, $04, $05, 0, 80, 0, 0, 0, 0, 0  ; 30 RSTPLT SCREEN 0 width 80
                dw      $0145
                db      $05, $04, $05, 0, 41, 0, 0, 0, 0, 0  ; 31 RSTPLT SCREEN 0 width 41
                dw      $0145
                db      $05, $04, $05, 0, 39, 0, 0, 0, 0, 0  ; 32 RSTPLT SCREEN 0 width 39
                dw      $0145
                db      $05, $04, $05, 0, 80, 40, 0, 0, 0, 0  ; 33 RSTPLT SCREEN 0 width 80, LINLEN 40
                dw      $0145
                db      $05, $04, $05, 0, 40, 80, 0, 0, 0, 0  ; 34 RSTPLT SCREEN 0 width 40, LINLEN 80
                dw      $0145
                db      $05, $04, $05, 5, 40, 0, 1, 0, 5, 0  ; 35 RSTPLT SCREEN 5 ACPAGE 1
                dw      $0145
                db      $05, $04, $05, 5, 40, 0, 0, 1, 5, 0  ; 36 RSTPLT SCREEN 5 DPPAGE 1
                dw      $0145
                db      $05, $04, $05, 8, 40, 0, 1, 0, 8, 0  ; 37 RSTPLT SCREEN 8 ACPAGE 1
                dw      $0145
                db      $05, $04, $05, 1, 40, 0, 1, 0, 1, 0  ; 38 RSTPLT SCREEN 1 ACPAGE 1
                dw      $0145
                db      $05, $04, $05, 5, 40, 0, 0, 0, 1, 0  ; 39 RSTPLT SCREEN 5, SCRMOD 1
                dw      $0145
                db      $05, $04, $05, 1, 40, 0, 0, 0, 7, 0  ; 40 RSTPLT SCREEN 1, SCRMOD 7
                dw      $0145
                db      $05, $04, $05, 5, 40, 0, 0, 0, 5, 1  ; 41 RSTPLT SCREEN 5 EI
                dw      $0149
                db      $05, $04, $05, 0, 40, 0, 0, 0, 0, 0  ; 42 GETPLT SCREEN 0
                dw      $0149
                db      $05, $04, $05, 1, 40, 0, 0, 0, 1, 0  ; 43 GETPLT SCREEN 1
                dw      $0149
                db      $05, $04, $05, 2, 40, 0, 0, 0, 2, 0  ; 44 GETPLT SCREEN 2
                dw      $0149
                db      $05, $04, $05, 3, 40, 0, 0, 0, 3, 0  ; 45 GETPLT SCREEN 3
                dw      $0149
                db      $05, $04, $05, 4, 40, 0, 0, 0, 4, 0  ; 46 GETPLT SCREEN 4
                dw      $0149
                db      $05, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 47 GETPLT SCREEN 5
                dw      $0149
                db      $05, $04, $05, 6, 40, 0, 0, 0, 6, 0  ; 48 GETPLT SCREEN 6
                dw      $0149
                db      $05, $04, $05, 7, 40, 0, 0, 0, 7, 0  ; 49 GETPLT SCREEN 7
                dw      $0149
                db      $05, $04, $05, 8, 40, 0, 0, 0, 8, 0  ; 50 GETPLT SCREEN 8
                dw      $0149
                db      $05, $04, $05, 0, 80, 0, 0, 0, 0, 0  ; 51 GETPLT SCREEN 0 width 80
                dw      $0149
                db      $05, $04, $05, 0, 41, 0, 0, 0, 0, 0  ; 52 GETPLT SCREEN 0 width 41
                dw      $0149
                db      $05, $04, $05, 0, 39, 0, 0, 0, 0, 0  ; 53 GETPLT SCREEN 0 width 39
                dw      $0149
                db      $05, $04, $05, 0, 80, 40, 0, 0, 0, 0  ; 54 GETPLT SCREEN 0 width 80, LINLEN 40
                dw      $0149
                db      $05, $04, $05, 0, 40, 80, 0, 0, 0, 0  ; 55 GETPLT SCREEN 0 width 40, LINLEN 80
                dw      $0149
                db      $05, $04, $05, 5, 40, 0, 1, 0, 5, 0  ; 56 GETPLT SCREEN 5 ACPAGE 1
                dw      $0149
                db      $05, $04, $05, 5, 40, 0, 0, 1, 5, 0  ; 57 GETPLT SCREEN 5 DPPAGE 1
                dw      $0149
                db      $05, $04, $05, 8, 40, 0, 1, 0, 8, 0  ; 58 GETPLT SCREEN 8 ACPAGE 1
                dw      $0149
                db      $05, $04, $05, 1, 40, 0, 1, 0, 1, 0  ; 59 GETPLT SCREEN 1 ACPAGE 1
                dw      $0149
                db      $05, $04, $05, 5, 40, 0, 0, 0, 1, 0  ; 60 GETPLT SCREEN 5, SCRMOD 1
                dw      $0149
                db      $05, $04, $05, 1, 40, 0, 0, 0, 7, 0  ; 61 GETPLT SCREEN 1, SCRMOD 7
                dw      $0149
                db      $05, $04, $05, 5, 40, 0, 0, 0, 5, 1  ; 62 GETPLT SCREEN 5 EI
                dw      $014D
                db      $73, $04, $05, 0, 40, 0, 0, 0, 0, 0  ; 63 SETPLT SCREEN 0
                dw      $014D
                db      $73, $04, $05, 1, 40, 0, 0, 0, 1, 0  ; 64 SETPLT SCREEN 1
                dw      $014D
                db      $73, $04, $05, 2, 40, 0, 0, 0, 2, 0  ; 65 SETPLT SCREEN 2
                dw      $014D
                db      $73, $04, $05, 3, 40, 0, 0, 0, 3, 0  ; 66 SETPLT SCREEN 3
                dw      $014D
                db      $73, $04, $05, 4, 40, 0, 0, 0, 4, 0  ; 67 SETPLT SCREEN 4
                dw      $014D
                db      $73, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 68 SETPLT SCREEN 5
                dw      $014D
                db      $73, $04, $05, 6, 40, 0, 0, 0, 6, 0  ; 69 SETPLT SCREEN 6
                dw      $014D
                db      $73, $04, $05, 7, 40, 0, 0, 0, 7, 0  ; 70 SETPLT SCREEN 7
                dw      $014D
                db      $73, $04, $05, 8, 40, 0, 0, 0, 8, 0  ; 71 SETPLT SCREEN 8
                dw      $014D
                db      $73, $04, $05, 0, 80, 0, 0, 0, 0, 0  ; 72 SETPLT SCREEN 0 width 80
                dw      $014D
                db      $73, $04, $05, 0, 41, 0, 0, 0, 0, 0  ; 73 SETPLT SCREEN 0 width 41
                dw      $014D
                db      $73, $04, $05, 0, 39, 0, 0, 0, 0, 0  ; 74 SETPLT SCREEN 0 width 39
                dw      $014D
                db      $73, $04, $05, 0, 80, 40, 0, 0, 0, 0  ; 75 SETPLT SCREEN 0 width 80, LINLEN 40
                dw      $014D
                db      $73, $04, $05, 0, 40, 80, 0, 0, 0, 0  ; 76 SETPLT SCREEN 0 width 40, LINLEN 80
                dw      $014D
                db      $73, $04, $05, 5, 40, 0, 1, 0, 5, 0  ; 77 SETPLT SCREEN 5 ACPAGE 1
                dw      $014D
                db      $73, $04, $05, 5, 40, 0, 0, 1, 5, 0  ; 78 SETPLT SCREEN 5 DPPAGE 1
                dw      $014D
                db      $73, $04, $05, 8, 40, 0, 1, 0, 8, 0  ; 79 SETPLT SCREEN 8 ACPAGE 1
                dw      $014D
                db      $73, $04, $05, 1, 40, 0, 1, 0, 1, 0  ; 80 SETPLT SCREEN 1 ACPAGE 1
                dw      $014D
                db      $73, $04, $05, 5, 40, 0, 0, 0, 1, 0  ; 81 SETPLT SCREEN 5, SCRMOD 1
                dw      $014D
                db      $73, $04, $05, 1, 40, 0, 0, 0, 7, 0  ; 82 SETPLT SCREEN 1, SCRMOD 7
                dw      $014D
                db      $73, $04, $05, 5, 40, 0, 0, 0, 5, 1  ; 83 SETPLT SCREEN 5 EI
                dw      $0149
                db      $00, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 84 GETPLT A 00
                dw      $0149
                db      $0F, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 85 GETPLT A 0F
                dw      $0149
                db      $10, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 86 GETPLT A 10
                dw      $0149
                db      $18, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 87 GETPLT A 18
                dw      $0149
                db      $80, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 88 GETPLT A 80
                dw      $0149
                db      $FF, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 89 GETPLT A FF
                dw      $014D
                db      $73, $04, $00, 5, 40, 0, 0, 0, 5, 0  ; 90 SETPLT D 00
                dw      $014D
                db      $73, $04, $0F, 5, 40, 0, 0, 0, 5, 0  ; 91 SETPLT D 0F
                dw      $014D
                db      $73, $04, $10, 5, 40, 0, 0, 0, 5, 0  ; 92 SETPLT D 10
                dw      $014D
                db      $73, $04, $18, 5, 40, 0, 0, 0, 5, 0  ; 93 SETPLT D 18
                dw      $014D
                db      $73, $04, $80, 5, 40, 0, 0, 0, 5, 0  ; 94 SETPLT D 80
                dw      $014D
                db      $73, $04, $FF, 5, 40, 0, 0, 0, 5, 0  ; 95 SETPLT D FF
                dw      $014D
                db      $FF, $FF, $05, 5, 40, 0, 0, 0, 5, 0  ; 96 SETPLT A FF E FF
                dw      $01B5
                db      $00, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 97 CHGMDP 0
                dw      $01B5
                db      $01, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 98 CHGMDP 1
                dw      $01B5
                db      $02, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 99 CHGMDP 2
                dw      $01B5
                db      $03, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 100 CHGMDP 3
                dw      $01B5
                db      $04, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 101 CHGMDP 4
                dw      $01B5
                db      $05, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 102 CHGMDP 5
                dw      $01B5
                db      $06, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 103 CHGMDP 6
                dw      $01B5
                db      $07, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 104 CHGMDP 7
                dw      $01B5
                db      $08, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 105 CHGMDP 8
                dw      $01B5
                db      $00, $04, $05, 5, 80, 0, 0, 0, 5, 0  ; 106 CHGMDP 0 width 80
                dw      $01B5
                db      $00, $04, $05, 5, 40, 0, 0, 0, 5, 1  ; 107 CHGMDP 0 EI
                dw      $01B5
                db      $05, $04, $05, 5, 40, 0, 0, 0, 5, 1  ; 108 CHGMDP 5 EI
                dw      $01B5
                db      $05, $04, $05, 5, 40, 0, 1, 0, 5, 0  ; 109 CHGMDP 5 ACPAGE 1
                dw      $01B5
                db      $09, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 110 CHGMDP 09
                dw      $01B5
                db      $80, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 111 CHGMDP 80
                dw      $01B5
                db      $FF, $04, $05, 5, 40, 0, 0, 0, 5, 0  ; 112 CHGMDP FF
cases_end:

                ds      $8000 - $, $FF
