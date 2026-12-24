; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, moved out of basic/field.asm; the provenance stated there applies.
; No disassembly.
; pgmedit.asm -- zerobas-sub page 1 (SUBROM_IDX_SCRSTMT): the statement halves of the
; program-editing verbs DELETE, RENUM and AUTO (docs/spec-sub2-p0cb.md §5). Reached
; through scr_tenant (sub/scrstmt.asm), which forwards every token but its own four
; here; it calls main back through p1cb (docs/spec-sub2-p0cb.md §6).
;
; The verbs' engines are the sub ROM's lineedit tenant (sub/lineedit.asm le_delrange /
; le_renum / le_renum_next / le_auto: parse, validations, delete walk, renumbering
; passes, AUTO's argument parse), reached through main's le_call_op via p1cb, so that
; tenant runs one CALSLT deeper.
;
; Stays in main, reached through p1cb:
;   le_call_op       the lineedit tenant's call
;   print_string / list_num / print_in_hl   RENUM's report (print_in_hl is the
;                    error abort's " in <HL>" + CRLF)
;   rn_undefined     data in main's page 0, read by print_string (main's page 0 is
;                    mapped while a page-1 tenant runs)
; and as continuations (returned in DE, never p1cb'd):
;   end_line_end     DELETE and RENUM end the line and the run (R-D8, R-RN16)
;   exa_loop         AUTO's modal loop: it blocks on the keyboard (rl_loop) and
;                    stores every line it reads (dispatch_line), so it runs in main
;                    at the statement's own SP, off this tenant's CALSLT frame
;
; Main's three entry labels share ex_screen's one byte, `ld c,a` in front of ex_scr
; (basic/program.asm): exec_stmt hands a handler A = its token
; (tests/test_stmt_dispatch.py asserts it).
;   in   HL = the cursor on the statement token (exec_stmt's contract)
;        A = C = the token
;   out  DE = the main continuation (above); HL is not read by either
; A raise reached through p1cb never returns (raise_error resets SP and runs main's
; error path with main's pages mapped). ls_raise (A = the ERR code) and ls_end_line
; (the end_line_end continuation) are sub/loadsave.asm's.
;
; Stack, counted from the statement's SP (S, ex_scr's entry): this tenant runs at
; S-14 (scrstmt.asm's header) and a p1cb adds 6, so a main routine p1cb'd from here
; is entered at S-20, 18 B deeper than when main called it directly. le_call_op then
; runs the lineedit tenant 16 B below its entry.
;   DELETE / RENUM / AUTO's parse   the lineedit tenant at S-36, 18 B deeper
;   RENUM's report   print_string / list_num / print_in_hl entered at S-20, 18 B
;                    deeper (print_in_hl's own `push hl` 2 B more)
;   AUTO's loop      exa_loop at S, a continuation after exs_tail's `push de / ret`
; RENUM runs nested here, report loop included: it ends the run (R-RN16), and its
; loop is bounded by the program's dangling references -- it waits on nothing.
; Interrupts: the tenant enters under sr_slot's DI; the first nested le_call_op
; comes back through sr_slot's `ei`, so the report prints and the tenant returns
; with interrupts on (an interrupt takes main's $0038, whose work is all in page 0).
;
; The code is otherwise main's, statement for statement: the same LE_OP order, status
; decoding, CONTVALID cleared on a succeeding DELETE only, and end-of-run continuation.

; --- the dispatch -------------------------------------------------------------
pe_tenant:                                  ; A = C = the token (scr_tenant's tail)
                cp      DELETE_TOKEN
                jr      z,pe_delete
                cp      AUTO_TOKEN
                jr      z,pe_auto
                ; falls through: RENUM_TOKEN is the only other token sent here

; ===========================================================================
; RENUM [<new>][,[<old>][,<inc>]]
; ===========================================================================
; docs/spec-basic-editverb.md §3.2, measured in
; docs/editverb-msx1-characterization.md §2. The whole verb is the lineedit
; tenant's (le_renum); this is the marshalling head plus the printing the tenant
; cannot do.
; `Undefined line <n> in <m>` is emitted once per dangling reference (R-RN9:
; `1 ON 1 GOTO 77,88` prints two, both `in 1`), and rendering it needs print_string
; + list_num, main page-1 code a page-1 tenant cannot reach. So the tenant stops at
; each one, hands back the pair in RN_TGT / RN_LINE, and this head prints it and
; re-enters with LE_OP_RENUM_NEXT. The tenant's cursor lives in RN_PTR across the
; round trip, so that cell may not alias the SL_* block.
; It is not an error (R-RN10): ERR stays 0, ON ERROR does not trap it, and the
; renumbering happens anyway (`1 GOTO 77` becomes `10 GOTO 77`). So status 1 is a
; report and only status >= 2 reaches raise_error.
pe_renum:
                ld      (RN_PTR),hl         ; the statement cursor, on the token
                ld      a,LE_OP_RENUM
per_call:
                ld      ix,p0_le_call_op
                call    p1cb                ; A = LE_STATUS, Z = ok
                ; R-RN16: done -> the run stops, as DELETE and LIST do.
                ; CONTVALID is deliberately not cleared and vars_reset not run
                ; (R-RN17, measured on both references with lines that move:
                ; `1 A=7/RUN/RENUM/PRINT A` reads 7, and
                ; `1 STOP/2 PRINT 5/RUN/RENUM/CONT` still prints 5). No byte
                ; changes length, so neither the variables nor the CONT address
                ; has moved.
                jp      z,ls_end_line       ; 0 = the whole renumbering is done
                cp      1                   ; A = LE_STATUS: >= 2 is the ERR
                jp      nz,ls_raise         ; code itself (2 for R-RN14/15, 5 for
                                            ; R-RN11/12/13); raises
                ld      hl,p0_rn_undefined  ; 1 = report one dangling reference
                ld      ix,p0_print_string
                call    p1cb
                ld      de,(RN_TGT)
                ld      ix,p0_list_num
                call    p1cb                ; the target, bare unsigned decimal
                ld      hl,(RN_LINE)        ; R-RN8: the containing line's old
                ld      ix,p0_print_in_hl   ; number (`in 1`, not `in 10`): main's
                call    p1cb                ; " in <HL>" + CRLF (the error abort's)
                ld      a,LE_OP_RENUM_NEXT
                jr      per_call

; ===========================================================================
; DELETE [<lo>][-[<hi>]]
; ===========================================================================
; docs/spec-basic-delete.md, measured in docs/delete-msx1-characterization.md.
; The whole verb (argument parse, two validations, delete walk) is the lineedit
; tenant's (le_delrange). The grammar is `[$0E lo] [$F2 [$0E hi]]`, pure token
; bytes, so the argument marshals as one pointer (spec §3.1, measured both ways, §7 K6).
; Nothing comes back but a status (R-D8): DELETE ends the line and the program on
; both paths (success via ENDFLAG, failure via raise_error), so the advanced cursor
; has no reader. `DELETE 20:B=9` leaves B at 0 with ERR 0 on both references: the
; ':' is accepted and then abandoned.
pe_delete:
                ld      (SL_DELPTR),hl      ; the statement cursor, on the token
                ld      a,LE_OP_DELRANGE
                ; LE_STATUS is the ERR code itself for this op (basic/sysvars.inc):
                ; 0 = ok, 2 = R-D6 trailing junk, 5 = R-D2 (the high end names no
                ; stored line) or R-D4 (lo > hi).
                ld      ix,p0_le_call_op
                call    p1cb                ; A = LE_STATUS, Z = ok
                jp      nz,ls_raise         ; A = the ERR code; never returns
                ; R-D7: a succeeding delete is a program edit. The tenant has already
                ; run relink + vars_reset; CONTVALID is cleared here and only here,
                ; since a failing delete must leave the CONT point alone (its CONT
                ; still resumes).
                ld      (CONTVALID),a       ; A = 0 (the Z above)
                ld      ix,p0_fch_close_all ; the open files are closed, as NEW does
                call    p1cb
                ; R-D8: the run stops, as with END: the run loop tests ENDFLAG right
                ; after `exec` returns, before it dereferences CURLINE (which points
                ; into the text just memmoved).
                jp      ls_end_line         ; main's `jp end_line_end`

; ===========================================================================
; AUTO [<start>][,<inc>]
; ===========================================================================
; docs/spec-basic-editverb.md §3.3. The argument is parsed by the lineedit tenant
; (le_auto, into AU_NUM / AU_INC); the modal loop is main's exa_loop
; (basic/program.asm), this tenant's continuation (see the header).
pe_auto:
                ld      (RN_PTR),hl         ; the statement cursor, on the token
                ld      a,LE_OP_AUTO
                ld      ix,p0_le_call_op
                call    p1cb                ; A = LE_STATUS, Z = ok.
                                            ; 2 = R-AU9 trailing junk, 5 = R-AU5
                                            ; (increment 0, which bare
                jp      nz,ls_raise         ; `AUTO ,` reduces to)
                inc     a                   ; -> 1: read_line polls from here on
                ld      (RL_AUTO),a
                ld      de,p0_exa_loop      ; the loop, in main (a continuation)
                ret
