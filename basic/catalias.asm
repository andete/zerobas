; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, no disassembly.
; catalias.asm -- small routines of main page 1, reached by `call` only, included from
; basic/main.asm in front of the $6CF3 pin: set_errflg (calls the error hook H.ERRO, then
; stores ERR), brk_release (waits for Ctrl-STOP to be released), scr_mode (the
; MSX1's SCREEN and WIDTH).

ev_f_paren:
                rst     $08
                db      '('
ev_f_inner:                                 ; behind the `(`
                call    ev_logic            ; DE = inner value (full expression)
                rst     $08                 ; the `)` must follow
                db      ')'
                ret

; RUN name, LOAD name [,R] and MERGE name.
ex_run_file:                                ; HL = the name
                or      1
                push    af
                call    lod_name
                dec     e                   ; $FF: run it
                jr      lod_opt
ex_merge:
                xor     a                   ; Z = MERGE, NZ = LOAD and RUN
ex_load:
                or      a
                push    af                  ; a disk ROM's loader looks at this word
                call    lod_name
lod_opt:
                call    skip_comma
                jr      z,lod_run
                call    stmt_must_end
                ld      a,1                 ; NLONLY's: file 0 stays open while it is read
                jr      lod_open
lod_run:
                pop     af
                push    af
                jp      z,err_syntax        ; MERGE has no `,R`
                ld      a,'R'
                call    opt_letter
                ld      e,$FF
                ld      a,$81               ; and with ,R the other files too
lod_open:
                ld      (NLONLY),a
                push    de
                ld      e,1
                call    file_open0
                pop     de
                ld      a,e
                ld      (FILNAM),a          ; the mark the end of the file looks at
                ld      hl,(PTRFIL)
                ld      de,7
                add     hl,de
                bit     7,(hl)
                jr      z,lod_lines
                pop     af                  ; a program in tokens: the disk ROM's, which doesn't come back for LOAD and RUN
                jr      z,lod_badmode
                push    af
                call    H_BINL              ; without a disk ROM it is read like any other: a cartridge's device that sets the bit counts on it
                jr      lod_lines
lod_badmode:
                xor     a
                call    fch_do_close_ch
                jp      gp_bfm              ; Bad file mode
lod_lines:
                pop     af
                call    nz,new_prog
                ld      e,0
                call    fch_use
                call    curlin_direct
repl_file:
                jp      repl_quiet          ; the prompt reads the lines

; --- zb_frestr: FRESTR ($67D0), for code outside BASIC: VALTYP must be 3, or Type mismatch; DAC+2 = a string's descriptor,
; which goes if it is the newest temporary. Out: HL = the descriptor. Clobbers A, DE.
zb_frestr:
                rst     $28
                jp      nz,err_type
                ld      hl,(DAC+2)
; --- str_drop: HL = a string: if it is the newest temporary, it goes (Z). Keeps HL; clobbers A, DE.
; H.FRET finds the string in DE, as on the references (evidence/hooksweep.py).
str_drop:
                ex      de,hl
                call    H_FRET
                ld      hl,(TEMPPT)
                dec     hl
                dec     hl
                dec     hl
                rst     $20
                ex      de,hl
                ret     nz
                ld      (TEMPPT),hl
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    53
                include "basic/mcl.asm"
MCL_PART        defl    1
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    7
                include "basic/mcl.asm"
MCL_PART        defl    31
                include "basic/mcl.asm"
MCL_PART        defl    6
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
