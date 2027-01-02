; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; fmterr.asm -- an MSX-DOS program for probes/disk/diskphys_probe.py: the disk ROM's FORMAT dialogue ($4025) with the work area
; given to it, and what comes back.
; CLEAN-ROOM: calls the published entry with our own memory; reads the registers after the return and our own RAM.
; The probe fills in the two words at hlv. Two keys are read first (the disk is changed meanwhile). On the printer: carry, A,
; and `kept` or `CHANGED` for our memory outside the work area.
        org     $100
        jp      main
hlv:    dw      $8000                   ; the work area
bcv:    dw      $3000                   ; its size
main:   ld      sp,$C700
        ld      hl,$0800
        ld      de,$0801
        ld      bc,$B7FF
        ld      (hl),$5A
        ldir
        ld      c,8
        call    5
        ld      c,8
        call    5
        ld      ix,$4025
        ld      iy,($FB21)              ; the first disk interface's slot in the high byte
        ld      hl,(hlv)
        ld      bc,(bcv)
        xor     a
        call    $001C
        ei
        push    af
        ld      a,0
        adc     a,'0'
        call    putc
        ld      a,' '
        call    putc
        pop     af
        call    hex
        ld      hl,$0800
        ld      de,m_kept
look:   ld      a,h                     ; the work area itself is $8000-$AFFF
        cp      $80
        jr      c,out1
        cp      $B0
        jr      c,next
out1:   ld      a,(hl)
        cp      $5A
        jr      z,next
        ld      de,m_chg
next:   inc     hl
        ld      a,h
        cp      $C0
        jr      nz,look
        ex      de,hl
say:    ld      a,(hl)
        inc     hl
        or      a
        jp      z,0
        push    hl
        call    putc
        pop     hl
        jr      say
hex:    push    af
        rrca
        rrca
        rrca
        rrca
        call    nib
        pop     af
nib:    and     15
        cp      10
        jr      c,n1
        add     a,7
n1:     add     a,'0'
putc:   ld      e,a
        ld      c,5
        jp      5
m_kept: db      " kept",13,10,0
m_chg:  db      " CHANGED",13,10,0
