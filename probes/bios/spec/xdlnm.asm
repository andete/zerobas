; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XDLNM -- docs/msx2/sub/DELLNO.md and INSLNO.md (sub-ROM $0121 and $0125, through EXTROM), docs/msx2/main/EOL.md (main
; ROM $0168): all of VRAM, in every mode.
; Each case (the table `cases`, 13 bytes): the entry (word), L, H, the mode set by the main CHGMOD, LINL40, LINLEN
; after CHGMOD (0: as set), ACPAGE, CRTCNT, CNSDFG, NAMBAS after CHGMOD (0: as set), 1 for EI. VRAM := a pattern of its
; address, all 128 KB; LINTTB[i] := $C0 + i; $FBB1, $FBCA, $FBCB := $3A, $3B, $3C; A $D3, F $D7, BC $1357, DE $9BDF.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case an 80-byte record from +3:
;   +0 A, F, +2 bit 7 IFF2 (read twice), +3 B, C, D, E, H, L, +9 CSRY, CSRX, CNSDFG, +12 LINLEN,
;   +13 $FBB1-$FBCB (27 bytes), +40 0 (6), +46 per 16 KB block of VRAM the bytes that are not the pattern's and
;   a sum that depends on their places (8 x 2 words), +78 0, $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xdlnm.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports.
;
; @cap C000
; @caplen 24B0
; @timeout 900
; @hostvram patt

CHGMOD  equ     $005F
EXTROM  equ     $015F
EOL     equ     $0168
ACPAGE  equ     $FAF6                   ; DPPAGE is the byte before it
LINLEN  equ     $F3B0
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
                ld      bc, $24B0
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
                ld      a, (cur+5)
                ld      ($F3AE), a              ; LINL40
                ld      a, 24
                ld      ($F3B1), a
                ld      a, (cur+4)
                call    CHGMOD
                di
                call    vfill
                ld      a, (cur+6)
                or      a
                jr      z, c_width
                ld      (LINLEN), a
c_width:
                ld      hl, (cur+10)
                ld      a, h
                or      l
                jr      z, c_base
                ld      ($F922), hl
c_base:
                ld      a, (cur+7)
                ld      (ACPAGE), a
                ld      a, (cur+8)
                ld      ($F3B1), a              ; CRTCNT
                ld      a, (cur+9)
                ld      ($F3DE), a              ; CNSDFG
                ld      hl, $0F0C
                ld      ($F3DC), hl
                ld      hl, LINTTB-1
                ld      (hl), $3A
                ld      a, $C0
c_links:
                inc     hl
                ld      (hl), a
                inc     a
                cp      $C0 + 24
                jr      nz, c_links
                ld      hl, $3C3B
                ld      ($FBCA), hl
                ld      a, $FF                  ; no key scan during a case
                ld      ($F3F6), a
                ld      hl, c_back
                push    hl
                ld      hl, $D3D7
                push    hl
                pop     af
                ex      af, af'
                ld      ix, (cur)
                ld      a, (cur+12)
                ld      bc, $1357
                ld      de, $9BDF
                ld      hl, (cur+2)
                or      a
                jr      z, c_di
                ex      af, af'
                ei
                jr      c_go
c_di:
                ex      af, af'
c_go:
                push    af
                ld      a, (cur)
                cp      $68
                jr      z, c_main
                pop     af
                jp      EXTROM                  ; it returns to c_back
c_main:
                pop     af
                jp      EOL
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
                ld      a, (LINLEN)
                call    one
                ld      hl, LINTTB-1
                ld      bc, 27
                ldir
                xor     a
                ld      b, 6
