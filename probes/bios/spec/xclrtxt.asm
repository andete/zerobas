; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XCLRTXT -- docs/msx2/sub/CLRTXT.md: the sub-ROM's entry at $0119, through EXTROM.
; Each case (the table `cases`, 13 bytes): NAMBAS after CHGMOD (0: as set), TXTNAM, T32NAM, GRPNAM and MLTNAM after
; CHGMOD (0: as they were), the mode set by the main CHGMOD, LINL40, LINL32, LINLEN after CHGMOD (0: as set), CRTCNT,
; CNSDFG, ACPAGE, SCRMOD, 1 for EI. VRAM := $5A, all 128 KB; CSRY, CSRX 10, 12; LINTTB $A5; BC $1357, DE $9BDF,
; HL $2468, F $D7 at the call.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case an 80-byte record from +3:
;   +0 A, F, +2 bit 7 IFF2 (read twice), +3 B, C, D, E, H, L (with the key line A, F and these 0),
;   +9 CSRY, CSRX, CNSDFG, SCRMOD, LINLEN, CRTCNT,
;   +15 LINTTB (24 bytes), +39 per 16 KB block of VRAM the bytes that are not $5A and a sum that depends on their
;   places (8 x 2 words; in SCREEN 0 and 1 without the 2048 bytes at CGPBAS), +71 8 bytes of VRAM at NAMBAS, +79 $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xclrtxt.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports.
;
; @cap C000
; @caplen 1880
; @timeout 900
; @hostvram 5A cnt sum

CHGMOD  equ     $005F
EXTROM  equ     $015F
CGPBAS  equ     $F924
ACPAGE  equ     $FAF6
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
LINTTB  equ     $FBB2
BOOT    equ     $EB00                   ; $F380-$F3F5 of the boot

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $28E0
                ld      (hl), 0
                ldir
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
                ld      bc, 13
                ldir
                ld      (tp), hl
                call    restore
                ld      hl, (cur+5)
                ld      ($F3AE), hl             ; LINL40, LINL32
                ld      a, 24
                ld      ($F3B1), a
                ld      a, (cur+4)
                call    CHGMOD
                di
                call    vfill
                ld      hl, (cur)
                ld      a, h
                or      l
                jr      z, c_base
                ld      ($F922), hl             ; NAMBAS
c_base:
                ld      hl, (cur+2)
                ld      a, h
                or      l
                jr      z, c_cells
                ld      ($F3B3), hl
                ld      ($F3BD), hl
                ld      ($F3C7), hl
                ld      ($F3D1), hl
c_cells:
                ld      a, (cur+7)
                or      a
                jr      z, c_width
                ld      ($F3B0), a
c_width:
                ld      a, (cur+8)
                ld      ($F3B1), a              ; CRTCNT
                ld      a, (cur+9)
                ld      ($F3DE), a              ; CNSDFG
                ld      a, (cur+10)
                ld      (ACPAGE), a
                ld      a, (cur+11)
                ld      (SCRMOD), a
                ld      hl, $0C0A
                ld      ($F3DC), hl
                ld      hl, LINTTB
                ld      b, 24
c_links:
                ld      (hl), $A5
                inc     hl
                djnz    c_links
                ld      a, $FF                  ; no key scan during a case
                ld      ($F3F6), a
                ld      hl, c_back
                push    hl
                ld      hl, $FFD7
                push    hl
                pop     af
                ex      af, af'
                ld      ix, $0119
                ld      a, (cur+12)
                ld      bc, $1357
                ld      de, $9BDF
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
                ld      a, (cur+9)              ; with the key line the registers are scratch
                or      a
                jr      z, c_regs
                ld      hl, 0
                ld      (rAF), hl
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
                ld      hl, $F3DC
                ld      bc, 3
                ldir
                ld      a, (SCRMOD)
                call    one
                ld      hl, $F3B0
                ldi
                ldi
                ld      hl, LINTTB
                ld      bc, 24
                ldir
                call    vsum
                ld      hl, ($F922)
                call    peek4
                ld      hl, ($F922)
                ld      bc, 4
                add     hl, bc
                call    peek4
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

; 4 bytes of VRAM at HL to DE on
peek4:
                ld      a, h
                rlca
                rlca
                and     3
                res     7, h
                res     6, h
                call    vaddr
                ld      b, 4
p4_l:
                nop
                nop
                nop
                in      a, ($98)
                call    one
                djnz    p4_l
                ret

; VRAM := $5A, all 128 KB
vfill:
                ld      c, 0
f_block:
                ld      hl, $4000
                ld      a, c
                call    vaddr
                ld      hl, $4000
