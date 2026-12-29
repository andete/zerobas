; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, no disassembly.
; catalias.asm -- small routines of main page 1, reached by `call` only, included from
; basic/main.asm in front of the $6CF3 pin: set_errflg (calls the error hook H.ERRO, then
; stores ERR), brk_release (waits for Ctrl-STOP to be released), scr_mode (the
; MSX1's SCREEN and WIDTH).

; lg_apply: HL = lhs, DE = rhs, BC = apply leaf -> DE = result.
; The byte loop is shared; each leaf is the 2-3 byte ALU core that actually
; distinguishes the six operators. `ld e,d` slides the rhs high byte into E so
; every leaf can name its operand as `e` in both passes.
lg_apply:
                ld      a,l
                call    lg_go
                ld      l,a
                ld      a,h
                ld      e,d
                call    lg_go
                ld      h,a
                ex      de,hl               ; DE = result
                ret

; fn_fpos -- FPOS(n), DE = n. Only a cartridge's file has an answer: a built-in device is Illegal function call, and
; a disk's file, a closed one and file 0 are Internal error, after the hook. Evidence: evidence/devcart_probe.py.
fn_fpos:
                add     a,a
                call    H_SAVD
                call    get_byte2
                ld      a,d
                or      e
                call    nz,fch_check        ; 5 / 52
                ld      a,e
                call    ms_blk              ; HL = the block, Z = closed
                jr      z,fps_hook
                ld      c,2                 ; ext_fn asks 18 - C
                call    ext_fn
fps_hook:
                ld      (DAC+2),de          ; the number in DAC, as LOF and LOC have it
                call    set_factyp2
                call    H_FPOS
                ld      a,51                ; Internal error
                jp      raise_error

; list_all: the whole program, for SAVE ,A.
list_all:
                ld      hl,(TXTTAB)         ; the program's start (a cartridge's is TEXT+1)
                ld      bc,$FFFF
; --- list_walk: the lines from HL on up to number BC, each as its number, a blank, its text and CR LF, through pchar: on the screen for
; LIST, on the printer for LLIST (PRTFLG), into file 0 for SAVE ,A (PTRFIL).
list_walk:
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      a,d
                or      e
                ret     z                   ; the program's end
                call    isflio              ; its hook, as on the references
                push    de                  ; [the next line]
                push    bc                  ; [the last number]
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      a,c
                sub     e
                ld      a,b
                sbc     a,d
                jr      c,lst_stop          ; the lines stand in order
                push    hl                  ; [its text]
                ; `.` is the last line listed, by LIST and by SAVE ,A (docs/spec-basic-dotline.md, 2; measured on the CF-3300).
                ld      (DOT),de
                call    list_num
                ld      a,' '
                rst     $18
                pop     hl
                call    list_body
                call    text_line           ; the text is no string for the hooks, only the number is
                pop     bc
                pop     hl
                jr      list_walk
lst_stop:
                pop     bc
                pop     de
                ret

rp_end:
                call    H_PRGE
                call    txt_mode            ; before H.READ, as on the references; after an error or a Break it is the other way round
                call    ms_crdonz
                call    is_direct
                jp      z,repl
                ld      a,(ONEFLG)
                or      a
                ld      a,21                ; No RESUME
                jp      nz,raise_error
                ld      hl,(SAVTXT)
                call    cont_record
                jp      repl

; --- end_line_end: the run or the typed line is over ------------------------
; From any depth: to the prompt, which takes the stack back.
; Shared by END, LIST/LLIST, DELETE, RENUM and AUTO's stop.
; --- ex_new: NEW as a STATEMENT, not just a direct-mode command --------------
; NEW erases the program AND stops (as the VG-8020): `10 PRINT"[A]":NEW` / `20 LIST`
; prints `[A]` then `Ok` with no listing. Otherwise `exec` would walk a
; program that no longer exists. Sited immediately above `end_line_end` so the stop
; is a fall-through.
; Evidence: evidence/kwdrain_newdefect.py@75c35e018.
                                            ; (ex_new and the end_line_end it falls
                                            ; into live in basic/files.asm in the
                                            ; shipping build)

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    50
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    7
                include "basic/mcl.asm"
MCL_PART        defl    47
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
