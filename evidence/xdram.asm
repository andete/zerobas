; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: calls published BIOS entries and times 4096 reads of a memory area with the turbo R's own timer (ports $E6, $E7). The bytes
; read are thrown away; only the times are kept.
;
; Per mode (CHGCPU 0 = Z80, 1 = R800 in ROM mode, 2 = R800 in DRAM mode), six words: ticks of 3.9 microseconds for reading
; main ROM $0100, main ROM $4000's half ($5000), RAM $C800, and for 512 calls of GETCPU ($0183) and of CALSLT ($001C)
; to GETCPU; then the mode as GETCPU and the S1990's register 6 give it.
; @cap D000
; @caplen 60
; @timeout 60
                org     $4000
                db      "AB"
                dw      start
                ds      12, 0
DONE            equ     $D000
CODE            equ     $C010
start:
                ld      hl, blk
                ld      de, CODE
                ld      bc, blk_end - blk
                ldir
                jp      CODE
blk:
                ld      hl, DONE + 1
                ld      (CODE + place - blk), hl
                xor     a
mode:
                ld      (CODE + mnum - blk), a
                ld      ix, $0180               ; CHGCPU
                call    CODE + bios - blk
                di
                in      a, ($A8)                ; page 1 = the main ROM's slot, 0-0
                ld      (CODE + a8 - blk), a
                ld      a, $80
                ld      hl, $4000
                call    $0024                   ; ENASLT
                di
                ld      hl, $0100
                call    CODE + reads - blk
                ld      hl, $5000
                call    CODE + reads - blk
                ld      hl, $C800
                call    CODE + reads - blk
                ld      hl, CODE + direct - blk
                call    CODE + calls - blk
                ld      hl, CODE + slot - blk
                call    CODE + calls - blk
                ld      ix, $0183               ; the mode GETCPU names, and the S1990's register 6
                call    CODE + bios - blk
                di
                ld      e, a
                ld      a, 6
                out     ($E4), a
                in      a, ($E5)
                ld      d, a
                call    CODE + note2 - blk
                ld      a, (CODE + mnum - blk)
                inc     a
                cp      3
                jr      nz, mode
                ld      a, $A5
                ld      (DONE), a
stop:
                jr      stop
bios:
                jp      (ix)
direct:
                jp      $0183
slot:
                ld      iy, $8000
                ld      ix, $0183
                jp      $001C
reads:                                          ; 4096 reads from HL on
                ld      bc, $1000
                out     ($E6), a                ; the timer = 0
read1:
                ld      a, (hl)
                ld      a, (hl)
                ld      a, (hl)
                ld      a, (hl)
                cpi
                jp      pe, CODE + read1 - blk
                jr      note
calls:
                ld      bc, 512
                ld      (CODE + target - blk + 1), hl
                out     ($E6), a
call1:
                push    bc
target:
                call    0
                di
                pop     bc
                dec     bc
                ld      a, b
                or      c
                jr      nz, call1
note:
                in      a, ($E6)
                ld      e, a
                in      a, ($E7)
                ld      d, a
note2:
                ld      hl, (CODE + place - blk)
                ld      (hl), e
                inc     hl
                ld      (hl), d
                inc     hl
                ld      (CODE + place - blk), hl
                ret
place:          dw      0
mnum:           db      0
a8:             db      0
blk_end:
                ds      $8000 - $, $FF
