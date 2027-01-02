; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code. A program in the place of MSXDOS.SYS (probes/disk/dosstandin_probe.py). It counts how often it is started and does
; CALLS before it has put anything of its own into page 0: 1 = the version call through $F37D, 2 = a byte read by RDSLT ($000C),
; 4 = the version call through $0005.
COUNT           equ     $C000
DONE            equ     $C001
MARK            equ     $C002               ; "ZK" once COUNT is valid
                org     $0100
                ld      hl,(MARK)
                ld      de,"Z" + 256 * "K"
                or      a
                sbc     hl,de
                jr      z,counted
                ld      (MARK),de
                xor     a
                ld      (COUNT),a
counted:
                ld      (DONE),a
                ld      hl,COUNT
                inc     (hl)
    IF CALLS & 1
                ld      c,$0C
                call    $F37D
    ENDIF
    IF CALLS & 2
                ld      a,($F344)
                ld      hl,COUNT
                call    $000C
    ENDIF
    IF CALLS & 4
                ld      c,$0C
                call    $0005
    ENDIF
                ld      a,1
                ld      (DONE),a
wait:           jr      wait
