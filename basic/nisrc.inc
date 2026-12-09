; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; nisrc.inc -- the byte source of INPUT #'s item readers (ni_numitem in basic/vars.asm, ni_stritem in
; basic/files.asm): take, look ahead, store; and ms_blk, a file's block; and DEF USR's usr_setslot (basic/usr.asm),
; for room. Included by basic/files.asm.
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
; din_call op 1 (H.INDS), any other device its ARL_GETBYTE source. Clobbers BC, DE, HL.
ni_take:
                call    ni_isdisk
                jp      nz,arl_getbyte
                ld      a,1
                jp      din_call
; ni_peek -- A = the next byte, NOT consumed; CF = none. A disk: din_call op 2 (H.INDS, then H.BAKU). The tape's:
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
; ms_blk -- HL = file A's block, the word at (FILTAB) + 2*A, as MS-BASIC finds it; A = the mode byte at it,
; flags `and a`'s. BC kept. MS-BASIC's $6A6D contract (basic/files.asm ms_filidx).
ms_blk:
                push    bc
                add     a,a
                ld      c,a
                ld      b,0
                ld      hl,(FILTAB)
                add     hl,bc
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                pop     bc
                ld      a,(hl)
                and     a
                ret

; --- usr_setslot: USRTAB[A] = DE -------------------------------------------
; Clobbers A, HL. (Caller guards the token cursor.)
;
; The index add is 8-bit: the index is 0..9 (usr_index / ev_usr_index clamp it to the
; digit tokens), so the offset is 0..18, and USRTAB's low byte $9A + 18 = $AC stays
; inside the page. H is left as USRTAB's own (usr_call has the same sequence). The
; assert below fails the build if USRTAB moves to a low byte above $ED.
    IF (low USRTAB) + 18 > 255
                db      USRTAB_TOO_CLOSE_TO_A_PAGE_END__8BIT_SLOT_INDEX_WOULD_CARRY
    ENDIF
usr_setslot:
                add     a,a                 ; index * 2 (0..18)
                ld      hl,USRTAB
                add     a,l                 ; low byte only -- cannot carry (assert)
                ld      l,a                 ; HL = slot address
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ret
