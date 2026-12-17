; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; CRLFX.COM -- the disk ROM's $5183 entry, the CR LF that MSX-DOS's disk-error handler calls
; after the answer key's echo, with page 1 on the disk ROM. This program does the same: it
; prints "AB" (BDOS $09), puts page 1 on the disk ROM ($F368), loads every register with a
; known value, calls $5183, records them, and puts page 1 back on RAM ($F36B).
; Captured ($0400-$040F): +0 A, +1 F, +2 BC, +4 DE, +6 HL, +8 IX, +10 IY, +12 the cursor
; column (CSRX) before, +13 after, +14 the rows it moved down (CSRY after - before; 0 if the
; screen scrolled, so the program clears it first). Self-loop at `done`, the capture anchor.
;
; CLEAN-ROOM: 100% own code; $F368 / $F36B (the page-1 switch the disk ROM installs in page
; 3), CSRX / CSRY ($F3DD / $F3DC) and the BDOS functions are the published MSX interface.
; Nothing of the reference read.
;
; Build: pasmo --bin crlfx.asm crlfx.com crlfx.sym

                org     $0100

BDOS            equ     $0005
CSRY            equ     $F3DC
CSRX            equ     $F3DD

start:
                ld      hl, $A5C3               ; byte $0102 = $A5: the arm signature
                ld      de, cls
                ld      c, $09                  ; STROUT: clear the screen, then "AB"
                call    BDOS
                ld      a, (CSRX)
                ld      (regs+12), a
                ld      a, (CSRY)
                ld      (row), a
                call    $F368                   ; page 1 to the disk ROM
                ld      bc, $9ABC
                ld      de, $DEF0
                ld      hl, $1357
                ld      ix, $2468
                ld      iy, $3579
                ld      a, $52                  ; the key, as the handler holds it
                call    $5183
                ld      (regs+2), bc
                ld      (regs+4), de
                ld      (regs+6), hl
                ld      (regs+8), ix
                ld      (regs+10), iy
                push    af
                pop     hl
                ld      (regs+0), hl            ; +0 F, +1 A: swapped below
                call    $F36B                   ; page 1 back to RAM
                ld      a, (regs+0)
                ld      b, a
                ld      a, (regs+1)
                ld      (regs+0), a
                ld      a, b
                ld      (regs+1), a             ; +0 A, +1 F
                ld      a, (CSRX)
                ld      (regs+13), a
                ld      a, (row)
                ld      b, a
                ld      a, (CSRY)
                sub     b
                ld      (regs+14), a
done:
                jr      done

cls:            db      12, "AB$"
row:            db      0

                ds      $0400 - $, $00
regs:           ds      16, $EE                 ; captured block $0400-$040F
