; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XMIDI -- what a turbo R's interrupt handler does for the built-in MSX-MIDI: the hooks H.MDIN ($FF75) and H.MDTM ($FF93).
; Run by probes/bios/xmidi.py, which plugs a file into MIDI IN when a case that receives begins. The four hooks jump to handlers of our own in RAM;
; each logs a letter, the MIDI status (port $E9), the stack depth under the interrupted program and A. Per case 256 bytes from
; CAP+4: +0..3 how often H.KEYI, H.MDIN, H.MDTM and H.TIMI came in the time waited, +4 the log's length, then 5-byte entries:
; letter (K I T V), status, SP (2), A; the log stops at 48. openMSX feeds MIDI IN in real time, so those cases wait
; longer. CAP+0..2: main ROM $002D-$002F, the machine's version and MIDI bits,
; published for programs to read.
; Cases: 0 VDP only; 1 timer (5 ms) with its interrupt on, VDP off; 2 both; 3 the timer runs, its interrupt is off, VDP on;
; 4 MIDI IN with its interrupt on, VDP off; 5 MIDI IN, timer and VDP; 6 data comes in, its interrupt off, VDP on.
;
; CLEAN-ROOM: 100% own code; published hooks, ports and version bytes (MSX Datapack vol. 3, section 5).
;
; @cap C000
; @caplen 0720
; @timeout 90

DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $E800
lp      equ     $E802
base    equ     $E804
cas     equ     $E806
RAMB    equ     $E900

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0
init:
                di
                ld      hl, DONE
                ld      de, DONE+1
                ld      bc, $0720
                ld      (hl), 0
                ldir
                ld      hl, blk
                ld      de, RAMB
                ld      bc, blk_end - blk
                ldir
                jp      RAMB
blk:
                ld      hl, ($002D)
                ld      (CAP), hl
                ld      a, ($002F)
                ld      (CAP+2), a
                ld      hl, RAMB + jps - blk
                ld      de, $FD9A
                ld      bc, 3
                ldir
                ld      de, $FF75
                ld      c, 3
                ldir
                ld      de, $FF93
                ld      c, 3
                ldir
                ld      de, $FD9F
                ld      c, 3
                ldir
                ld      hl, CAP+4
                ld      (ptr), hl
                ld      hl, RAMB + cases - blk
                ld      (cas), hl
next:
                di
                ld      hl, (cas)
                ld      a, (hl)                 ; the 8251's command
                cp      $FF
                jp      z, RAMB + finish - blk
                inc     hl
                ld      b, (hl)                 ; R#1
                inc     hl
                ld      (cas), hl
                ld      c, a
                push    bc
                ld      hl, DONE                ; the case under way
                inc     (hl)
                ld      a, b
                out     ($99), a
                ld      a, $81
                out     ($99), a
                call    RAMB + reset - blk
                ld      hl, (ptr)
                ld      de, 5
                add     hl, de
                ld      (lp), hl
                pop     bc
                ld      a, c
                out     ($E9), a
                call    RAMB + pause - blk
                in      a, ($E8)                ; nothing old waiting
                out     ($EA), a
                in      a, ($99)
                ld      (base), sp
                ld      hl, (cas)
                ld      d, (hl)                 ; how long
                inc     hl
                ld      (cas), hl
                ei
w0:
                ld      bc, 9000                ; some 60 ms
w:
                nop
                nop
                nop
                nop
                dec     bc
                ld      a, b
                or      c
                jr      nz, w
                dec     d
                jr      nz, w0
                di
                ld      hl, (ptr)
                inc     h
                ld      (ptr), hl
                jp      RAMB + next - blk
reset:                                          ; the 8251 and the 8253 as the book has them
                xor     a
                call    RAMB + e9 - blk
                call    RAMB + e9 - blk
                call    RAMB + e9 - blk
                ld      a, $40
                call    RAMB + e9 - blk
                ld      a, $4E                  ; 8 bits, 1 stop bit, clock / 16
                call    RAMB + e9 - blk
                ld      a, $16                  ; counter 0, low byte, mode 3: / 8
                out     ($EF), a
                ld      a, 8
                out     ($EC), a
                ld      a, $B4                  ; counter 2, both bytes, mode 2: 5 ms
                out     ($EF), a
                ld      a, 20000 & 255
                out     ($EE), a
                ld      a, 20000 / 256
                out     ($EE), a
                ret
e9:
                out     ($E9), a
pause:
                push    bc
                ld      b, 20
pl:
                djnz    pl
                pop     bc
                ret
hk:             ld      c, "K"
                ld      de, 0
                jr      log
hi:             ld      c, "I"
                ld      de, 1
                jr      log
ht:             ld      c, "T"
                ld      de, 2
                jr      log
hv:             ld      c, "V"
                ld      de, 3
log:                                            ; A as handed over
                push    af
                ld      hl, (ptr)
                add     hl, de
                inc     (hl)
                jr      nz, l_n
                dec     (hl)                    ; 255 stands for more
l_n:
                ld      hl, (ptr)
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a, (hl)
                cp      48
                jr      nc, l_full
                inc     (hl)
                ld      hl, (lp)
                ld      (hl), c
                inc     hl
                in      a, ($E9)
                ld      (hl), a
                inc     hl
                ex      de, hl
                ld      hl, (base)
                or      a
                sbc     hl, sp
                ex      de, hl
                ld      (hl), e
                inc     hl
                ld      (hl), d
                inc     hl
                pop     af
                push    af
                ld      (hl), a
                inc     hl
                ld      (lp), hl
l_full:
                ld      a, c
                cp      "I"
                jr      nz, l_t
                in      a, ($E8)
l_t:
                ld      a, c
                cp      "T"
                jr      nz, l_x
                out     ($EA), a
l_x:
                pop     af
                ret
jps:
                jp      RAMB + hk - blk
                jp      RAMB + hi - blk
                jp      RAMB + ht - blk
                jp      RAMB + hv - blk
finish:
                ld      a, $A5
                ld      (DONE), a
                jr      $
cases:                                          ; the 8251's command ($20 MIDI IN int, $10 error reset, 4 receive, 2 timer int), R#1, the time
                db      $10, $60, 1
                db      $12, $40, 1
                db      $12, $60, 1
                db      $10, $60, 1
                db      $34, $40, 10
                db      $36, $60, 10
                db      $14, $60, 10
                db      $FF
blk_end:
