; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XBEEPQ -- docs/msx2/sub/BEEP.md (BP-5): does BEEP reset PLAY's state, as GICINI does? Four calls: the main ROM's BEEP
; ($00C0), the sub-ROM's ($017D) through EXTROM, GICINI ($0090) as the known reset, and none. Before each, PLAY's cells get
; marks: MUSICF $80, PLYCNT $5A, the three voice buffers (37 bytes each from VCBA) $5A, the put and get positions of the
; queues 0-2 in QUETAB 5.
; The capture (CAP = C001): +0 $A5 when finished; per call a 128-byte record from +1: +0 MUSICF, PLYCNT, +2 the voice
; buffers (111), +113 the positions (6), +119 $5E, the rest 0.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xbeepq.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells; no ROM byte is read.
;
; @cap C000
; @caplen 0202
; @timeout 60

DONE    equ     $C000
CAP     equ     $C001
QUETAB  equ     $F959
MUSICF  equ     $FB3F                   ; and PLYCNT
VCBA    equ     $FB41
EXTROM  equ     $015F
ptr     equ     $E900
num     equ     $E902

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, 513
                ld      (hl), 0
                ldir
                ld      hl, CAP+1
                ld      (ptr), hl
                xor     a
                ld      (num), a
next:
                di
                ld      hl, VCBA
                ld      b, 111
marks:
                ld      (hl), $5A
                inc     hl
                djnz    marks
                ld      hl, $5A80
                ld      (MUSICF), hl
                ld      hl, QUETAB
                ld      de, 5
                ld      b, 3
queues:
                ld      (hl), e                 ; put
                inc     hl
                ld      (hl), e                 ; get
                add     hl, de
                djnz    queues
                ld      a, (num)
                or      a
                call    z, $00C0
                ld      a, (num)
                cp      1
                ld      ix, $017D
                call    z, EXTROM
                ld      a, (num)
                cp      2
                call    z, $0090
                di
                ld      de, (ptr)
                ld      hl, MUSICF
                ld      bc, 113
                ldir
                ld      hl, QUETAB
                ld      b, 3
copy:
                push    bc
                ldi
                ldi
                pop     bc
                push    de
                ld      de, 4
                add     hl, de
                pop     de
                djnz    copy
                ld      a, $5E
                ld      (de), a
                ld      hl, 9
                add     hl, de
                ld      (ptr), hl
                ld      hl, num
                inc     (hl)
                ld      a, (hl)
                cp      4
                jr      nz, next
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
stop:
                jr      stop

                ds      $8000 - $, $FF
