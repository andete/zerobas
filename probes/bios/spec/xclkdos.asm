; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XCLKDOS -- the BDOS date and time functions on a machine with a clock chip, through $F37D: disk/docs/bdos/GDATE.md,
; SDATE.md, GTIME.md, STIME.md. The probe sets the chip itself (ports $B4 / $B5), makes one call, and reads the chip back.
; Record (64 bytes per case, from CAP): +0 A, +1 F, +2 BC, +4 DE, +6 HL (low byte first), +8 the chip's block 0 registers
;   0-12 after the call, +21 its mode register, the rest 0.
; Cases (P: preset 1 = 2026-11-23 12:34:56, 2 = 1999-12-31 23:59:58 then 3 s, 3 = month 0 day 0, 4 = 21:43:57 on
; 2026-11-23, 5 = 1980-02-30, 0 = as it is; the function; DE; HL):
;   see `cases` below. Case 18 writes a file (FMAKE, WRSEQ); its DE and HL are the FCB's date (+20) and time (+22).
; On our own MSX2 machines H.STKE comes before H.RUNC, where the disk ROM lays $F37D: their side of a run is not a reading.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xclkdos.asm --row msx2all
; CLEAN-ROOM: 100% own code; published BDOS functions, the clock chip's ports, published work-area cells.
;
; @disk empty
; @type-at 20 \r
; @cap A000
; @caplen 4C0
; @timeout 60

BDOS    equ     $F37D
EXPTBL  equ     $FCC1
H_STKE  equ     $FEDA
DONE    equ     $A000
CAP     equ     $A001
ptr     equ     $B200
tptr    equ     $B202
rgs     equ     $B204                   ; AF, BC, DE, HL
fcb     equ     $B210

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, 21*64-1
                ld      (hl), 0
                ldir
                in      a, ($A8)            ; our slot ID (page 1), for the RST 30h call in H.STKE
                rrca
                rrca
                and     3
                ld      c, a
                ld      hl, EXPTBL
                add     a, l
                ld      l, a
                ld      a, (hl)
                and     $80
                jr      z, plain
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a, (hl)
                rrca
                rrca
                and     3
                rlca
                rlca
                or      c
                or      $80
                ld      c, a
plain:
                ld      a, $F7              ; RST 30h, slot, address, RET
                ld      (H_STKE), a
                ld      a, c
                ld      (H_STKE+1), a
                ld      hl, stke
                ld      (H_STKE+2), hl
                ld      a, $C9
                ld      (H_STKE+4), a
                ret

stke:
                ld      a, $C9
                ld      (H_STKE), a         ; once
                ld      hl, CAP
                ld      (ptr), hl
                ld      hl, cases
                ld      (tptr), hl
nxt:
                ld      hl, (tptr)
                ld      a, (hl)
                cp      $FF
                jp      z, fin
                inc     hl
                call    preset
                ld      c, (hl)
                inc     hl
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                ld      a, (hl)
                inc     hl
                ld      b, (hl)
                inc     hl
                ld      (tptr), hl
                ld      l, a
                ld      h, b
                push    hl
                pop     hl
                ld      a, c
                cp      $16
                jr      z, file
                di
                call    BDOS
                jr      done1
file:
                ld      hl, fcb0
                ld      de, fcb
                ld      bc, 37
                ldir
                ld      de, fcb
                ld      c, $16
                call    BDOS                ; FMAKE
                ld      de, fcb
                ld      c, $15
                call    BDOS                ; WRSEQ: one record
                ld      de, (fcb + 20)
                ld      hl, (fcb + 22)
done1:
                ld      (rgs + 6), hl
                ld      (rgs + 4), de
                ld      (rgs + 2), bc
                push    af
                pop     hl
                ld      a, h
                ld      h, l
                ld      l, a
                ld      (rgs), hl           ; A, F
                di
                ld      de, (ptr)
                ld      hl, rgs
                ld      bc, 8
                ldir
                ld      a, $0D              ; the mode, then block 0 with the clock running
                out     ($B4), a
                in      a, ($B5)
                and     $0F
                ld      (rgs), a
                ld      a, 8
                out     ($B5), a
                ld      c, 0
