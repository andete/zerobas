; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; DLOC.COM -- what a device FCB's +25 holds after each kind of directory call. After every step below the program
; opens CON in a fresh FCB (FOPEN $0F) and records that FCB's +25; each step's own A and, for an FCB call, its FCB's
; +25 are recorded beside it.
;   1 nothing yet (COMMAND.COM has just opened this program)
;   2 FOPEN COMMAND.COM (found)
;   3 FOPEN NOSUCH.ZZZ (missing)
;   4 SFIRST ????????.??? (the first entry)
;   5 SNEXT (the second)
;   6 FMAKE DLOCTMP.ZZZ (a new entry)
;   7 FCLOSE DLOCTMP.ZZZ
;   8 FDEL DLOCTMP.ZZZ
;   9 FOPEN MSXDOS.SYS (found)
;  10 CON opened twice in a row (does a device open change it?)
; Captured per step (3 bytes): the step's A, the step's FCB +25 ($EE for SFIRST / SNEXT / FDEL: not read), the
; CON FCB's +25 afterwards. Then $A5. Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; the published MSX-DOS 1 function list (FOPEN $0F, FCLOSE $10, SFIRST $11, SNEXT $12,
; FDEL $13, FMAKE $16). No kernel byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm dloc.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      hl, outp
                ld      (optr), hl
                ld      a, $EE                  ; 1: nothing
                ld      (stepa), a
                ld      (step25), a
                call    rec
                ld      hl, n_com               ; 2
                ld      c, $0F
                call    fcall
                ld      hl, n_miss              ; 3
                ld      c, $0F
                call    fcall
                ld      hl, n_all               ; 4
                ld      c, $11
                call    scall
                ld      hl, n_all               ; 5
                ld      c, $12
                call    scall
                ld      hl, n_tmp               ; 6
                ld      c, $16
                call    fcall
                ld      de, fcb                 ; 7: the same FCB, as FMAKE left it
                ld      c, $10
                call    BDOS
                ld      (stepa), a
                ld      a, (fcb + 25)
                ld      (step25), a
                call    rec
                ld      hl, n_tmp               ; 8
                ld      c, $13
                call    scall
                ld      hl, n_sys               ; 9
                ld      c, $0F
                call    fcall
                call    con                     ; 10: one CON open more, then the recorded one
                ld      a, $EE
                ld      (stepa), a
                ld      (step25), a
                call    rec
                ld      a, $A5
                ld      (fin), a
                jp      done

; fcall: the FCB := the 11-byte name at HL, the rest zero; BDOS C on it; the step's A and +25 kept; then rec
fcall:
                call    setfcb
                ld      de, fcb
                call    BDOS
                ld      (stepa), a
                ld      a, (fcb + 25)
                ld      (step25), a
                jr      rec
; scall: as fcall, the step's +25 not read
scall:
                call    setfcb
                ld      de, fcb
                call    BDOS
                ld      (stepa), a
                ld      a, $EE
                ld      (step25), a
; rec: CON opened in its own fresh FCB; the step's A, the step's +25, CON's +25 to the output
rec:
                call    con
                ld      hl, (optr)
                ld      a, (stepa)
                ld      (hl), a
                inc     hl
                ld      a, (step25)
                ld      (hl), a
                inc     hl
                ld      a, (cfcb + 25)
                ld      (hl), a
                inc     hl
                ld      (optr), hl
                ret
; con: CON into cfcb (fresh, +25 preset to $EE so an unwritten byte shows) and FOPEN
con:
                ld      hl, cfcb
                ld      b, 37
cz:             ld      (hl), 0
                inc     hl
                djnz    cz
                ld      a, $EE
                ld      (cfcb + 25), a
                ld      hl, n_con
                ld      de, cfcb + 1
                ld      bc, 11
                ldir
                ld      de, cfcb
                ld      c, $0F
                jp      BDOS
; setfcb: fcb := drive 0, the name at HL, the rest zero
setfcb:
                push    bc
                push    hl
                ld      hl, fcb
                ld      b, 37
sz:             ld      (hl), 0
                inc     hl
                djnz    sz
                pop     hl
                ld      de, fcb + 1
                ld      bc, 11
                ldir
                pop     bc
                ret

optr:           dw      0
stepa:          db      0
step25:         db      0
n_con:          db      "CON        "
n_com:          db      "COMMAND COM"
n_miss:         db      "NOSUCH  ZZZ"
n_all:          db      "???????????"
n_tmp:          db      "DLOCTMP ZZZ"
n_sys:          db      "MSXDOS  SYS"
fcb:            ds      37, 0
cfcb:           ds      37, 0

                ds      $0300 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0300

                ds      $0310 - $, $00
outp:           ds      30, $EE                 ; per step: A, the step's +25, CON's +25
fin:            db      $EE                     ; $032E