f_byte:
                ld      a, $5A
                out     ($98), a
                dec     hl
                ld      a, h
                or      l
                jr      nz, f_byte
                inc     c
                ld      a, c
                cp      8
                jr      nz, f_block
f_end:
                xor     a
                ld      hl, 0
                jr      vaddr

; per 16 KB block the count and the sum to DE on
vsum:
                ld      c, 0
v_block:
                push    de
                ld      hl, 0
                ld      (cnt), hl
                ld      (sum), hl
v_sum:
                ld      a, c
                call    vaddr
                ld      hl, 0
v_byte:
                in      a, ($98)
                ld      b, a
                ld      a, c
                or      a
                jr      nz, v_count
                ld      a, (SCRMOD)
                cp      2
                jr      nc, v_count
                push    hl                      ; the font is left out
                ld      de, (CGPBAS)
                or      a
                sbc     hl, de
                ld      a, h
                pop     hl
                cp      8
                jr      c, v_next
v_count:
                push    hl
                ld      a, b
                cp      $5A
                jr      z, v_same
                ld      hl, (cnt)
                inc     hl
                ld      (cnt), hl
v_same:
                ld      hl, (sum)
                add     hl, hl
                jr      nc, v_nc
                inc     hl
v_nc:
                ld      e, b
                ld      d, 0
                add     hl, de
                pop     de                      ; the address, mixed in: runs of one byte
                ld      a, l                    ; would cancel out otherwise
                xor     e
                ld      l, a
                ld      a, h
                xor     d
                ld      h, a
                ld      (sum), hl
                ex      de, hl
v_next:
                inc     hl
                bit     6, h
                jr      z, v_byte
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