rdc:
                ld      a, c
                out     ($B4), a
                in      a, ($B5)
                and     $0F
                ld      (de), a
                inc     de
                inc     c
                ld      a, c
                cp      13
                jr      nz, rdc
                ld      a, (rgs)
                ld      (de), a
                inc     de
                ld      hl, 42              ; the rest of the record stays 0
                add     hl, de
                ld      (ptr), hl
                jp      nxt
fin:
                ld      a, $A5
                ld      (DONE), a
halt_lp:
                jr      halt_lp

; preset -- the chip to preset A (0: untouched). Keeps HL.
preset:
                or      a
                ret     z
                push    hl
                push    af
                ld      hl, presets - 13
                ld      de, 13
pr1:
                add     hl, de
                dec     a
                jr      nz, pr1
                ld      a, $0D
                out     ($B4), a
                xor     a
                out     ($B5), a            ; block 0, stopped
                ld      a, $0F
                out     ($B4), a
                ld      a, 3
                out     ($B5), a            ; the dividers and the alarm reset
                ld      c, 0
pr2:
                ld      a, c
                out     ($B4), a
                ld      a, (hl)
                out     ($B5), a
                inc     hl
                inc     c
                ld      a, c
                cp      13
                jr      nz, pr2
                ld      a, $0D
                out     ($B4), a
                ld      a, 9                ; block 1: 24 hours, the leap-year count 2 (2026: 46 and 3)
                out     ($B5), a
                ld      a, $0A
                out     ($B4), a
                ld      a, 1
                out     ($B5), a
                pop     af
                push    af
                ld      b, a
                ld      a, $0B
                out     ($B4), a
                ld      a, 2
                bit     0, b
                jr      nz, pr3
                ld      a, 3                ; 1999: 19 and 3; preset 4's date is preset 1's
                bit     2, b
                jr      z, pr3
                ld      a, 2
pr3:
                out     ($B5), a
                ld      a, $0D
                out     ($B4), a
                ld      a, 8
                out     ($B5), a            ; block 0, running
                pop     af
                cp      2
                jr      nz, prx
                ei                          ; preset 2: past midnight
                ld      b, 180
prw:
                halt
                djnz    prw
                di
prx:
                pop     hl
                ret

; registers 0-12: seconds, minutes, hours (low digit first), the weekday, day, month, year - 1980
presets:
                db      6,5, 4,3, 2,1, 1, 3,2, 1,1, 6,4
                db      8,5, 9,5, 3,2, 5, 1,3, 2,1, 9,1
                db      0,0, 0,0, 0,0, 0, 0,0, 0,0, 0,0
                db      7,5, 3,4, 1,2, 1, 3,2, 1,1, 6,4
                db      0,0, 0,0, 0,0, 6, 0,3, 2,0, 0,0

fcb0:           db      0, "XCLK    TMP"
                ds      25, 0

cases:
                db      0, $2A              ; 0: GDATE, the chip as the start-up left it
                dw      0, 0
                db      0, $2C              ; 1: GTIME
                dw      0, 0
                db      1, $2A              ; 2: GDATE
                dw      0, 0
                db      1, $2C              ; 3: GTIME
                dw      0, 0
                db      1, $2B              ; 4: SDATE 2001-02-28 (a Wednesday)
                dw      $021C, 2001
                db      0, $2A              ; 5: GDATE
                dw      0, 0
                db      1, $2D              ; 6: STIME 21:43:05.50
                dw      $0532, $152B
                db      0, $2C              ; 7: GTIME
                dw      0, 0
                db      1, $2B              ; 8: SDATE, month 13
                dw      $0D01, 2001
                db      0, $2A              ; 9: GDATE
                dw      0, 0
                db      1, $2D              ; 10: STIME, hour 24
                dw      0, $1800
                db      0, $2C              ; 11: GTIME
                dw      0, 0
                db      2, $2A              ; 12: GDATE after midnight
                dw      0, 0
                db      0, $2C              ; 13: GTIME
                dw      0, 0
                db      3, $2A              ; 14: GDATE, month 0 day 0 in the chip
                dw      0, 0
                db      5, $2A              ; 15: GDATE, 1980-02-30 in the chip
                dw      0, 0
                db      1, $2B              ; 16: SDATE 2085-06-15
                dw      $060F, 2085
                db      0, $2A              ; 17: GDATE
                dw      0, 0
                db      4, $16              ; 18: a file written: its date and time words
                dw      0, 0
                db      $FF

                ds      $8000 - $, $FF
