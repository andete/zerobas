; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; LOWSTK.COM -- a program that keeps its own stack in page 0, 1 or 2 and takes interrupts in its own code.
; Each row moves SP to its address, pushes a canary word, enables interrupts and waits in its own loop until
; JIFFY ($FC9E) has gone up by 20, so at least 20 interrupts arrive while the program's code runs on that
; stack. Then it pops the canary and reads SP back, and goes back to the DOS's stack.
;   1 SP = $0500 (page 0, above the program: the interrupt path pages the main BIOS in there)
;   2 SP = $7000 (page 1: the disk ROM is paged in there by H.TIMI)
;   3 SP = $B000 (page 2)
; Captured per row: the canary popped (low, high), then SP after the pop (low, high); then $A5. A machine whose
; interrupt handler uses the interrupted stack while it pages page 0 or 1 away does not get to `done`.
;
; CLEAN-ROOM: 100% own code; only the published JIFFY cell is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm lowstk.asm --dos-disk <disk>

                org     $0100

JIFFY           equ     $FC9E

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      de, outp
                ld      hl, $0500
                call    row                     ; 1
                ld      hl, $7000
                call    row                     ; 2
                ld      hl, $B000
                call    row                     ; 3
                ld      a, $A5
                ld      (fin), a
                jp      done

; row: HL = the stack to run on; DE = where the four result bytes go (advanced past them)
row:
                ld      (dossp), sp
                ld      sp, hl
                ld      bc, $5AC3
                push    bc
                ei
                ld      a, (JIFFY)
                add     a, 20
                ld      b, a
rwait:
                ld      a, (JIFFY)
                cp      b
                jr      nz, rwait
                pop     bc
                ld      hl, 0
                add     hl, sp
                ld      sp, (dossp)
                ex      de, hl
                ld      (hl), c
                inc     hl
                ld      (hl), b
                inc     hl
                ld      (hl), e
                inc     hl
                ld      (hl), d
                inc     hl
                ex      de, hl
                ret

dossp:          dw      0

                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0210 - $, $00
outp:           ds      12, $EE                 ; per row: canary low, high; SP low, high
fin:            db      $EE                     ; $021C
