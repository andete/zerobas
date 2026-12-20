; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; C54.COM -- which state makes the disk ROM's $5454 output raw (the console column at $F237 left alone) and which
; counts it. Under MSX-DOS the DIRIO calls reach $5454 with C = $06 and $F306 = 1 (the dispatcher's flag), while
; the sign-on's direct calls have C = $80 and $F306 = 0, so those calls cannot tell the two apart. Here the program
; calls $5454 itself (CALSLT to the master disk ROM's slot, $F348) for each mix of C and $F306: a CR through BDOS
; CONOUT first (column 0), then "XYZ" one character at a time, then ($F237) is recorded.
;   cases: C = $06 / $80 / $02, each with $F306 = 1 and = 0
; Output at $0210: one byte per case, then $A5. Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; the fixed entry $5454 (E = the character), CALSLT, and work-area cells. No ROM byte
; is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm c54.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005
CALSLT          equ     $001C
MASTER          equ     $F348
FLAG            equ     $F306
COLUMN          equ     $F237

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      hl, outp
                ld      (optr), hl
                ld      hl, cases
next:
                ld      a, (hl)
                or      a
                jr      z, finish
                ld      (cval), a
                inc     hl
                ld      a, (hl)
                ld      (fval), a
                inc     hl
                push    hl
                ld      e, 13
                ld      c, $02
                call    BDOS                    ; column 0
                ld      hl, xyz
chars:
                ld      a, (hl)
                or      a
                jr      z, chdone
                push    hl
                ld      e, a
                ld      a, (fval)
                ld      (FLAG), a
                ld      a, (cval)
                ld      c, a
                ld      a, (MASTER)
                ld      h, a
                ld      l, 0
                push    hl
                pop     iy                      ; IYh = the disk ROM's slot
                ld      ix, $5454
                call    CALSLT
                ei
                pop     hl
                inc     hl
                jr      chars
chdone:
                xor     a
                ld      (FLAG), a
                ld      a, (COLUMN)
                ld      hl, (optr)
                ld      (hl), a
                inc     hl
                ld      (optr), hl
                pop     hl
                jr      next
finish:
                ld      e, 13
                ld      c, $02
                call    BDOS
                ld      e, 10
                ld      c, $02
                call    BDOS
                ld      hl, (optr)
                ld      (hl), $A5
                jp      done

cases:          db      $06, 1, $06, 0, $80, 1, $80, 0, $02, 1, $02, 0, 0
xyz:            db      "XYZ", 0
cval:           db      0
fval:           db      0
optr:           dw      0

                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0210 - $, $00
outp:           ds      8
