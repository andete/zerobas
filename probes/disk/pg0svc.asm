; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; PG0SVC.COM -- which page-0 services ($0024 ENASLT, $001C CALSLT) the disk system calls under MSX-DOS, phase by
; phase. While a phase runs, $0300 holds 1 and $0301 the phase number; evidence/pg0svc_run.py@75c35e018 breaks on $0024
; and $001C and logs the registers and the return address of each call made inside a phase.
;   1 CALL $F368 (the disk ROM into page 1)   2 CALL $F36B (RAM into page 1)
;   3 BDOS FOPEN COMMAND.COM                  4 BDOS RDSEQ                  5 BDOS FCLOSE
;   6 BDOS SFIRST *.*                         7 BDOS ALLOC (E = 0)          8 BDOS FOPEN COMMAND.COM again
; $0302 = $A5 at the end. Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; the disk system is called through its published fixed addresses as a black box.
; The runner reads registers and stack words at the published entries, nothing else.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm pg0svc.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005
WIN             equ     $0300
PHASE           equ     $0301
FIN             equ     $0302

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      a, 1
                call    on
                call    $F368
                call    off
                ld      a, 2
                call    on
                call    $F36B
                call    off
                ld      de, $0380
                ld      c, $1A
                call    BDOS                    ; SETDTA $0380 (outside the phases)
                ld      a, 3
                call    on
                ld      de, fcb
                ld      c, $0F
                call    BDOS
                call    off
                ld      a, 4
                call    on
                ld      de, fcb
                ld      c, $14
                call    BDOS
                call    off
                ld      a, 5
                call    on
                ld      de, fcb
                ld      c, $10
                call    BDOS
                call    off
                ld      a, 6
                call    on
                ld      de, fcbw
                ld      c, $11
                call    BDOS
                call    off
                ld      a, 7
                call    on
                ld      e, 0
                ld      c, $1B
                call    BDOS
                call    off
                ld      hl, fcb + 12
                ld      b, 24
clr:
                ld      (hl), 0
                inc     hl
                djnz    clr
                ld      a, 8
                call    on
                ld      de, fcb
                ld      c, $0F
                call    BDOS
                call    off
                ld      a, $A5
                ld      (FIN), a
                jp      done

on:
                ld      (PHASE), a
                ld      a, 1
                ld      (WIN), a
                ret
off:
                push    af
                xor     a
                ld      (WIN), a
                pop     af
                ret

fcb:            db      0, "COMMAND COM"
                ds      24, 0
fcbw:           db      0, "???????????"
                ds      24, 0

                ds      $0200 - $, $00
done:
                jr      done