c_pad:
                call    one
                djnz    c_pad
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
                dw      $0121
                db      5, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 0 DELLNO SCREEN 0
                dw      $0121
                db      5, 1, 1, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 1 DELLNO SCREEN 1
                dw      $0121
                db      5, 1, 2, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 2 DELLNO SCREEN 2
                dw      $0121
                db      5, 1, 3, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 3 DELLNO SCREEN 3
                dw      $0121
                db      5, 1, 4, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 4 DELLNO SCREEN 4
                dw      $0121
                db      5, 1, 5, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 5 DELLNO SCREEN 5
                dw      $0121
                db      5, 1, 6, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 6 DELLNO SCREEN 6
                dw      $0121
                db      5, 1, 7, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 7 DELLNO SCREEN 7
                dw      $0121
                db      5, 1, 8, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 8 DELLNO SCREEN 8
                dw      $0121
                db      5, 1, 0, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 9 DELLNO SCREEN 0 ACPAGE 1
                dw      $0121
                db      5, 1, 1, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 10 DELLNO SCREEN 1 ACPAGE 1
                dw      $0121
                db      5, 1, 2, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 11 DELLNO SCREEN 2 ACPAGE 1
                dw      $0121
                db      5, 1, 3, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 12 DELLNO SCREEN 3 ACPAGE 1
                dw      $0121
                db      5, 1, 4, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 13 DELLNO SCREEN 4 ACPAGE 1
                dw      $0121
                db      5, 1, 5, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 14 DELLNO SCREEN 5 ACPAGE 1
                dw      $0121
                db      5, 1, 6, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 15 DELLNO SCREEN 6 ACPAGE 1
                dw      $0121
                db      5, 1, 7, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 16 DELLNO SCREEN 7 ACPAGE 1
                dw      $0121
                db      5, 1, 8, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 17 DELLNO SCREEN 8 ACPAGE 1
                dw      $0121
                db      5, 1, 0, 80, 0, 0, 24, $00
                dw      $0000
                db      0  ; 18 DELLNO width 80
                dw      $0121
                db      5, 1, 0, 80, 0, 1, 24, $00
                dw      $0000
                db      0  ; 19 DELLNO width 80 ACPAGE 1
                dw      $0121
                db      5, 1, 0, 37, 0, 0, 24, $00
                dw      $0000
                db      0  ; 20 DELLNO width 37
                dw      $0121
                db      0, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 21 DELLNO SCREEN 0 L 0
                dw      $0121
                db      0, 1, 1, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 22 DELLNO SCREEN 1 L 0
                dw      $0121
                db      0, 1, 5, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 23 DELLNO SCREEN 5 L 0
                dw      $0121
                db      0, 1, 0, 80, 0, 0, 24, $00
                dw      $0000
                db      0  ; 24 DELLNO width 80 L 0
                dw      $0121
                db      24, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 25 DELLNO L 24
                dw      $0121
                db      25, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 26 DELLNO L 25
                dw      $0121
                db      25, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      1  ; 27 DELLNO L 25 EI
                dw      $0121
                db      5, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      1  ; 28 DELLNO EI
                dw      $0121
                db      5, 1, 0, 40, 0, 0, 26, $00
                dw      $0000
                db      0  ; 29 DELLNO CRTCNT 26
                dw      $0121
                db      5, 1, 0, 40, 0, 0, 24, $FF
                dw      $0000
                db      0  ; 30 DELLNO keys FF
                dw      $0121
                db      5, 1, 0, 40, 0, 0, 24, $02
                dw      $0000
                db      0  ; 31 DELLNO keys 02
                dw      $0121
                db      5, 1, 0, 40, 0, 0, 24, $80
                dw      $0000
                db      0  ; 32 DELLNO keys 80
                dw      $0121
                db      5, 1, 5, 40, 80, 0, 24, $00
                dw      $0000
                db      0  ; 33 DELLNO SCREEN 5 LINLEN 80
                dw      $0121
                db      5, 1, 1, 40, 40, 0, 24, $00
                dw      $0000
                db      0  ; 34 DELLNO SCREEN 1 LINLEN 40
                dw      $0121
                db      5, 1, 0, 40, 0, 0, 24, $00
                dw      $3E00
                db      0  ; 35 DELLNO SCREEN 0 NAMBAS 3E00
                dw      $0121
                db      5, 1, 5, 40, 0, 0, 24, $00
                dw      $7F00
                db      0  ; 36 DELLNO SCREEN 5 NAMBAS 7F00
                dw      $0125
                db      5, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 37 INSLNO SCREEN 0
                dw      $0125
                db      5, 1, 1, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 38 INSLNO SCREEN 1
                dw      $0125
                db      5, 1, 2, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 39 INSLNO SCREEN 2
                dw      $0125
                db      5, 1, 3, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 40 INSLNO SCREEN 3
                dw      $0125
                db      5, 1, 4, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 41 INSLNO SCREEN 4
                dw      $0125
                db      5, 1, 5, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 42 INSLNO SCREEN 5
                dw      $0125
                db      5, 1, 6, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 43 INSLNO SCREEN 6
                dw      $0125
                db      5, 1, 7, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 44 INSLNO SCREEN 7
                dw      $0125
                db      5, 1, 8, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 45 INSLNO SCREEN 8
                dw      $0125
                db      5, 1, 0, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 46 INSLNO SCREEN 0 ACPAGE 1
                dw      $0125
                db      5, 1, 1, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 47 INSLNO SCREEN 1 ACPAGE 1
                dw      $0125
                db      5, 1, 2, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 48 INSLNO SCREEN 2 ACPAGE 1
                dw      $0125
                db      5, 1, 3, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 49 INSLNO SCREEN 3 ACPAGE 1
                dw      $0125
                db      5, 1, 4, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 50 INSLNO SCREEN 4 ACPAGE 1
                dw      $0125
                db      5, 1, 5, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 51 INSLNO SCREEN 5 ACPAGE 1
                dw      $0125
                db      5, 1, 6, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 52 INSLNO SCREEN 6 ACPAGE 1
                dw      $0125
                db      5, 1, 7, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 53 INSLNO SCREEN 7 ACPAGE 1
                dw      $0125
                db      5, 1, 8, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 54 INSLNO SCREEN 8 ACPAGE 1
                dw      $0125
                db      5, 1, 0, 80, 0, 0, 24, $00
                dw      $0000
                db      0  ; 55 INSLNO width 80
                dw      $0125
                db      5, 1, 0, 80, 0, 1, 24, $00
                dw      $0000
                db      0  ; 56 INSLNO width 80 ACPAGE 1
                dw      $0125
                db      5, 1, 0, 37, 0, 0, 24, $00
                dw      $0000
                db      0  ; 57 INSLNO width 37
                dw      $0125
                db      0, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 58 INSLNO SCREEN 0 L 0
                dw      $0125
                db      0, 1, 1, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 59 INSLNO SCREEN 1 L 0
                dw      $0125
                db      0, 1, 5, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 60 INSLNO SCREEN 5 L 0
                dw      $0125
                db      0, 1, 0, 80, 0, 0, 24, $00
                dw      $0000
                db      0  ; 61 INSLNO width 80 L 0
                dw      $0125
                db      24, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 62 INSLNO L 24
                dw      $0125
                db      25, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 63 INSLNO L 25
                dw      $0125
                db      25, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      1  ; 64 INSLNO L 25 EI
                dw      $0125
                db      5, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      1  ; 65 INSLNO EI
                dw      $0125
                db      5, 1, 0, 40, 0, 0, 26, $00
                dw      $0000
                db      0  ; 66 INSLNO CRTCNT 26
                dw      $0125
                db      5, 1, 0, 40, 0, 0, 24, $FF
                dw      $0000
                db      0  ; 67 INSLNO keys FF
                dw      $0125
                db      5, 1, 0, 40, 0, 0, 24, $02
                dw      $0000
                db      0  ; 68 INSLNO keys 02
                dw      $0125
                db      5, 1, 0, 40, 0, 0, 24, $80
                dw      $0000
                db      0  ; 69 INSLNO keys 80
                dw      $0125
                db      5, 1, 5, 40, 80, 0, 24, $00
                dw      $0000
                db      0  ; 70 INSLNO SCREEN 5 LINLEN 80
                dw      $0125
                db      5, 1, 1, 40, 40, 0, 24, $00
                dw      $0000
                db      0  ; 71 INSLNO SCREEN 1 LINLEN 40
                dw      $0125
                db      5, 1, 0, 40, 0, 0, 24, $00
                dw      $3E00
                db      0  ; 72 INSLNO SCREEN 0 NAMBAS 3E00
                dw      $0125
                db      5, 1, 5, 40, 0, 0, 24, $00
                dw      $7F00
                db      0  ; 73 INSLNO SCREEN 5 NAMBAS 7F00
                dw      $0168
                db      5, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 74 EOL SCREEN 0
                dw      $0168
                db      5, 1, 1, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 75 EOL SCREEN 1
                dw      $0168
                db      5, 1, 2, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 76 EOL SCREEN 2
                dw      $0168
                db      5, 1, 3, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 77 EOL SCREEN 3
                dw      $0168
                db      5, 1, 4, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 78 EOL SCREEN 4
                dw      $0168
                db      5, 1, 5, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 79 EOL SCREEN 5
                dw      $0168
                db      5, 1, 6, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 80 EOL SCREEN 6
                dw      $0168
                db      5, 1, 7, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 81 EOL SCREEN 7
                dw      $0168
                db      5, 1, 8, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 82 EOL SCREEN 8
                dw      $0168
                db      5, 1, 0, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 83 EOL SCREEN 0 ACPAGE 1
                dw      $0168
                db      5, 1, 1, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 84 EOL SCREEN 1 ACPAGE 1
                dw      $0168
                db      5, 1, 2, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 85 EOL SCREEN 2 ACPAGE 1
                dw      $0168
                db      5, 1, 3, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 86 EOL SCREEN 3 ACPAGE 1
                dw      $0168
                db      5, 1, 4, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 87 EOL SCREEN 4 ACPAGE 1
                dw      $0168
                db      5, 1, 5, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 88 EOL SCREEN 5 ACPAGE 1
                dw      $0168
                db      5, 1, 6, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 89 EOL SCREEN 6 ACPAGE 1
                dw      $0168
                db      5, 1, 7, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 90 EOL SCREEN 7 ACPAGE 1
                dw      $0168
                db      5, 1, 8, 40, 0, 1, 24, $00
                dw      $0000
                db      0  ; 91 EOL SCREEN 8 ACPAGE 1
                dw      $0168
                db      5, 1, 0, 80, 0, 0, 24, $00
                dw      $0000
                db      0  ; 92 EOL width 80
                dw      $0168
                db      5, 1, 0, 80, 0, 1, 24, $00
                dw      $0000
                db      0  ; 93 EOL width 80 ACPAGE 1
                dw      $0168
                db      5, 1, 0, 37, 0, 0, 24, $00
                dw      $0000
                db      0  ; 94 EOL width 37
                dw      $0168
                db      0, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 95 EOL SCREEN 0 L 0
                dw      $0168
                db      0, 1, 1, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 96 EOL SCREEN 1 L 0
                dw      $0168
                db      0, 1, 5, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 97 EOL SCREEN 5 L 0
                dw      $0168
                db      0, 1, 0, 80, 0, 0, 24, $00
                dw      $0000
                db      0  ; 98 EOL width 80 L 0
                dw      $0168
                db      24, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 99 EOL L 24
                dw      $0168
                db      25, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 100 EOL L 25
                dw      $0168
                db      25, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      1  ; 101 EOL L 25 EI
                dw      $0168
                db      5, 1, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      1  ; 102 EOL EI
                dw      $0168
                db      5, 1, 0, 40, 0, 0, 26, $00
                dw      $0000
                db      0  ; 103 EOL CRTCNT 26
                dw      $0168
                db      5, 1, 0, 40, 0, 0, 24, $FF
                dw      $0000
                db      0  ; 104 EOL keys FF
                dw      $0168
                db      5, 1, 0, 40, 0, 0, 24, $02
                dw      $0000
                db      0  ; 105 EOL keys 02
                dw      $0168
                db      5, 1, 0, 40, 0, 0, 24, $80
                dw      $0000
                db      0  ; 106 EOL keys 80
                dw      $0168
                db      5, 1, 5, 40, 80, 0, 24, $00
                dw      $0000
                db      0  ; 107 EOL SCREEN 5 LINLEN 80
                dw      $0168
                db      5, 1, 1, 40, 40, 0, 24, $00
                dw      $0000
                db      0  ; 108 EOL SCREEN 1 LINLEN 40
                dw      $0168
                db      5, 1, 0, 40, 0, 0, 24, $00
                dw      $3E00
                db      0  ; 109 EOL SCREEN 0 NAMBAS 3E00
                dw      $0168
                db      5, 1, 5, 40, 0, 0, 24, $00
                dw      $7F00
                db      0  ; 110 EOL SCREEN 5 NAMBAS 7F00
                dw      $0168
                db      5, 0, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 111 EOL H 0
                dw      $0168
                db      5, 20, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 112 EOL H 20
                dw      $0168
                db      5, 40, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 113 EOL H 40
                dw      $0168
                db      5, 41, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 114 EOL H 41
                dw      $0168
                db      5, 42, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 115 EOL H 42
                dw      $0168
                db      5, 255, 0, 40, 0, 0, 24, $00
                dw      $0000
                db      0  ; 116 EOL H 255
cases_end:

                ds      $8000 - $, $FF
