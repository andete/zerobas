; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; DIRIO54.COM -- what the disk ROM's $5454 entry does with E = $FF when a program calls it
; directly (CALSLT, the disk interface's slot from $FB22), whatever C holds; and BDOS $02 with
; E = $FF beside it. Before each call this program puts the keys it wants in the BIOS key buffer
; (KEYBUF $FBF0, GETPNT / PUTPNT), so each row starts from a known buffer.
;   1 $5454 E=$FF C=$00, buffer empty
;   2 $5454 E=$FF C=$00, buffer "X"
;   3 $5454 E=$FF C=$02, buffer "Y"
;   4 $5454 E=$FF C=$06, buffer "Z"
;   5 $5454 E=$FF C=$00, buffer ^C
;   6 $5454 E="A" C=$00, buffer empty (a character: printed)
;   7 BDOS $02 E=$FF, buffer empty    (CONOUT prints $FF)
;   8 $5454 E=$FF C=$00, buffer "XY"  (one key taken?)
; No key waits while BDOS output runs: Microsoft's BDOS would take it into its own held key
; (disk/docs/bdos/DIRIO.md, "The DOS's held key"), which this probe does not look at.
; Captured per row: A, then the keys left in the buffer (PUTPNT - GETPNT, wrapped). The screen
; shows what was printed (each row starts after a "|" printed through BDOS $02). Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; $5454 is the de-facto disk-ROM console entry (disk/docs/bdos/DIRIO.md),
; called as a black box: only its registers and the key buffer are read. No ROM byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm dirio54.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005
CALSLT          equ     $001C
DSKSLT          equ     $FB22
PUTPNT          equ     $F3F8
GETPNT          equ     $F3FA
KEYBUF          equ     $FBF0

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      hl, outp
                ld      (optr), hl
                ld      hl, k0
                ld      b, 0
                ld      c, $00
                call    row54                   ; 1
                ld      hl, kx
                ld      b, 1
                ld      c, $00
                call    row54                   ; 2
                ld      hl, ky
                ld      b, 1
                ld      c, $02
                call    row54                   ; 3
                ld      hl, kz
                ld      b, 1
                ld      c, $06
                call    row54                   ; 4
                ld      hl, kc
                ld      b, 1
                ld      c, $00
                call    row54                   ; 5
                ld      hl, k0
                ld      b, 0
                ld      c, $00
                ld      a, 'A'
                ld      (echar), a
                call    row54                   ; 6
                ld      a, $FF
                ld      (echar), a
                call    bar
                ld      hl, k0
                ld      b, 0
                call    keys
                ld      e, $FF
                ld      c, $02
                call    BDOS                    ; 7
                call    rec
                ld      hl, kxy
                ld      b, 2
                ld      c, $00
                call    row54                   ; 8
                ld      a, $A5
                ld      (fin), a
                jp      done

; row54: "|" printed, the buffer := B keys at HL, then $5454 with E = (echar), C as given
row54:
                push    bc
                push    hl
                call    bar
                pop     hl
                pop     bc
                push    bc
                call    keys
                pop     bc
                ld      a, (echar)
                ld      e, a
                ld      a, (DSKSLT)
                ld      iyh, a
                ld      ix, $5454
                call    CALSLT
; rec: A, then the keys left, to outv
rec:
                ld      hl, (optr)
                ld      (hl), a
                inc     hl
                ex      de, hl
                ld      hl, (PUTPNT)
                ld      bc, (GETPNT)
                or      a
                sbc     hl, bc
                ld      a, l
                and     $3F                     ; the buffer is 40 bytes: a wrapped difference is small
                ld      (de), a
                inc     de
                ld      (optr), de
                ret

bar:
                ld      e, '|'
                ld      c, $02
                jp      BDOS

; keys: HL = B characters: the key buffer := exactly them
keys:
                di
                ld      de, KEYBUF
                ld      (GETPNT), de
                ld      a, b
                or      a
                jr      z, kend
kput:
                ld      a, (hl)
                ld      (de), a
                inc     hl
                inc     de
                djnz    kput
kend:
                ld      (PUTPNT), de
                ei
                ret

optr:           dw      0
echar:          db      $FF
k0:
kx:             db      "X"
ky:             db      "Y"
kz:             db      "Z"
kc:             db      3
kxy:            db      "XY"

                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0210 - $, $00
outp:           ds      16, $EE                 ; per row: A, the keys left
fin:            db      $EE                     ; $0220
