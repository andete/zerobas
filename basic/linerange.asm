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
; ms_open0 -- MS-BASIC's $6AFA, which a disk ROM calls (CALBAS) for BLOAD, BSAVE and COPY: file 0 opened by the name in
; FILNAM. in: D = the drive, E = NULO's mode (1 reads, 2 writes); PTRFIL = the block after it. HL and DE kept.
; Evidence: evidence/xdiskentries_regs.out.
ms_open0:
                push    de
                call    file_open0
                pop     de
                ret

; HL = a descriptor: if its bytes lie between DE and BC it is the best so far. HL ends behind it.
sgc_see:
                ld      a,(hl)
                inc     hl
                or      a
                ld      a,(hl)
                inc     hl
                jr      z,sgcs_next          ; an empty one has no bytes
                push    hl
                ld      h,(hl)
                ld      l,a
                rst     $20
                jr      c,sgcs_no
                push    hl
                or      a
                sbc     hl,bc
                pop     hl
                jr      nc,sgcs_no
                ex      de,hl
                pop     ix
                push    ix
sgcs_no:
                pop     hl
sgcs_next:
                inc     hl
                ret

; out_of_memory: every Out of memory a statement or an expression runs into, as on the
; VG-8020: the stack of FOR, GOSUB and trap records is emptied, so a trapped one leaves the
; handler room to work in, and a RETURN there is `RETURN without GOSUB`. A typed ERROR 7 and
; Out of string space empty nothing. Evidence: probes/basic/basic_probe_memedge.py.
out_of_memory:
                call    ctl_reset
                ld      a,ERRNO_OOM
                jp      raise_error

fmk_back:
                ei                          ; a CALLF returns DI
                jp      usr_value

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
