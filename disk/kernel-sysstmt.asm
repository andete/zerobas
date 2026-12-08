; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by driver.asm in front of the $461D pin (build with `pasmo -I disk`).
; CLEAN-ROOM: own code; the behaviour is the CF-3300's, measured (disk/kernel-basent.asm hk_system).

; sys_stmt -- CALL SYSTEM under another BASIC, reached from the header's STATEMENT handler.
; In: stmt_hdl's frame (text pointer pushed), PROCNM = the name. On a match jumps to hk_system's
; tail check with HL = text after the name; otherwise CF = 1 (not ours).
sys_stmt:
                ld      hl,PROCNM
                ld      de,hsy_name         ; "SYSTEM",0
                ld      b,7
ss_lp:
                ld      a,(de)
                cp      (hl)
                jr      nz,ss_no
                inc     hl
                inc     de
                djnz    ss_lp
                pop     hl                  ; the text after the name
                jp      hsy_end
ss_no:
                pop     hl
                scf
                ret
