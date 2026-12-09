; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; nisrc.inc -- the byte source of INPUT #'s item readers (ni_numitem in basic/vars.asm, ni_stritem in
; basic/files.asm): take, look ahead, store; and ms_blk, a file's block. Included by basic/files.asm.
; CLEAN-ROOM: own code.

; --- helpers for ni_numitem (basic/vars.asm) ---
; ni_isdisk -- Z = the live INPUT channel is a DISK one (its byte source fat_io_seqbyte). Clobbers DE, HL.
ni_isdisk:
                ld      hl,(ARL_GETBYTE)
                ld      de,fat_io_seqbyte
                or      a
                sbc     hl,de
                ret
; ni_take -- A = the device's next byte, RAW (no CR-LF rule: ni_numitem applies its own); CF = the end. A disk is
; H_CHIN op 1 (disk/fat.asm hk_chin), any other device its ARL_GETBYTE source. Clobbers BC, DE, HL.
ni_take:
                call    ni_isdisk
                jp      nz,arl_getbyte
                ld      a,1
                jp      din_call
; ni_peek -- A = the next byte, NOT consumed; CF = none. A disk: H_CHIN op 2 (din_peek, EOF's test). The tape's:
; take it, then hold it in cal_getbyte's own put-back (CAL_SAVE + CAL_NEEDFILL bit 7); the next
; arl_getbyte returns it. Clobbers BC, DE, HL.
ni_peek:
                call    ni_isdisk
                ld      a,2
                jp      z,din_call
                call    arl_getbyte
                ret     c
                ld      (CAL_SAVE),a
                ld      hl,CAL_NEEDFILL
                set     7,(hl)              ; (ld / set leave CF clear)
                ret
; ni_put -- A = a data byte -> STRSCR (a full one is dropped, reading goes on).
ni_put:
                ld      c,a
                ld      hl,STRSCR
                ld      a,(hl)
                cp      STRMAX
                ret     nc
                inc     (hl)
                ld      e,(hl)
                ld      d,0
                add     hl,de
                ld      (hl),c
                ret
; ms_blk -- HL = file A's block, the word at (FILTAB) + 2*A, as MS-BASIC finds it. Clobbers A, BC.
ms_blk:
                add     a,a
                ld      c,a
                ld      b,0
                ld      hl,(FILTAB)
                add     hl,bc
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ret
