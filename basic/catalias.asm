; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, no disassembly.
; catalias.asm -- small routines of main page 1, reached by `call` only, included from
; basic/main.asm in front of the $6CF3 pin: set_errflg (calls the error hook H.ERRO, then
; stores ERR), brk_release (waits for Ctrl-STOP to be released), scr_mode (the
; MSX1's SCREEN and WIDTH).

; --- brom_find: the slot of a cartridge with a BASIC program at $8000 ---------
; The boot scan (C-BIOS's search_roms) marks it in SLTATR, the published table: a byte for each
; page of each slot, bit 7 = a TEXT word. MS-BASIC's table is the same (measured:
; probes/basic/basic_probe_basicrom.py). The table stays valid, so BASIC can start a second time: a disk ROM
; does that when a program restarts it.
; out: Z = none; NZ, A = the slot id. Clobbers BC, DE, HL.
brom_find:
                ld      hl,SLTATR + 2       ; page 2 of slot 0
brf_lp:
                bit     7,(hl)
                jp      nz,slt_slot
                ld      de,4
                add     hl,de
                ld      a,l
                cp      low (SLTATR + 66)
                jr      nz,brf_lp
                ret                         ; Z

; MAXFILES = n
ex_maxfiles:
                rst     $08
                db      FILES_TOKEN
                rst     $08
                db      EQ_TOKEN
                call    eval_byte_arg
                cp      FCH_CEIL+1
                jp      nc,err_illegal
                call    stmt_must_end
                push    de
                ld      (TEMP),hl           ; the stack goes
                call    fch_clear
                pop     de
                ld      a,e
                call    ms_maxf
                call    clear_2
                ld      hl,(TEMP)
                jp      clr_restart

; BC, DE := the last point + (BC,DE), for STEP, DRAW and CIRCLE. Clobbers HL, F.
gr_from_last:
                ld      hl,(GRPACX)
                add     hl,bc
                ld      b,h
                ld      c,l
                ld      hl,(GRPACY)
                add     hl,de
                ex      de,hl
                ret

; --- ex_tron / ex_troff: TRON | TROFF ---------------------------------------
; A one-byte flag and one hook. Neither takes an argument: `TRON 1` and `TROFF 1`
; are Syntax errors (measured) because the cursor is left on the argument and
; exec_stmt's no-entry path rejects it.
ex_tron:
                ld      a,175               ; TRCFLG's TRON value (measured, VG-8020)
                jr      tr_set
ex_troff:
                xor     a
tr_set:
                ld      (TRACEFLAG),a
                ret

; usr_ret (the USR routine's return, ev_usr's continuation) sits here to fill the pad in front of the FRMQNT pin.
; ATTR$ is an extension's: HL = the text, on the word, A = the word's token. The extension drops the word under H.ATTR and returns with its
; value in DAC, the type in VALTYP and HL behind what it read. Evidence: evidence/hookadd_probe.out.
attr_hook:
                ld      a,ATTR_TOKEN
                call    H_ATTR
                jp      err_illegal

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    8
                include "basic/mcl.asm"
CIRCLE_PART     defl    4
                include "basic/circle.asm"
    ELSE
MCL_PART        defl    50
                include "basic/mcl.asm"
MCL_PART        defl    1
                include "basic/mcl.asm"
MCL_PART        defl    12
                include "basic/mcl.asm"
MCL_PART        defl    45
                include "basic/mcl.asm"
    ENDIF
; brk_release -- return once Ctrl-STOP is up, the whole hold consumed: BREAKX marks the
; press seen, and a key auto-repeat that latched INTFLG while the key was held is
; dropped (the VG-8020 runs a handler entered under a long hold to its end). Changes AF.
brk_release:
                call    BREAKX
                jr      c,brk_release
                ; BREAKX goes false as soon as CTRL is up, so also wait until STOP itself is up:
                ; a STOP still held would latch a repeat after the INTFLG drop below.
                ; Evidence: evidence/tapleadn_phold1.out.
                ld      a,7
                call    SNSMAT              ; row 7: bit 4 = STOP, 0 = down
                and     $10
                jr      z,brk_release
                xor     a
                ld      (INTFLG),a
                ret
; ---------------------------------------------------------------------------------------
; scr_mode: SCREEN and WIDTH: the screen mode A. The sprites' size stays, in RG1SAV. CLMLST := 14 less than the last multiple of 14
; in LINLEN; -14 below 14 columns. Evidence: evidence/scrstmt2_probe.out; the VG-8020 too.
    IF NOT DEFINED MSX2_BASIC
scr_mode:
                call    CHGMOD
scr_zones:
                ld      a,(LINLEN)
                ld      b,a
scl_zone:
                sub     14
                jr      nc,scl_zone
                cpl
                add     a,b
                sub     27
                ld      (CLMLST),a
                ret
    ENDIF                                   ; (the MSX2's sub-ROM sets it)
