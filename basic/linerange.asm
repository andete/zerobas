; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; linerange.asm -- line numbers behind LIST, LLIST, DELETE, RENUM and AUTO; DELETE; AUTO.
;
; CLEAN-ROOM: original code from docs/listrange-msx1-characterization.md, docs/editverb-msx1-characterization.md and
; evidence/linestore_probe.out. No disassembly.

; --- prg_range: HL on the statement's token; [<first>][-[<last>]] up to the statement's end, anything else is a Syntax error. HL = the first
; line that is not below <first>, BC = <last>, 65535 when it is left out.
prg_range:
                ld      a,(hl)
                ld      de,0
                call    prg_num
                push    de                  ; [first]
                jr      c,prr_one           ; alone it is the last one too
                dec     de
prr_one:
                cp      MINUS_TOKEN
                jr      nz,prr_end
                rst     $10
                ld      de,$FFFF
                call    prg_num
prr_end:
                call    stmt_must_end
                pop     bc
                push    de
                call    find_line_bc
                pop     bc
                ret
; prg_end: HL on the statement's end, or it is a Syntax error.
stmt_must_end:                              ; HL is where the last value ended: Syntax error if the statement goes on
                dec     hl
                rst     $10
                ret     z
                jp      err_syntax
; blk_ext -- HL = a block: CF = 1 when ext_call has to do with its file: a cartridge's, or one on GRP:, CRT:, LPT: or CAS:. All
; registers are kept.
blk_ext:
                push    bc
                ld      b,a
                call    blk_dev
                jr      c,bex_yes
                cp      16 + 4              ; page 0 of slot 0-1: the first behind the drives'
                ccf
bex_yes:
                ld      a,b
                pop     bc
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

; --- DELETE: the last line has to be there, and not in front of the first one: else ERR 5.
ex_delete:
                call    prg_range
                call    lines_to_numbers    ; (also when it is refused, as on the references)
                push    hl                  ; [the first line]
                call    find_line_bc
                jr      nc,prg_illegal
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; what comes behind the last one
                pop     hl
                rst     $20
                jr      nc,prg_illegal
                jp      del_do              ; basic/expr.asm
; prg_step: DE, the step, is behind HL's statement: it may not be 0.
prg_step:
                call    stmt_must_end
                ld      a,d
                or      e
                ret     nz
prg_illegal:
                jp      err_illegal
