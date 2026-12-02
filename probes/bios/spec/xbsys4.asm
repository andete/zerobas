; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XBSYS4 -- D-MSX1ON2 (2026-12-02), the disk triage's UNKNOWN "SDATE month 6 -> 4" (scratchpad/m1on2-triage-disk.md):
; xbfile2's FCB carried 2025-04-15 after SDATE 2025-06-15 on all three MSX2s (the VG-8020 2025-06-15). Here SDATE
; y-m-15 then GDATE for every month 1..12, nothing between, so the kernel's SDATE / GDATE are separated from the
; file stamp. XBSYS2's frame and 23-byte record (probes/bios/spec/xbsys2.asm), its cases replaced.
; Months 2..12 here: 22 records of 23 B end at $A1FB, below the frame's work cells at $A200 (run 1 had 1..12 and
; lost month 12's GDATE to them -- scratchpad/AE_xbsys4_run1.out holds its months 1..11).
; Cases (the function; DE, HL):
;   0: SDATE 2025-02-15: C $2B, DE $020F, HL $07E9
;   1: GDATE: C $2A, DE $0000, HL $0000
;   2: SDATE 2025-03-15: C $2B, DE $030F, HL $07E9
;   3: GDATE: C $2A, DE $0000, HL $0000
;   4: SDATE 2025-04-15: C $2B, DE $040F, HL $07E9
;   5: GDATE: C $2A, DE $0000, HL $0000
;   6: SDATE 2025-05-15: C $2B, DE $050F, HL $07E9
;   7: GDATE: C $2A, DE $0000, HL $0000
;   8: SDATE 2025-06-15: C $2B, DE $060F, HL $07E9
;   9: GDATE: C $2A, DE $0000, HL $0000
;   10: SDATE 2025-07-15: C $2B, DE $070F, HL $07E9
;   11: GDATE: C $2A, DE $0000, HL $0000
;   12: SDATE 2025-08-15: C $2B, DE $080F, HL $07E9
;   13: GDATE: C $2A, DE $0000, HL $0000
;   14: SDATE 2025-09-15: C $2B, DE $090F, HL $07E9
;   15: GDATE: C $2A, DE $0000, HL $0000
;   16: SDATE 2025-10-15: C $2B, DE $0A0F, HL $07E9
;   17: GDATE: C $2A, DE $0000, HL $0000
;   18: SDATE 2025-11-15: C $2B, DE $0B0F, HL $07E9
;   19: GDATE: C $2A, DE $0000, HL $0000
;   20: SDATE 2025-12-15: C $2B, DE $0C0F, HL $07E9
;   21: GDATE: C $2A, DE $0000, HL $0000
;
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xbsys4.asm --row msx2all   (and --row disk)
; CLEAN-ROOM: 100% own code; only published BIOS entries and work-area cells.
;
; @disk empty
; @type-at 20 \r
; @cap A000
; @caplen 01FB
; @timeout 60

CALSLT  equ     $001C
BDOS    equ     $F37D
DTA     equ     $F23D
cde     equ     $A208
chl     equ     $A20A
DRVSLT  equ     $FB22
tptr    equ     $A202
entry   equ     $A204
cb      equ     $A206
cc      equ     $A207
EXPTBL  equ     $FCC1
H_STKE  equ     $FEDA

DONE    equ     $A000           ; the capture (below HIMEM: the disk ROM's work area is live once H.STKE runs)
CAP     equ     $A001
ptr     equ     $A200
rsave   equ     $A210
buf     equ     $A212

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $18F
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
                ld      (tptr), hl
                ld      a, (DRVSLT)
                or      a
                jr      nz, go
                ld      hl, (ptr)
                ld      de, 23
                add     hl, de
                ld      (ptr), hl
                jr      nxt
go:
                ld      ix, $1111
                ld      iy, $2222
                ld      a, (cc)
                ld      c, a
                ld      de, (cde)
                ld      hl, (chl)
                di
                call    BDOS
                ld      (rsave), hl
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
                ld      (hl), b
                inc     hl
                ld      (hl), c
                inc     hl
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                ld      a, (rsave+1)
                ld      (hl), a
                inc     hl
                ld      a, (rsave)
                ld      (hl), a
                inc     hl
                ld      a, i
                jp      pe, ion
                ld      a, i
ion:
                ld      a, 0
                jp      po, ioff
                ld      a, 1
ioff:
                ld      (hl), a
                inc     hl
                di
                push    ix
                pop     de
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                push    iy
                pop     de
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                ld      a, (DTA+1)
                ld      (hl), a
                inc     hl
                ld      a, (DTA)
                ld      (hl), a
                inc     hl
                ex      de, hl              ; DE -> the record
                ld      a, (cc)
                cp      $1B                 ; ALLOC: the 4 bytes at IX, the 4 at IY
                jr      nz, nodump
                push    ix
                pop     hl
                ld      bc, 4
                ldir
                push    iy
                pop     hl
                ld      bc, 4
                ldir
                jr      dumped
nodump:
                ld      b, 8
nd1:
                xor     a
                ld      (de), a
                inc     de
                djnz    nd1
dumped:
                ld      (ptr), de
                pop     af
                jp      nxt
fin:
                ld      a, $A5
                ld      (DONE), a
halt_lp:
                jr      halt_lp

cases:
                db      $2B
                dw      $020F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $030F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $040F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $050F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $060F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $070F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $080F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $090F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $0A0F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $0B0F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $2B
                dw      $0C0F, $07E9
                db      $2A
                dw      $0000, $0000
                db      $FF

                ds      $8000 - $, $FF
