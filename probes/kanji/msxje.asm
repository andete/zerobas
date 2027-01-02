; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Finds a kanji dictionary (device 16 of the extended BIOS) and calls it for a BASIC program: probes/kanji/msxje_probe.py.
; $D000 (USR): the call: A, slot, address, HL, DE, BC from $D100 on; AF, BC, DE, HL after it from $D110 on. The stack is in page 3 meanwhile.
; $D003 (USR): the table of device 16 to $D400, its length to $D110. $D006: the RAM's slot, from BASIC.
; CLEAN-ROOM: our own code; the published EXTBIO ($FFCA) and CALSLT ($001C), and MSX-JE's published entry.
                org     $CFF9
                db      $FE
                dw      $D000,top - 1,$D000
                jp      call_it
                jp      find
slot:           db      0
find:
                ld      ($D120),sp
                ld      sp,$DA00
                ld      hl,$D400
                ld      a,(slot)
                ld      b,a
                ld      de,$1000
                xor     a
                push    hl
                call    $FFCA
                pop     de
                or      a
                sbc     hl,de
                ld      ($D110),hl
                ld      sp,($D120)
                ret
call_it:
                ld      ($D120),sp
                ld      sp,$DA00
                ld      a,($D101)
                ld      iyh,a
                ld      ix,($D102)
                ld      hl,($D104)
                ld      de,($D106)
                ld      bc,($D108)
                ld      a,($D100)
                call    $001C
                ei
                ld      ($D116),hl
                ld      ($D114),de
                ld      ($D112),bc
                push    af
                pop     hl
                ld      ($D110),hl
                ld      sp,($D120)
                ret
top:
