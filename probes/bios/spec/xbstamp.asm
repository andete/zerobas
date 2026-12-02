; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XBSTAMP -- D-MSX1ON2 (2026-12-02), the disk triage's file-stamp UNKNOWN (scratchpad/m1on2-triage-disk.md): after SDATE
; 2025-06-15, xbfile2's FMAKE stamped its FCB 2025-04-15 on the three MSX2s (the VG-8020 06-15), while SDATE / GDATE keep
; June (xbsys4, R-BS-DATE4). Here, for every month 1..12: SDATE 2025-m-15, then FMAKE of a new file into a cleared FCB
; -- the record's FCB +20 / +21 is the date word FMAKE stamped. XBFILE2's frame and 52-byte record (probes/bios/spec/
; xbfile2.asm), its cases replaced. The frame's variables start at $A400: 19 records fit, so months 4..12 (June last)
; and one FMAKE into a PREFILLED FCB; run 1 (months 1..12, scratchpad/AE_xbstamp_run1.out) read months 1..10.
; Cases:
;   0: SDATE 2025-04-15 (C $2B)
;   1: FMAKE M04.TXT, FCB cleared (C $16)
;   2: SDATE 2025-05-15 (C $2B)
;   3: FMAKE M05.TXT, FCB cleared (C $16)
;   4: SDATE 2025-07-15 (C $2B)
;   5: FMAKE M07.TXT, FCB cleared (C $16)
;   6: SDATE 2025-08-15 (C $2B)
;   7: FMAKE M08.TXT, FCB cleared (C $16)
;   8: SDATE 2025-09-15 (C $2B)
;   9: FMAKE M09.TXT, FCB cleared (C $16)
;   10: SDATE 2025-10-15 (C $2B)
;   11: FMAKE M10.TXT, FCB cleared (C $16)
;   12: SDATE 2025-11-15 (C $2B)
;   13: FMAKE M11.TXT, FCB cleared (C $16)
;   14: SDATE 2025-12-15 (C $2B)
;   15: FMAKE M12.TXT, FCB cleared (C $16)
;   16: SDATE 2025-06-15 (C $2B)
;   17: FMAKE M06.TXT, FCB cleared (C $16)
;   18: FMAKE P06.TXT, FCB PREFILLED with $FF at +12 .. +36 (xbfile2's mode 3), the date still 2025-06-15 (C $16)
;
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xbstamp.asm --row msx2all   (and --row disk / cf3300)
; CLEAN-ROOM: 100% own code; only published BIOS entries and work-area cells.
;
; @disk empty
; @type-at 20 \r
; @cap A000
; @caplen 03DC
; @timeout 60

CALSLT  equ     $001C
BDOS    equ     $F37D
cmode   equ     $A4F0
FCB     equ     $A600
DTAB    equ     $A800
DTA     equ     $F23D
cde     equ     $A408
chl     equ     $A40A
DRVSLT  equ     $FB22
tptr    equ     $A402
entry   equ     $A404
cb      equ     $A406
cc      equ     $A407
EXPTBL  equ     $FCC1
H_STKE  equ     $FEDA

DONE    equ     $A000           ; the capture (below HIMEM: the disk ROM's work area is live once H.STKE runs)
CAP     equ     $A001
ptr     equ     $A400
rsave   equ     $A410
buf     equ     $A412

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $23F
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
                ld      (cc), a
                inc     hl
                ld      a, (hl)             ; 0 keep, 1 name, 2 name + new, 3 name + $FF fill, 4 DE / HL
                inc     hl
                ld      (cmode), a
                cp      4
                jr      nz, notregs
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                ld      (cde), de
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                ld      (chl), de
                jr      fset
notregs:
                or      a
                jr      z, fset
                push    af
                push    hl
                ld      hl, FCB             ; clear the FCB
                ld      b, 37
fc:
                ld      (hl), 0
                inc     hl
                djnz    fc
                pop     hl
                ld      de, FCB + 1
                ld      bc, 11
                ldir
                pop     af
                cp      2
                jr      nz, not2
                ld      de, FCB + 17
                ld      bc, 11
                ldir
not2:
                cp      3
                jr      nz, fset
                push    hl
                ld      hl, FCB + 12        ; $FF at +12 .. +36
                ld      b, 25
ff1:
                ld      (hl), $FF
                inc     hl
                djnz    ff1
                pop     hl
fset:
                ld      (tptr), hl
                ld      hl, DTAB            ; the DTA: $E5 x 40
                ld      b, 40
fd:
                ld      (hl), $E5
                inc     hl
                djnz    fd
                ld      a, (DRVSLT)
                or      a
                jr      nz, go
                ld      hl, (ptr)
                ld      de, 52
                add     hl, de
                ld      (ptr), hl
                jr      nxt
go:
                ld      a, (cc)
                ld      c, a
                ld      de, FCB
                ld      a, (cmode)
                cp      4
                jr      nz, notdta
                ld      de, (cde)
                ld      hl, (chl)
notdta:
                di
                call    BDOS
                di
                push    af
                ld      hl, (ptr)
                ld      (hl), a
                inc     hl
                push    hl
                push    af
                pop     hl
                ld      a, l
                pop     hl
                ld      (hl), a
                inc     hl
                ex      de, hl
                ld      hl, FCB
                ld      bc, 37
                ldir
                ld      hl, DTAB
                ld      bc, 13
                ldir
                ld      (ptr), de
                pop     af
                jp      nxt
fin:
                ld      a, $A5
                ld      (DONE), a
halt_lp:
                jr      halt_lp

cases:
                db      $2B, 4
                dw      $040F, $07E9
                db      $16, 1, "M04     TXT"
                db      $2B, 4
                dw      $050F, $07E9
                db      $16, 1, "M05     TXT"
                db      $2B, 4
                dw      $070F, $07E9
                db      $16, 1, "M07     TXT"
                db      $2B, 4
                dw      $080F, $07E9
                db      $16, 1, "M08     TXT"
                db      $2B, 4
                dw      $090F, $07E9
                db      $16, 1, "M09     TXT"
                db      $2B, 4
                dw      $0A0F, $07E9
                db      $16, 1, "M10     TXT"
                db      $2B, 4
                dw      $0B0F, $07E9
                db      $16, 1, "M11     TXT"
                db      $2B, 4
                dw      $0C0F, $07E9
                db      $16, 1, "M12     TXT"
                db      $2B, 4
                dw      $060F, $07E9
                db      $16, 1, "M06     TXT"
                db      $16, 3, "P06     TXT"
                db      $FF

                ds      $8000 - $, $FF