cases:
                dw      $0000, $0000
                db      0, 40, 32, 0, 24, $00, 0, 0, 0  ; 0 SCREEN 0
                dw      $0000, $0000
                db      0, 40, 32, 0, 24, $FF, 0, 0, 0  ; 1 SCREEN 0 keys
                dw      $0000, $0000
                db      0, 40, 32, 0, 24, $00, 0, 0, 1  ; 2 SCREEN 0 EI
                dw      $0000, $0000
                db      0, 40, 32, 0, 24, $FF, 0, 0, 1  ; 3 SCREEN 0 keys EI
                dw      $0000, $0000
                db      1, 40, 32, 0, 24, $00, 0, 1, 0  ; 4 SCREEN 1
                dw      $0000, $0000
                db      1, 40, 32, 0, 24, $FF, 0, 1, 0  ; 5 SCREEN 1 keys
                dw      $0000, $0000
                db      1, 40, 32, 0, 24, $00, 0, 1, 1  ; 6 SCREEN 1 EI
                dw      $0000, $0000
                db      1, 40, 32, 0, 24, $FF, 0, 1, 1  ; 7 SCREEN 1 keys EI
                dw      $0000, $0000
                db      2, 40, 32, 0, 24, $00, 0, 2, 0  ; 8 SCREEN 2
                dw      $0000, $0000
                db      2, 40, 32, 0, 24, $FF, 0, 2, 0  ; 9 SCREEN 2 keys
                dw      $0000, $0000
                db      2, 40, 32, 0, 24, $00, 0, 2, 1  ; 10 SCREEN 2 EI
                dw      $0000, $0000
                db      2, 40, 32, 0, 24, $FF, 0, 2, 1  ; 11 SCREEN 2 keys EI
                dw      $0000, $0000
                db      3, 40, 32, 0, 24, $00, 0, 3, 0  ; 12 SCREEN 3
                dw      $0000, $0000
                db      3, 40, 32, 0, 24, $FF, 0, 3, 0  ; 13 SCREEN 3 keys
                dw      $0000, $0000
                db      3, 40, 32, 0, 24, $00, 0, 3, 1  ; 14 SCREEN 3 EI
                dw      $0000, $0000
                db      3, 40, 32, 0, 24, $FF, 0, 3, 1  ; 15 SCREEN 3 keys EI
                dw      $0000, $0000
                db      4, 40, 32, 0, 24, $00, 0, 4, 0  ; 16 SCREEN 4
                dw      $0000, $0000
                db      4, 40, 32, 0, 24, $FF, 0, 4, 0  ; 17 SCREEN 4 keys
                dw      $0000, $0000
                db      4, 40, 32, 0, 24, $00, 0, 4, 1  ; 18 SCREEN 4 EI
                dw      $0000, $0000
                db      4, 40, 32, 0, 24, $FF, 0, 4, 1  ; 19 SCREEN 4 keys EI
                dw      $0000, $0000
                db      5, 40, 32, 0, 24, $00, 0, 5, 0  ; 20 SCREEN 5
                dw      $0000, $0000
                db      5, 40, 32, 0, 24, $FF, 0, 5, 0  ; 21 SCREEN 5 keys
                dw      $0000, $0000
                db      5, 40, 32, 0, 24, $00, 0, 5, 1  ; 22 SCREEN 5 EI
                dw      $0000, $0000
                db      5, 40, 32, 0, 24, $FF, 0, 5, 1  ; 23 SCREEN 5 keys EI
                dw      $0000, $0000
                db      6, 40, 32, 0, 24, $00, 0, 6, 0  ; 24 SCREEN 6
                dw      $0000, $0000
                db      6, 40, 32, 0, 24, $FF, 0, 6, 0  ; 25 SCREEN 6 keys
                dw      $0000, $0000
                db      6, 40, 32, 0, 24, $00, 0, 6, 1  ; 26 SCREEN 6 EI
                dw      $0000, $0000
                db      6, 40, 32, 0, 24, $FF, 0, 6, 1  ; 27 SCREEN 6 keys EI
                dw      $0000, $0000
                db      7, 40, 32, 0, 24, $00, 0, 7, 0  ; 28 SCREEN 7
                dw      $0000, $0000
                db      7, 40, 32, 0, 24, $FF, 0, 7, 0  ; 29 SCREEN 7 keys
                dw      $0000, $0000
                db      7, 40, 32, 0, 24, $00, 0, 7, 1  ; 30 SCREEN 7 EI
                dw      $0000, $0000
                db      7, 40, 32, 0, 24, $FF, 0, 7, 1  ; 31 SCREEN 7 keys EI
                dw      $0000, $0000
                db      8, 40, 32, 0, 24, $00, 0, 8, 0  ; 32 SCREEN 8
                dw      $0000, $0000
                db      8, 40, 32, 0, 24, $FF, 0, 8, 0  ; 33 SCREEN 8 keys
                dw      $0000, $0000
                db      8, 40, 32, 0, 24, $00, 0, 8, 1  ; 34 SCREEN 8 EI
                dw      $0000, $0000
                db      8, 40, 32, 0, 24, $FF, 0, 8, 1  ; 35 SCREEN 8 keys EI
                dw      $0000, $0000
                db      0, 80, 32, 0, 24, $00, 0, 0, 0  ; 36 SCREEN 0 width 80
                dw      $0000, $0000
                db      0, 41, 32, 0, 24, $00, 0, 0, 0  ; 37 SCREEN 0 width 41
                dw      $0000, $0000
                db      0, 37, 32, 0, 24, $00, 0, 0, 0  ; 38 SCREEN 0 width 37
                dw      $0000, $0000
                db      1, 40, 20, 0, 24, $00, 0, 1, 0  ; 39 SCREEN 1 width 20
                dw      $0000, $0000
                db      0, 80, 32, 0, 24, $FF, 0, 0, 0  ; 40 SCREEN 0 width 80 keys
                dw      $0000, $0000
                db      0, 41, 32, 0, 24, $FF, 0, 0, 0  ; 41 SCREEN 0 width 41 keys
                dw      $0000, $0000
                db      0, 37, 32, 0, 24, $FF, 0, 0, 0  ; 42 SCREEN 0 width 37 keys
                dw      $0000, $0000
                db      1, 40, 20, 0, 24, $FF, 0, 1, 0  ; 43 SCREEN 1 width 20 keys
                dw      $0000, $0000
                db      0, 40, 32, 0, 24, $01, 0, 0, 0  ; 44 SCREEN 0 keys 01
                dw      $0000, $0000
                db      0, 40, 32, 80, 24, $00, 0, 0, 0  ; 45 SCREEN 0 LINLEN 80 after
                dw      $0000, $0000
                db      0, 80, 32, 40, 24, $00, 0, 0, 0  ; 46 SCREEN 0 width 80, LINLEN 40 after
                dw      $0000, $0000
                db      1, 40, 32, 80, 24, $00, 0, 1, 0  ; 47 SCREEN 1 LINLEN 80
                dw      $0000, $0000
                db      5, 40, 32, 80, 24, $00, 0, 5, 0  ; 48 SCREEN 5 LINLEN 80
                dw      $0000, $0000
                db      0, 40, 32, 0, 13, $00, 0, 0, 0  ; 49 SCREEN 0 CRTCNT 13
                dw      $0000, $0000
                db      0, 40, 32, 0, 26, $00, 0, 0, 0  ; 50 SCREEN 0 CRTCNT 26
                dw      $0000, $0000
                db      0, 40, 32, 0, 13, $FF, 0, 0, 0  ; 51 SCREEN 0 CRTCNT 13 keys
                dw      $0000, $0000
                db      1, 40, 32, 0, 13, $00, 0, 1, 0  ; 52 SCREEN 1 CRTCNT 13
                dw      $0000, $0000
                db      1, 40, 32, 0, 26, $00, 0, 1, 0  ; 53 SCREEN 1 CRTCNT 26
                dw      $0000, $0000
                db      1, 40, 32, 0, 13, $FF, 0, 1, 0  ; 54 SCREEN 1 CRTCNT 13 keys
                dw      $0000, $0000
                db      5, 40, 32, 0, 13, $00, 0, 5, 0  ; 55 SCREEN 5 CRTCNT 13
                dw      $0000, $0000
                db      5, 40, 32, 0, 26, $00, 0, 5, 0  ; 56 SCREEN 5 CRTCNT 26
                dw      $0000, $0000
                db      5, 40, 32, 0, 13, $FF, 0, 5, 0  ; 57 SCREEN 5 CRTCNT 13 keys
                dw      $2C00, $0000
                db      0, 40, 32, 0, 24, $00, 0, 0, 0  ; 58 SCREEN 0 NAMBAS 2C00
                dw      $2C00, $0000
                db      1, 40, 32, 0, 24, $00, 0, 1, 0  ; 59 SCREEN 1 NAMBAS 2C00
                dw      $2C00, $0000
                db      2, 40, 32, 0, 24, $00, 0, 2, 0  ; 60 SCREEN 2 NAMBAS 2C00
                dw      $2C00, $0000
                db      3, 40, 32, 0, 24, $00, 0, 3, 0  ; 61 SCREEN 3 NAMBAS 2C00
                dw      $2C00, $0000
                db      4, 40, 32, 0, 24, $00, 0, 4, 0  ; 62 SCREEN 4 NAMBAS 2C00
                dw      $2C00, $0000
                db      5, 40, 32, 0, 24, $00, 0, 5, 0  ; 63 SCREEN 5 NAMBAS 2C00
                dw      $2C00, $0000
                db      8, 40, 32, 0, 24, $00, 0, 8, 0  ; 64 SCREEN 8 NAMBAS 2C00
                dw      $0000, $2C00
                db      0, 40, 32, 0, 24, $00, 0, 0, 0  ; 65 SCREEN 0 TXTNAM-MLTNAM 2C00
                dw      $0000, $2C00
                db      1, 40, 32, 0, 24, $00, 0, 1, 0  ; 66 SCREEN 1 TXTNAM-MLTNAM 2C00
                dw      $0000, $2C00
                db      2, 40, 32, 0, 24, $00, 0, 2, 0  ; 67 SCREEN 2 TXTNAM-MLTNAM 2C00
                dw      $7F00, $0000
                db      5, 40, 32, 0, 24, $00, 0, 5, 0  ; 68 SCREEN 5 NAMBAS 7F00
                dw      $7F00, $0000
                db      1, 40, 32, 0, 24, $00, 0, 1, 0  ; 69 SCREEN 1 NAMBAS 7F00
                dw      $0000, $0000
                db      0, 40, 32, 0, 24, $00, 1, 0, 0  ; 70 SCREEN 0 ACPAGE 1
                dw      $0000, $0000
                db      1, 40, 32, 0, 24, $00, 1, 1, 0  ; 71 SCREEN 1 ACPAGE 1
                dw      $0000, $0000
                db      2, 40, 32, 0, 24, $00, 1, 2, 0  ; 72 SCREEN 2 ACPAGE 1
                dw      $0000, $0000
                db      5, 40, 32, 0, 24, $00, 1, 5, 0  ; 73 SCREEN 5 ACPAGE 1
                dw      $0000, $0000
                db      8, 40, 32, 0, 24, $00, 1, 8, 0  ; 74 SCREEN 8 ACPAGE 1
                dw      $0000, $0000
                db      0, 40, 32, 0, 24, $00, 0, 9, 0  ; 75 SCREEN 0, SCRMOD 9
                dw      $0000, $0000
                db      5, 40, 32, 0, 24, $00, 0, 0, 0  ; 76 SCREEN 5, SCRMOD 0
                dw      $0000, $0000
                db      0, 40, 32, 0, 24, $00, 0, 5, 0  ; 77 SCREEN 0, SCRMOD 5
cases_end:

                ds      $8000 - $, $FF
