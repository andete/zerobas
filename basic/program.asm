; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; program.asm -- the stored numbered-line program and everything that runs it.
;
; A *stored* program is numbered lines kept in the real MSX line-link format at the
; real text base ($8001). This file holds the editor logic that decides, per input
; line, whether to store it, run the program, or clear it (dispatch_line, dl_store),
; and the program run loop (run_prog, rp_*), which walks the stored lines
; top-to-bottom and feeds each line's token body to `exec`. Around the loop are
; the control statements and their bookkeeping:
;   * program control and interruption: NEW, STOP, CONT, the break handler
;     (do_break) and the message printers (print_msg, print_in_lineno);
;   * GOSUB / RETURN and the FOR / NEXT frames (ex_gosub, ex_return, ex_next);
;   * READ / RESTORE, ON ... GOTO / GOSUB, and ON ERROR GOTO;
;   * the statement heads for the disk, screen and file verbs (ex_save, ex_load,
;     ex_screen, ex_open, ex_close, ...), most of which only forward to code in the
;     sub-ROM or the disk ROM, and ex_ff_stmt, the dispatch for statements that
;     start with the $FF prefix.
;
; Line-link format (one line):
;     [link:2 LE] [lineno:2 LE] [crunched tokens...] [00]
; The program ends with a link word of $0000. `link` is the absolute address of
; the next line's link field; it is recomputed (`relink`) after every edit, so
; the bytes are identical to a reference ROM's for the same program.
;
; CLEAN-ROOM: the leading line number is parsed as plain ASCII *before* crunch
; (no token involved), and RUN/NEW are recognised as editor commands before
; crunch. Control-flow keyword tokens and the $0E line-number-reference code come
; from the MSX2 Technical Handbook (Table 2.20 / Figure 2.12, an allowed source;
; see sysvars.inc and spec-controlflow.md). The line-link layout + text base are
; allowed-source / oracle-confirmed. No disassembly.

; --- dispatch_line: decide what to do with the freshly read LINEBUF ----------
; Called by the REPL after read_line. Leading digit -> store/replace/delete a
; numbered line; "RUN" -> run; anything else -> direct execution.
; Tail-calls into a handler that returns to the REPL.
dispatch_line:
                ld      hl,LINEBUF
                call    skipsp_test
                jr      z,dl_quiet          ; blank line -> nothing to do, no prompt
                cp      '0'
                jr      c,dl_cmd
                cp      '9'+1
                jr      c,dl_store          ; leading digit -> numbered line
dl_cmd:
                ld      (PRMWANT),a         ; first char of a direct command (printable, so
                                            ; bit 5/6 set) survives dl_quiet's `res 1` in
                                            ; any nested store
                ld      de,run_kw
                call    is_cmd
                call    c,dl_bare           ; only the BARE `RUN` is the REPL's own; RUN
                jp      c,dl_run            ; with an argument is crunched (see dl_bare)
                                            ; `jp`: dl_run is out of `jr` range
                ; NEW is not matched here: it is a statement, so a typed NEW is
                ; crunched and executed like any other.
                ; direct mode: crunch the whole line and execute it now
                ld      hl,LINEBUF
                ld      de,TOKBUF
                call    tokenise
                ld      a,(TKOVF)           ; float-literal crunch-time overflow (basic/
                or      a                   ; float.asm) -> reject the whole line, own
                jr      nz,dl_overflow      ; wording; never execute/store
                                            ; DIRECTF is derived in rp_exec, which this
                                            ; path always reaches before any statement runs
                ld      (SAVSTK),sp
                ; --- direct-mode control flow (docs/spec-basic-direct-ctrl.md §3) ---
                ; The typed line runs as a line of its own through the run loop, so GOTO, RETURN and
                ; NEXT work from it. CURLINE = dir_line is what makes it the direct line.
                ld      hl,dir_line
                ld      (CURLINE),hl
                xor     a                   ; left at 1 by the last END or STOP
                ld      (ENDFLAG),a
                ld      hl,TOKBUF
                jp      rp_exec             ; unwinds to the REPL at end of line
dl_store:
                call    parse_lineno        ; HL -> first digit; BC = number, HL at the
                                            ; body (parse_lineno eats the one separator
                                            ; blank itself, so no skip_spaces here)
                ; A line number past 65529 is refused (as both references): `Syntax error`, nothing stored,
                ; ERR reads 2 (65529 is accepted). Unguarded, `99999 REM` would wrap to
                ; line 34463 silently.
                ld      a,b
                cp      high (LINENO_CEIL+1)
                jr      c,dl_lnok
                ld      a,c
                cp      low (LINENO_CEIL+1)
                jr      c,dl_lnok
                ld      a,2                 ; ERR 2
                call    set_errflg
                ld      hl,err_syntax       ; low-region string pool (arrays.asm)
                jr      dl_ovf_report       ; reports and returns to the REPL. Like the
                                            ; overflow arm this does not call raise_error:
                                            ; the error happens at line ENTRY, and
                                            ; raise_error's trap arm would jump INTO a
                                            ; finished program on a mistyped line.
dl_lnok:
                push    bc                  ; guard line number across tokenise
    IF CLEARPOOL
                ; Publish the variable-region ceiling for the lineedit tenant, which
                ; bounds the store: STKTOP (= strheap_varceil() at rest), set by
                ; sh_ctl_reset at every clear_vars. Without it a program could grow
                ; past HIMEM into the string and variable area.
                ;
                ; `push hl` is required: HL is tokenise's source cursor (parse_lineno
                ; left it at the body) and fch_ctx_addr returns its result in HL.
                ; BC is already saved by the push above; fetching here rather than
                ; beside `jp store_line` keeps fch_ctx_addr from eating the line number.
                ; fch_ctx_addr's IX contract is met by argument: store_line reaches the
                ; tenant through le_call_op, which loads IX itself.
                ; Guarded because the CLEARPOOL=0 build has no sh_chan_addr.
                ; Evidence: evidence/prgend_overrun.py.
                push    hl                  ; tokenise's source cursor
                ld      hl,dir_line         ; an error in storing the line is a typed line's:
                ld      (CURLINE),hl        ; no line number, ERL 65535
                ld      a,1
                ld      (DIRECTF),a
                ld      hl,(STKTOP)         ; the variable ceiling that clear_vars
                                            ; (sh_ctl_reset) publishes
                ; The store must also leave the stack its reserve: the machine stack
                ; descends from the pool's top, and growing the program pushes the
                ; variable area up behind it, so a store bounded only by the varceil
                ; would walk the variables into the live stack. Same reserve as
                ; ctl_alloc keeps below the frontier (docs/spec-basic-spmerge.md §9).
                ; STK_STORE_RESERVE: the VG-8020's store edge, sysvars.inc.
                ld      de,-STK_STORE_RESERVE
                add     hl,de               ; -= STK_STORE_RESERVE
                ld      (SL_CEIL),hl
                pop     hl
    ENDIF
                ld      de,TOKBUF
                call    tokenise            ; crunch the remainder of the line
                ld      a,(TKOVF)
                or      a
                jr      nz,dl_overflow_pop
                pop     bc
                ld      hl,TOKBUF
                call    store_line          ; OOM raises and never returns here
                ; A stored or deleted line discards the FOR / GOSUB stack (as the VG-8020): their
                ; resume pointers point into text the edit moved. Done here, in main
                ; after the tenant returned, because ctl_reset crosses into the sub ROM
                ; and the store runs inside the lineedit tenant. (DELETE / RENUM /
                ; MERGE are not this path.)
                call    ctl_reset
; The two silent exits: a stored/deleted line, an empty Enter. `res 1` silences only
; repl's own 2; a direct command's character keeps its prompt.
dl_quiet:
                ld      hl,PRMWANT
                res     1,(hl)
                ret
dl_overflow_pop:
                pop     bc                  ; balance the stack (line number now unused)
dl_overflow:
                ; TKOVF carries the reject reason and is itself the ERR code (6 float
                ; literal overflow, 25 crunched body too long); both messages are
                ; sub-ROM-hosted and the tenant picks the text off ERRFLG. Either way the
                ; line is never executed or stored.
                ;
                ; This reports rather than calling raise_error: the error happens at
                ; line ENTRY, and raise_error's trap arm does `ld sp,(SAVSTK)` + `jp
                ; go_fresh` whenever a handler is armed -- from the REPL that would jump
                ; INTO a finished program on a mistyped line. The reference cannot trap
                ; it either. Both references read ERR 6 for the float-literal reject.
                ld      a,(TKOVF)
                call    set_errflg          ; the reject reason IS the ERR code
                ld      hl,err_subhosted    ; ERR 6 -> em_overflow, 25 -> em_linebuf_overflow
dl_ovf_report:
                ; Shared tail of both line-entry errors (crunch reject and line number
                ; out of range): ERL := 65535 on both references, the direct-mode sentinel that
                ; record_error_line (interp.asm rel_direct) writes for a direct-mode
                ; runtime error. ERRLIN only; `.` (DOT) is not written by a direct-mode
                ; error.
                ; DE rather than HL because HL is the message pointer, this tail's input.
                ld      de,65535
                ld      (ERRLIN),de
                                            ; The line-number-out-of-range arm reaches
                                            ; print_msg by `jr` to this label, never
                                            ; naming print_msg, so a grep for callers of
                                            ; print_msg does not list it. It passes
                                            ; err_syntax, a resident low-region string,
                                            ; so it does not reach pm_sub -- but it would
                                            ; if err_syntax were ever migrated.
                jp      print_msg           ; reports and returns to the REPL
; --- dir_line: the virtual line a typed line executes under -----------------
; docs/spec-basic-direct-ctrl.md §3. Laid out exactly like a stored line's
; header -- [link:2][lineno:2] -- so the run loop needs no direct-mode special
; case: CURLINE := dir_line and every existing path just works.
;
; It lives in ROM: it is constant, nothing can corrupt it, and it claims no RAM.
; The two words OVERLAP by design -- the link points at the lineno field, whose
; value 0 is simultaneously the $0000 end-of-program marker. So running off the
; end of a typed line takes the loop's ordinary fall-through (CURLINE := link) and
; then its ordinary "$0000 link -> end of program" exit, back to the REPL. It is
; deliberately not the stored program's own end marker at (PRGEND): a typed `NEW` /
; `LOAD` / line edit moves that mid-line.
;
; The lineno field is never printed: print_in_lineno and record_errline are the
; only readers of CURLINE+2 and both take their DIRECTF branch first. Its value is
; 0, so even a missed gate would print "in 0", not garbage.
; --- dl_bare: is the REPL keyword at (HL) FOLLOWED BY AN ARGUMENT? ------------
; `is_cmd` matches when the next input byte is a delimiter (end, SPACE or ':'),
; which tells `RUN` from `RUNNER` but is no "takes no argument" test: `RUN 20`,
; `RUN A$` and `RUN "name"` would all match the bare-RUN fast path and lose their
; argument. Only the bare form belongs on the fast path; everything else is
; crunched and reaches `do_run` as a statement, which handles the argument.
;   in: HL -> the keyword.  out: CF set iff nothing but ':' or end follows.
;   HL is preserved; the caller still needs it.
; Measured against the CF-3300: `RUN 20` runs from line 20; `RUN "f"` and `RUN A$` are File not found.
; (dl_bare's body is in basic/files.asm.)

; Evidence: evidence/fnamedev_probe.py.
dl_run:
                jr      run_prog

; --- is_cmd: does the word at (HL) match the uppercase template at (DE)? ------
; CF set iff (HL) case-folds to the 0-terminated template AND the next input
; byte is a delimiter (end / space / ':'), so "RUN" matches but "RUNNER" does
; not. HL and DE are preserved. Clobbers A, C.
is_cmd:
                push    hl
                push    de
ic_lp:
                ld      a,(de)
                or      a
                jr      z,ic_endword        ; template consumed
                ld      c,a
                ld      a,(hl)
                call    upcase
                cp      c
                jr      nz,ic_no
                inc     hl
                inc     de
                jr      ic_lp
ic_endword:
                ld      a,(hl)
                or      a
                jr      z,ic_yes
                cp      ' '
                jr      z,ic_yes
                cp      COLON
                jr      z,ic_yes
ic_no:
                pop     de
                pop     hl
                or      a                   ; CF clear
                ret
ic_yes:
                pop     de
                pop     hl
                scf
                ret

; (parse_lineno lives in basic/vars.asm)

; --- new_prog: clear the stored program (NEW) --------------------------------
; Empty program = a $0000 link word at the text base. Clobbers A, HL.
; (new_prog's body is in basic/files.asm.) NEW is the only thing that clears TRON;
; the tail `jp vars_reset` rebases both the scalar region (ARYTAB = PRGEND+2) and the
; array area's "no arrays" sentinel (docs/concepts/variables.md;
; docs/spec-basic-arrays-slice4b-scalar-reloc.md §3b).

; --- run_prog: execute the stored program (RUN) ------------------------------
; RUN closes the files, clears the variables and the control stacks, then runs lines from GOTOTGT on.
; There is one place where a program goes on, go_stmt, and every jump ends there: GOTO, GOSUB, a trap and
; an error handler at a line's start, RETURN, NEXT, RESUME and CONT inside a line. They jump to it from
; whatever depth they are at; it takes the stack back to the loop's own. A line that ends without a jump
; returns to rp_ran, which goes to the next line or, after END or STOP (ENDFLAG), to the prompt.
run_prog:
                ld      hl,(TXTTAB)         ; the program start (a cartridge program sits at TEXT+1)
                ld      (GOTOTGT),hl        ; bare RUN: start at the top
run_prog_at:                                ; RUN <lineno>: GOTOTGT = that line
                ; RUN closes every open file first (measured on the CF-3300). NEW and END do not
                ; close, which is why this sits here and not in clear_vars.
                call    fch_close_all       ; nothing live: GOTOTGT is in RAM
                call    hstke               ; RUN, once
                call    hrunc               ; RUN, once
                call    clear_vars
                call    vars_reset          ; a fresh RUN has no live scalars/arrays;
                                            ; PRGEND is already correct here. Not
                                            ; redundant: clear_vars does not call
                                            ; vars_reset (docs/concepts/variables.md;
                                            ; docs/spec-basic-arrays-slice4b-
                                            ; scalar-reloc.md §3b, §13a-F1).
                xor     a
                ld      (ENDFLAG),a
                ; ONELIN is disarmed by vars_reset (basic/arrays.asm), called above; the
                ; reference disarms it whenever the variable world is reset (RUN, NEW,
                ; CLEAR/MAXFILES and every program edit); docs/spec-basic-onelin-reset-scope.md
                ; §4, §7.
                ld      (ONEFLG),a          ; not inside a handler at RUN start (A is
                                            ; still 0 from the xor a above)
                ; trap_init is not called here: clear_vars already runs it.
                xor     a                   ; DATA pointer unpositioned (read seeks
                ld      (DATASTATE),a       ;  from the program start on first READ)
                ld      hl,(TXTTAB)         ; the program start (a cartridge program sits at TEXT+1)
                ld      (RESTORE_LINE),hl   ; DATA restores from the PROGRAM TOP even
                                            ; for RUN <lineno>: RUN resets the DATA
                                            ; cursor, and the start line does not move it
                ld      (SAVSTK),sp         ; run_prog's own return is the loop's word
                ld      hl,(GOTOTGT)
; go_line: HL = the line to go on with (its link field). go_fresh: CURLINE names it already.
go_line:
                ld      (CURLINE),hl
go_fresh:
                ld      hl,0
; go_stmt: HL = the statement to go on with, in the line CURLINE names; 0 = that line's start.
go_stmt:
                ld      a,h
                or      a                   ; Z: a line's start; no statement is below $0100. Carry clear
; go_same: with the carry set, the same for a place in the line that is running, so SAVTXT (HL is on a `:`,
; or on the line's end), DIRECTF and CURLIN need no work. The flags last until the jumps below.
go_same:
                ld      sp,(SAVSTK)
                ; The stack starts at the control stack's frontier. RETURN, NEXT and others only raise
                ; that frontier, so the room they give back is taken here. One word is live: the loop's
                ; return. SP is the frontier itself for a moment, which is safe: an interrupt pushes
                ; below it, and the frames are above.
                ; Evidence: evidence/spmerge_gosubdrain.py.
                pop     de
                ; z80flow: ld-sp -2
                ld      sp,(CSP)
                push    de
                ld      (SAVSTK),sp
                jr      c,rp_same
                jr      nz,rp_exec
                ld      hl,(CURLINE)
                ld      a,(hl)
                inc     hl
                or      (hl)                ; the link: 0 = the program's end
                ; Falling off the end while still owing a RESUME is an error (docs/spec-basic-err21-
                ; no-resume.md §3.1) (`No RESUME in <line>`): the test is a prefix, above everything else
                ; this exit does. On the arm that survives, ONEFLG is 0 by the test just
                ; below; on the other, the ERR 21 abort funnels through fre_abort_low,
                ; which clears ONEFLG unconditionally.
                ; A TYPED line ends by falling through dir_line's own $0000 link into
                ; this exit, so clearing ONEFLG here would kill the handler context on
                ; every benign direct line typed at a `Break in <handler>` prompt; the
                ; reference keeps it (docs/spec-basic-err21-no-resume.md §2.2).
                jr      nz,rp_notend
                ld      a,(ONEFLG)
                or      a
                jp      nz,e21_no_resume    ; basic/arrays.asm, low region
                ; Running off the end is a run stop (docs/spec-basic-cont-record.md §3.3, §2.1),
                ; so it records a resume point like
                ; every other one: CONTPTR = 0, the "re-enter FRESH at CONTLINE"
                ; sentinel (a real resume pointer is a text-area / TOKBUF address and
                ; is never $0000). CONTLINE is CURLINE, i.e. the address of the $0000
                ; end marker, so a CONT resumes here, re-detects end-of-program and
                ; returns to Ok silently, repeatedly, as the reference does.
                ; The record is idempotent at this exit: re-entering writes the same
                ; three values back. DIRECTF is stale-1 on that re-entry (the typed CONT
                ; line's), so cont_record skips; had it been 0 the values written would
                ; have been identical anyway (docs/spec-basic-cont-record.md §3.6).
                ld      hl,0
                jp      cont_record         ; tail call: ITS `ret` is the loop's own
                                            ; exit `ret`, at the same depth
rp_notend:
                inc     hl
                inc     hl
                inc     hl                  ; HL -> token body
                ; TRON: decorate this line with `[<lineno>]` before it runs
                ; (basic/missing.asm). This is the only fresh-line entry point, which
                ; gives the measured trace shapes without any extra test:
                ;   * a jump to a line and the step to the next line both pass here, so
                ;     both are traced;
                ;   * going on inside a line (RETURN, NEXT) does not, so it is silent.
                ; (FOR/NEXT traces [20][30][30][40]; GOSUB [40][20].)
                ;
                ; No direct-mode test is needed: a typed line runs via `jp rp_exec`
                ; (dispatch_line), which starts below this. The one case that comes
                ; back through here after a typed line, the fall-through off dir_line,
                ; returns to the REPL on the $0000 link above.
                ld      a,(TRACEFLAG)
                or      a
                call    nz,trace_line       ; preserves HL (the token cursor)
; HL = the statement about to run, CURLINE its line. STOP and CTRL-STOP are looked at by exec_stmt, at
; every statement. DIRECTF is worked out from CURLINE here, where every line entry passes
; (docs/spec-basic-direct-ctrl.md §5).
rp_exec:
                push    hl
                call    derive_directf      ; SAVTXT, DIRECTF and CURLIN
                pop     hl
rp_same:
                call    exec
rp_ran:                                     ; (NEWSTT $4601 goes on here too: basic/vars.asm)
                ld      a,(ENDFLAG)
                or      a
                ret     nz                  ; END / STOP
                ld      hl,(CURLINE)        ; on with the next line
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                jr      go_line

; --- end_line_end: ENDFLAG := 1, and the line is over -----------------------
; Shared by END, LIST/LLIST, DELETE, RENUM and AUTO's stop (docs/spec-basic-spmerge.md §8.3). Every `ret`
; that
; leaves `exec` has to become a jump (the stack merge needs zero words above the
; frontier at a statement boundary, docs/spec-basic-spmerge.md §8.1), so folding
; five of them into one leaves fewer sites to convert.
; --- ex_new: NEW as a STATEMENT, not just a direct-mode command --------------
; NEW erases the program AND stops (as the VG-8020): `10 PRINT"[A]":NEW` / `20 LIST`
; prints `[A]` then `Ok` with no listing. Hence it sets ENDFLAG; otherwise `exec` would walk a
; program that no longer exists. Sited immediately above `end_line_end` so the stop
; is a fall-through.
; Evidence: evidence/kwdrain_newdefect.py.
    IF BASICINT_PINS
                                            ; (ex_new and the end_line_end it falls
                                            ; into live in basic/files.asm in the
                                            ; shipping build)
    ELSE
ex_new:
                ; NEW takes no argument (as the VG-8020): `NEW 1` is `Syntax error` and the program
                ; survives, so the check comes first, before anything is cleared.
                ; Evidence: evidence/newarg_before.out.
                call    stmt_bare_end       ; Z iff the statement ends here
                jp      nz,stmt_error       ; anything else: ERR 2, nothing erased
                call    clear_vars          ; NEW clears variables too
                call    new_prog            ; then the stored program itself
                                            ; falls into end_line_end: ENDFLAG := 1,
                                            ; so the run loop returns to the REPL
                                            ; instead of walking erased text
end_line_end:
                ld      a,1
                ld      (ENDFLAG),a
                ret
    ENDIF
; --- derive_directf: DIRECTF := "the line CURLINE names is the TYPED one" ----
; It also sets CURLIN, the line's number. Clobbers A, HL.
;
; DIRECTF is derived, never carried: a sticky flag would be wrong in both
; directions, both measured on the VG-8020 (a direct `GOSUB 10` into a broken line 10 reports "Syntax error
; IN 10",
; and the RETURN back into the rest of the typed line reports a bare "Syntax error").
; docs/spec-basic-direct-ctrl.md §5.
; The high byte alone decides it. CURLINE's value set is small: a stored line's
; link address, always in [TXTBASE $8001, TXTMAX $BE00); dir_line; and dir_line+2
; (what the run loop's fall-through leaves after a typed line ends). ROM and the
; text area are disjoint, so the only address sharing dir_line's page is
; dir_line+2 -- and go_stmt returns to the REPL on that one before reaching rp_exec.
;
; It is a routine, not inline in rp_exec, because rp_exec is not the only place that
; needs it (docs/spec-basic-locarg.md §5): the ON ERROR re-raise restores the erroring statement's CURLINE
; and
; aborts through rerr_msg, which never passes rp_exec. The two cases that disagree
; fail in opposite directions: a typed disarm after a stored-line error must print
; the " in <line>" suffix, and a stored-handler disarm after a typed error must not
; print one (docs/spec-basic-onerr0.md §7). Opposite directions is why this is a
; derive and not a constant.
; (derive_directf's body is in basic/str-engine.asm; it is entered only by `call`, from
; rp_exec.)
rp_break:
                ; Consume the interrupt's CTRL-STOP latch: the VG-8020's interpreter
                ; leaves INTFLG 0 once it has handled the key, so a later ISCNTC does
                ; not break on a press BASIC already handled.
                ; Evidence: evidence/intflg_left_run.out.
                xor     a
                ld      (INTFLG),a
                ld      a,(DIRECTF)         ; direct mode: no trap machinery (see
                or      a                   ; es_trap) -> always the classic break,
                jr      nz,rp_do_break      ; reported as a bare "break" by do_break
                ; STOP trap (spec-traps-t1-stop-reslice.md §6/§12.3). `ON STOP GOSUB`
                ; + `STOP ON` makes the program unbreakable from the keyboard. While the
                ; STOP entry has bit 0 set the key never breaks (as the VG-8020); a press is
                ; latched as the entry's event and fires the handler once.
                ;   bit 0 set (ON 01; STOP after ON, or in the handler, 11) -> latch
                ;   bit 0 clear (OFF 00; STOP from OFF 10)                  -> the classic break
                ; A press under 11 cannot fire then, but the next STOP ON, or RETURN,
                ; re-raises TRAPPEND, so it fires exactly once afterwards; it never breaks
                ; out of the handler.
                ; Evidence: evidence/AE_trapref3.out (the interrupt only sets INTFLG),
                ; evidence/trapref_probe.py stop_stopped (STOP after ON latches).
                push    hl                  ; guard the resume stmt ptr across the entry test
                ld      hl,ZTRAP+ZTI_STOP*ZTRAP_ENTSZ
                bit     0,(hl)              ; ON or SERVICING -> sampled, never breaks
                jr      z,rp_real_break     ; OFF / suspended -> the classic break
                ; ...and only if the entry actually has a handler. With `STOP ON` but a
                ; cleared handler the VG-8020 breaks the program normally. This is
                ; the opposite of the KEY trap, where `KEY(n) ON` with an empty handler
                ; slot still swallows the key (docs/concepts/interrupts-and-traps.md); do not
                ; harmonise them. STOP tracks handler != 0, which is also what
                ; check_traps' fire condition requires.
                inc     hl
                ld      a,(hl)              ; handler LINK, lo
                inc     hl
                or      (hl)                ; ..or hi -> ZF iff the link is 0
                dec     hl
                dec     hl                  ; HL back to the state byte
                jr      z,rp_real_break     ; no handler -> the break happens normally
                ; No edge test: the latch is one press (as the VG-8020 for the ^C).
                push    hl
                call    KILBUF
                pop     hl
                set     2,(hl)              ; the entry's PENDING (ZTS_PENDING)
                call    trap_pend   ; wake the run-loop dispatcher
rp_brk_run:
                pop     hl                  ; HL = resume stmt ptr, intact
                ret                         ; back to es_latch's caller, whose trap
                                            ; dispatch fires it
                                            ; Evidence: evidence/jr_mapper.py.
rp_real_break:
                ; The break is edge-triggered on this path too: with `ON STOP GOSUB` +
                ; `STOP ON`, the handler running, and then `STOP OFF` while the key is
                ; still down, the VG-8020 answers `< 1 >` (the trap took the edge),
                ; not `Break in 50`. A press the trap took was consumed (INTFLG cleared
                ; at rp_break) and does not latch again while held, so there is no
                ; shadow to ask.
                ; Evidence: evidence/ctrlstop_probe.py.
                pop     hl                  ; HL = resume stmt ptr
rp_do_break:
                pop     de                  ; drop es_latch's return -- do_break's `ret`
                                            ; leaves at the CALLER's depth
                ; Ctrl-STOP pressed between lines/statements. HL = the statement
                ; that was about to run -> the CONT resume point. do_break records
                ; it, prints "Break in <line>", and sets ENDFLAG; we then return
                ; to the REPL (the run is suspended, not torn down).
                jr      do_break

; --- do_break: record a CONT resume point and report "Break in <line>" -------
; in: HL = the token position to resume at; CURLINE = the line being interrupted
;     (its link-field address). Used by both Ctrl-STOP (resume = next statement
;     to run) and the STOP statement (resume = statement after STOP).
; Saves CONTLINE/CONTPTR, raises CONTVALID, prints the break message, and sets
; ENDFLAG so the run loop unwinds back to the REPL. Clobbers A, BC, DE, HL.
do_break:
                call    cont_record         ; the shared record (below); a DIRECT-mode
                                            ; break records and invalidates nothing
                ; A break destroys the PLAY queue on both references (docs/spec-basic-gicini.md), and `CONT`
                ; does not
                ; bring it back. `psg_silence` lives in the low region (basic/sound.asm)
                ; and is reached from page 1 by an ordinary in-slot call. cont_record
                ; above has already consumed HL.
                call    psg_silence
                ld      a,1
                ld      (ENDFLAG),a         ; stop the run, fall back to the REPL
                ; report: "break in <lineno>" + CR/LF. The line number is at
                ; CURLINE+2 (the lineno field after the 2-byte link).
                call    txt_mode            ; `Break in 10` on the TEXT screen (as the VG-8020),
                                            ; as ra_abort does for an error, not into the bitmap
                ld      a,(CSRX)            ; a fresh line first when the cursor is
                cp      2                   ; mid-row (CSRX is 1-based), as an error
                call    nc,print_crlf       ; message does (as both references)
                ld      hl,brk_msg
                call    print_string
                ; The " in <lineno>" + CRLF tail is the shared print_in_lineno, which
                ; suppresses the suffix itself in direct mode (the reference prints a
                ; bare "Break" for a typed STOP), so this stays one unconditional jump.
                jr      print_in_lineno

; --- cont_record: record a CONT resume point ---------------------------------
; docs/spec-basic-cont-record.md §3.0. The run loop records where it stopped at
; every run stop, and the four stops differ only in the pointer they hand in:
;   do_break (STOP / Ctrl-STOP)  HL = the next statement to run
;   ex_end   (END, interp.asm)   HL = the position AFTER the END token -- mid-line
;   ra_abort (interp.asm)        HL = SAVTXT, the FAILING statement's own start
;   the end-of-program exit      HL = 0, the "re-enter FRESH at CONTLINE" sentinel
; in: HL = resume token position, or 0. CURLINE = the line to resume in.
; Clobbers A, HL.
;
; Direct mode records nothing and does not invalidate: with a live resume point
; underneath, the reference keeps it across a typed STOP, END, error and any
; ordinary typed line (spec §2.2). CONT does not consume what this records (spec
; §2.1): only RUN, NEW and a program edit clear CONTVALID.
    IF BASICINT_PINS
                                            ; (cont_record lives in basic/fat.asm in
                                            ; the shipping build)
    ELSE
cont_record:
                ld      a,(DIRECTF)
                or      a
                ret     nz                  ; direct mode: leave the resume point alone
                ld      (CONTPTR),hl        ; resume token pointer (0 = fresh-line entry)
                ld      hl,(CURLINE)
                ld      (CONTLINE),hl       ; line to resume in (link-field addr)
                inc     a                   ; A is still 0 -> 1
                ld      (CONTVALID),a       ; a CONT resume point is now live
                ret
    ENDIF

; --- print_in_lineno: " in <CURLINE lineno>" + CRLF --------------------------
; Shared by do_break ("break in <N>") and fre_abort_low (a runtime error's run-mode
; " in <line>" suffix). CURLINE = the current line's link-field address; the line
; number is the 2-byte field at CURLINE+2. ln_div_entry prints HL as a bare unsigned
; decimal. Clobbers A, BC, DE, HL. See docs/spec-basic-error-handling.md §5.4.
print_in_lineno:
                ; DIRECT mode names no line (docs/spec-basic-direct-ctrl.md §5): a typed
                ; `STOP` reports a bare "Break" and a typed error carries no suffix (as the VG-8020). The
                ; gate lives here, at the single place that reads CURLINE+2 for output,
                ; so do_break's tail stays one unconditional jump and the direct line's
                ; [lineno] field never has to be initialised. (fre_abort_low keeps its
                ; own DIRECTF test: it picks print_string vs print_string_stopcr, so it
                ; must branch before it prints.)
                ld      a,(DIRECTF)
                or      a
                jp      nz,print_crlf
                call    cur_lineno          ; HL = line number
print_in_hl:                                ; " in <HL>" + CRLF; the error abort names
                push    hl                  ; ERRLIN, which a bad DATA item sets to the
                ld      hl,in_msg           ; DATA line
                call    print_string        ; " in "
                pop     hl
                call    ln_div_entry
                jp      print_crlf

; --- print_msg_stopcr / print_msg: the message decoder -------------------------
; docs/spec-basic-msgenc-carve.md §4.3. Everything >= $20 is a literal, MSGESC_SUB
; is the one escape (a sub-ROM-hosted message), and the CRLF is emitted here
; instead of being baked into every message.
;
; This cannot go into print_string: print_string also carries user data
; (DETOKBUF, NUMBUF, FOUTBUF), so an escape check there would expand a phrase into
; a user's own program text the moment a string literal contained a CHR$(1).
; Messages get their own entry.
;
; print_msg_stopcr is the body-only primitive and print_msg the CRLF wrapper;
; fre_abort_low's DIRECTF test picks between them. Clobbers A (+ the HL walk);
; pchar preserves every register, so the abort path's depth-independence
; (D-CUR-D, basic/arrays.asm) is unchanged.
print_msg_stopcr:                           ; run mode: body only, no CRLF
pm_lp:          ld      a,(hl)
                inc     hl
                or      a
                ret     z
                cp      MSGESC_SUB          ; the sub-ROM-hosted marker -- the only
                jr      z,pm_sub            ; escape; every other byte is a literal >= $20
                rst     $18                 ; PRDEST sink (fre_abort_low zeroed it)
                jr      pm_lp

; --- pm_sub: the body lives in the sub-ROM (docs/spec-basic-msgsub.md §3.1) ----
; Sub-hosted ERR messages are emitted in sub-ROM PAGE 1 (SUBROM_IDX_ERRMSG) through
; BIOS CHPUT. The tenant reads ERRFLG itself, so nothing marshals; HL is guarded only
; for the fall-through below.
;
; Why a copy here: print_string and print_msg
; are in main page 1, which a page-1 CALSLT switches out, and check_tenant_closure
; --page1 enforces "no main-page-1 escape". So the sub-ROM cannot call back into this routine, and
; duplicating a nine-instruction CHPUT loop sub-side is contract-forced.
;
; `ret nc` / `jr pm_lp` is the absent-sub-ROM degradation, and why err_subhosted is
; one byte sited directly before err_unprintable (basic/interp.asm): subrom_call
; returns CF=1 without calling when there is no sub-ROM; the loop then resumes at the
; NEXT byte, the `U` of `Unprintable`. (A tokenised program can arrive from tape or
; disk, so the absent case is reachable.)
;
; Nothing rides back but CF. `A` is not preserved across CALSLT (basic/float-arith.asm)
; and subrom_call's own CF means "absent", never a tenant result, so the tenant cannot
; say "not my code" and must answer every code, out-of-table ones with its own
; `Unprintable error`. That is what lets rerr_unprintable route the whole out-of-dense
; range here. `pop hl` does not disturb the flags, so the CF tested below is still
; subrom_call's.
;
; Callers: fre_abort_low (abort path, SP reset), ex_cont_no (`jp print_msg` at
; statement level), dl_overflow (`jp print_msg` at line entry; its caller is `repl` or
; mrg_storeline, the ASCII LOAD/MERGE reader in basic/files.asm). The push/pop fence
; below makes BC, DE and IX survive, so a new caller need not re-derive that they
; tolerate the CALSLT clobber.
pm_sub:         push    bc                  ; the fence: BC/DE/IX survive
                push    de
                push    ix
                push    hl                  ; the fall-through pointer, not an arg
                call    sr_inl1
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_ERRMSG)
                pop     hl
                pop     ix                  ; POP does not touch flags, so the CF
                pop     de                  ;    tested below is still subrom_call's
                pop     bc
                ret     nc                  ; the tenant printed the body -> done
                jr      pm_lp               ; ABSENT -> "Unprintable error"

print_msg:      call    print_msg_stopcr    ; direct mode: body + CRLF
                jp      print_crlf

; --- ex_stop: STOP statement — break and record a CONT resume point ----------
; STOP halts the program and records where to continue, so a following CONT
; resumes at the statement after STOP. The run loop records a resume point at every
; run stop (STOP, Ctrl-STOP, END, an untrapped abort, running off the end) in RUN
; mode; in DIRECT mode it records nothing and invalidates nothing
; (docs/spec-basic-cont-record.md §1). Only the position each stop hands to
; cont_record differs.
; HL enters on the STOP token. `STOP ON|OFF|STOP` arms the STOP interrupt trap's
; tri-state (spec-traps-t1-stop-reslice.md §5.2); a bare STOP (EOL / ':' / anything
; else) still halts.
; Evidence: tests/test_msgenc.py.
ex_stop:
                rst    $10                ; past STOP token
                call    onoff_decode        ; STOP ON|OFF|STOP -> A = the ZTS_ state
                jr      c,es_set
                ; a bare STOP must END here: `STOP 1` is `Syntax error`, not a Break (as the VG-8020)
                ld      a,(hl)
                or      a
                jr      z,do_break          ; bare STOP -> record + "Break in <line>"
                cp      COLON
                jr      z,do_break
                jp      stmt_error
es_set:
                inc     hl                  ; consume the ON/OFF/STOP sub-keyword
                push    hl                  ; guard the exec-continue ptr across set_state
                ld      hl,ZTRAP+ZTI_STOP*ZTRAP_ENTSZ
                ; Deliberately no edge-shadow seed here, unlike `STRIG(n) ON`/`KEY(n)
                ; ON`; do not harmonise with ex_strig_set. STRIG seeds because a
                ; trigger already held when its trap is enabled must not manufacture a
                ; press. Ctrl-STOP does not behave that way: with the key held, a
                ; handler that re-arms itself (`102 STOP OFF:STOP ON`, one line, so the
                ; per-line poll never sees the OFF window) fires again on the
                ; VG-8020, over and over (122 fires with the key held for the whole
                ; run); with a seed zerobas gave exactly 1.
                ; The "held key predates the enable" case a seed would cover is
                ; unreachable for STOP anyway: OFF (00) and STOP (10) both clear bit 0,
                ; so a Ctrl-STOP held while the trap is not ON hits rp_real_break and
                ; stops the program at the line boundary before `STOP ON` can run.
                ; The canonical "set a trap state and resume" tail lives here because
                ; this arm is assembled unconditionally, while its other two callers
                ; sit under IF G7_RESIDENT / IF TRAPS_T4. The trap index is set by each
                ; caller; only the call-and-resume is shared.
trap_state_done:
                call    set_state
                jp      pop_exec            ; continue the line (a bare `ret` would
                                            ; swallow the rest of the line)
; --- ex_cont: CONT statement -- resume a STOPped / broken program ------------
; If a CONT resume point is live (recorded by cont_record at the last run stop,
; and not invalidated by RUN / NEW / CLEAR / a program edit), restore CURLINE +
; go on at CONTPTR. Otherwise report "Can't CONTINUE".
; Reached as a direct-mode statement from the REPL.
; CONT does not consume the resume point (docs/spec-basic-cont-record.md §2.1): a second bare CONT
; re-resumes the
; same point, and after a run that has finished that point is the $0000 end
; marker, so it resumes past the end, runs nothing and returns silently to Ok.
ex_cont:
                ld      a,(CONTVALID)
                or      a
                jr      z,ex_cont_no        ; nothing to continue
                ; The control stack is as the run left it. go_stmt drops what is after CONT on the typed
                ; line, as the VG-8020 does. After a program that ran to its end CONTPTR is 0 and CONTLINE
                ; the end marker: the loop finds the end again and goes back to the prompt.
                ld      hl,(CONTLINE)
                ld      (CURLINE),hl
                ld      hl,(CONTPTR)
                jp      go_stmt
ex_cont_no:
                ; Inside a running program this is a real, trappable ERR 17, as on the VG-8020.
                ld      a,(DIRECTF)         ; CONT inside a running program with
                or      a                   ; nothing to continue is a real, trappable
                ld      a,17                ; ERR 17 (`Can't CONTINUE in <line>` when
                jp      z,raise_error       ; untrapped, which stops the run)
                                            ; Evidence: evidence/contusr_run.out.
                call    set_errflg          ; direct mode: ERR 17, can't continue
                ld      a,$C9               ; "can't continue" landmark (distinct byte)
                ld      (ERRMARK),a
                ; Direct mode sets ERRFLG instead of raising: like dl_overflow's arm
                ; in this file, the refusal comes from the editor/prompt, so it
                ; reports and returns to the REPL; raise_error's trap branch would
                ; jump into a finished program from the prompt. (A running program
                ; took raise_error above.)
                ld      hl,err_subhosted    ; em_cont, keyed on the ERRFLG store
                                            ; above: that store is load-bearing for
                                            ; the text too -- change the 17 and this
                                            ; prints `Unprintable error`.
                jr      print_msg           ; encoded body + emitted CRLF

; --- find_line_bc: locate a stored line by number ----------------------------
; in: BC = line number. out: CF set + HL = the line's link-field address if
; found; CF clear otherwise. Clobbers A, DE, HL.
find_line_bc:
                ld      hl,(TXTTAB)  ; the program start (a cartridge program sits at TEXT+1)
flb_lp:
                ld      e,(hl)              ; DE = link
                inc     hl
                ld      d,(hl)
                dec     hl
                ld      a,d
                or      e
                jr      z,flb_no            ; $0000 -> not found
                push    hl                  ; compare line number at HL+2,+3
                inc     hl
                inc     hl
                ld      a,(hl)
                cp      c
                jr      nz,flb_next
                inc     hl
                ld      a,(hl)
                cp      b
                jr      nz,flb_next
                pop     hl                  ; match: HL = link field
                scf
                ret
flb_next:
                pop     hl                  ; HL = current slot; DE = its link
                ex      de,hl               ; HL = next line
                jr      flb_lp
flb_no:
                or      a                   ; CF clear
                ret

; --- store_line / relink: resident marshalling shims -----------------------
; prog_find_del/delete_at/open_gap and the relink loop live in sub/lineedit.asm
; (docs/spec-eviction-g4-space.md §4).
; store_line marshals {SL_NUM,SL_TOK} (RAM cells) then subrom_calls that tenant,
; which does the store/delete + relink + vars_reset and reports back only an OOM
; status byte; the err_mem raise stays here (raise_error is main page-1
; resident, unreachable from a page-1 tenant). `relink` is a thin shim too,
; for cload.asm's plain `call relink` sites.
; err_mem is an alias of arrays.asm's err_mem_arr (same "Out of memory" text).
; The string must stay main-resident because interp.asm's err_msgtab takes its
; address directly (`dw err_mem`). err_stack and cload.asm's err_prog_mem both
; `equ err_mem`.
err_mem         equ     err_mem_arr

; --- arl_getbyte: ascii_read_lines' byte-source indirection --------------------
; Jumps through the ARL_GETBYTE RAM vector to the current byte-source routine
; (fat_io_getbyte by default; cload.asm's cal_getbyte during a cassette ASCII
; load). `call arl_getbyte` pushes our caller's return address, then `jp (hl)`
; jumps to the target without touching the stack, so the target's own `ret`
; returns straight to ascii_read_lines.
;   out: A = byte, CF clear; or CF set = no more data (source-defined "EOF").
; Preserves nothing (neither source routine does); ascii_read_lines reloads
; everything it needs from RAM after each call.
; Position-independent (entered only by `call`, left only by `jp (hl)`, no data,
; no `jr`/`djnz` across its boundary), so it can sit in either region.

; --- DELETE / RENUM / AUTO: the sub ROM's page 0 ---------------------------------
; The three editor verbs' statement halves -- ex_delete's marshalling head,
; ex_renum whole (its report loop included) and ex_auto's argument head -- are
; sub/pgmedit.asm's, reached through the shared `ld c,a` byte in front of
; ex_sub2 (their stmt_table labels sit on it); docs/spec-basic-delete.md and
; spec-basic-editverb.md are the specs. The engines are the sub ROM's
; (sub/lineedit.asm: le_delrange, le_renum, le_auto), reached through
; le_call_op, a p0cb call. RENUM's report texts (rn_undefined / in_msg) stay in
; main, where print_string reads them through p0cb.
; What stays here is AUTO's modal loop, below: it waits on the keyboard
; (rl_loop) and stores every line it reads (dispatch_line), so it must not run
; nested under the sub ROM's CALSLT frame. The tenant parses, sets RL_AUTO and
; returns exa_loop as its continuation, which exs_tail jumps to with the stack
; exactly as the statement entered.

; --- exa_loop: AUTO's modal loop, a continuation -----------------------------
; docs/spec-basic-editverb.md §3.3, measured in docs/editverb-msx1-characterization.md §3.
; Entered from pe_auto (sub/pgmedit.asm)
; through exs_tail, with AU_NUM / AU_INC parsed (le_auto) and RL_AUTO = 1; HL is
; not read. It drives read_line, dispatch_line, find_line_bc, list_num and CHPUT.
;
; The loop stores nothing itself: it writes the line number's digits at the
; front of LINEBUF, points read_line's cursor just past them, and hands the
; finished buffer to dispatch_line as an ordinary `<number> <body>` line, so
; every rule dispatch_line enforces (the 65529 refusal, crunch overflow, `.`)
; applies here too.
;
; The `*` is screen-only: the prompt reads `10*` when line 10 exists and `10 `
; when it does not, but the stored line is `10 REM X` either way, so the marker
; goes to CHPUT and the space goes to the buffer.
exa_loop:
                ld      de,(AU_NUM)
                call    list_num            ; print the digits -- and leave them
                                            ; 0-terminated in NUMBUF, which is what
                                            ; makes the buffer copy below free
                ld      bc,(AU_NUM)
                call    find_line_bc        ; CF set = that line already exists
                ld      a,' '
                jr      nc,exa_mark
                ld      a,'*'
exa_mark:
                call    CHPUT               ; screen only (see the header)
                ld      hl,NUMBUF
                ld      de,LINEBUF
exa_copy:
                ld      a,(hl)
                ld      (de),a
                inc     hl
                inc     de
                or      a
                jr      nz,exa_copy
                dec     de                  ; DE -> the terminator just written
                ld      a,' '               ; the one separator blank parse_lineno
                ld      (de),a              ; eats
                inc     de                  ; DE = where the typed body begins
                push    de
                ex      de,hl               ; HL = read_line's write cursor
                call    rl_loop             ; the second entry point: HL preset
                pop     de
                jr      c,exa_brk           ; Ctrl-STOP ends the session, and
                                            ; the half-typed line is discarded
                ; An empty entry stores nothing. That is not the same as storing an
                ; empty body: dispatch_line would read it as the bare-line-number
                ; form and delete the line.
                ld      a,l
                cp      e
                jr      nz,exa_store
                ld      a,h
                cp      d
                jr      z,exa_next
exa_store:
                call    dispatch_line       ; store / replace, exactly as if typed
exa_next:
                ld      hl,(AU_NUM)
                ld      de,(AU_INC)
                add     hl,de
                jr      c,exa_stop          ; a 16-bit wrap ends the session
                ld      a,h                 ; so does passing the same 65529
                cp      high (LINENO_CEIL+1)    ; ceiling a typed line obeys --
                jr      c,exa_ok            ; `AUTO 65525,10` prompts once and stops
                ld      a,l                 ; (LINENO_CEIL+1 is $FFFA, so H can never
                cp      low (LINENO_CEIL+1) ; be above its high byte and the two-step
                jr      nc,exa_stop         ; compare is exact)
exa_ok:
                ld      (AU_NUM),hl
                jr      exa_loop
exa_brk:
                ; A Ctrl-STOP (or Ctrl-C) leaves AUTO with no `Ok`: AUTO is a direct
                ; command, so PRMWANT would still ask for the prompt. Clearing it
                ; makes the REPL read the next line silently (repl_read), as the VG-8020. The break
                ; still opens a line, so the next command is typed below the
                ; abandoned `80 ` prompt.
                call    print_crlf
                xor     a
                ld      (PRMWANT),a
                jr      exa_off
exa_stop:
                xor     a
exa_off:
                ld      (RL_AUTO),a         ; the prompt blocks again
                jp      end_line_end        ; AUTO ends the line and the run

; --- gosub_push: push a bounds-checked GOSUB return frame --------------------
; The frame is [CURLINE:2][resume-ptr:2][prevFSP:2][gdelta:1] -- 7 B as the
; reference's (sysvars.inc GOSUB_FRAME: the previous GOSUB frame is prevFSP +
; gdelta), taken from the control pool; resume = the token position to run when
; RETURN pops it. prevFSP restores FSP (the FOR run's floor), discarding every
; FOR opened since this GOSUB. Shared by ex_gosub and the
; interrupt-trap dispatcher's GOSUB-into-handler branch
; (docs/spec-basic-interrupt-traps.md §2.1/§10.1).
;   IN:  HL = resume token pointer; CURLINE = the line to resume in.
;   OUT: CF clear = pushed, GSP advanced by GOSUB_FRAME.  CF set = stack full (nothing
;        pushed).
;        Preserves BC (the target line number). Clobbers A, DE, HL.
gosub_push:
                push    bc                  ; guard the caller's target line number
                push    hl                  ; save resume ptr
                ld      hl,GOSUB_FRAME
                call    ctl_alloc           ; the one check: "collided with the
                jr      c,gp_full           ; variable area"
                ex      de,hl               ; DE = the frame base = the write cursor
                ld      hl,(CURLINE)
                call    ctl_put             ; [0..1] the line to resume in
                pop     hl                  ; HL = resume ptr
                call    ctl_put             ; [2..3] where in it
                ld      hl,(FSP)
                call    ctl_put             ; [4..5] prevFSP
                ld      a,(GSP)             ; HL = FSP still (ctl_put keeps HL), DE = [6]
                sub     l                   ; low (GSP - FSP): 0, or 3 under a trap record
                ld      (de),a              ; [6] gdelta -- the frame chain
                ; GSP and FSP both become the frame's base. FSP is the FOR run's
                ; floor, so every FOR frame opened before this GOSUB is now below
                ; it and invisible to a NEXT inside the subroutine (`NEXT without
                ; FOR`, as on both references; docs/control-stack.md §3).
                ld      hl,(CSP)
                ld      (GSP),hl
                ld      (FSP),hl
                pop     bc                  ; restore target line number
                or      a                   ; CF = 0 -> success
                ret
gp_full:
                pop     hl                  ; discard resume ptr
                pop     bc                  ; restore BC (the caller's)
                ret                         ; CF = 1 still: ctl_alloc's (pops keep flags)
; ctl_put / ctl_get: store/load HL at (DE), DE += 2.
    IF BASICINT_PINS
                                            ; (ctl_put lives in basic/fat.asm in the
                                            ; shipping build)
    ELSE
ctl_put:
                ld      a,l
                ld      (de),a
                inc     de
                ld      a,h
                ld      (de),a
                inc     de
                ret
    ENDIF
; (ctl_get lives in basic/expr.asm)
; gosub_stk_over: shared control-stack-overflow tail (ex_gosub, the traps, DEF FN, the pool).
gosub_stk_over:
                ; The VG-8020 empties its stack on this overflow, so the pool goes
                ; too: in the handler of a trapped GOSUB overflow FRE(0) reads nearly
                ; all memory and a RETURN is `RETURN without GOSUB` (a plain trapped
                ; ERROR inside one GOSUB keeps its frame, on both machines). ctl_reset empties the pool
                ; as RUN / CLEAR do (every GOSUB / FOR / DEF FN frame and trap
                ; record); the word at SAVSTK -- run_prog's return, just above this
                ; statement's own stack -- is untouched, so the trap branch and the
                ; abort still unwind to it, and the run loop re-bases SP on the new
                ; frontier at the handler's first line (go_stmt).
                ; Evidence: evidence/gosubedge_probe.py.
                call    ctl_reset
                xor     a
                ld      (TRAPSVC),a         ; no trap in service: its record went too
                ld      a,$CE               ; control-stack overflow landmark
err7_mark:                                  ; A = the landmark; the out-of-memory
                                            ; tail above joins here
                ld      (ERRMARK),a
                ld      a,7                 ; ERR 7: out of memory
                jp      raise_error
; --- ex_gosub: GOSUB <line> --------------------------------------------------
ex_gosub:
                rst    $10                ; past the GOSUB token
ex_gosub_at:                                ; ON ... GOSUB enters here: HL on the line, A = its token
                call    is_lref
                jp      nz,stmt_error
                ld      b,h
                ld      c,l                 ; BC = the operand
                ; The resume point is the end of the statement, not the byte after
                ; the line number: `GOSUB 100 ZZ` is accepted on both references
                ; and the ZZ never runs.
                call    skip_stmt_tail      ; HL -> ':' or EOL; BC kept
                call    gosub_push          ; push frame; BC kept; CF set = full
                jr      c,gosub_stk_over
                ld      h,b
                ld      l,c
                call    jump_line
                jp      go_line

; --- ex_return: RETURN -------------------------------------------------------
; Pop the top GOSUB frame and resume at its saved (CURLINE, resume-ptr) via the
; RUN loop's mid-line resume path. (HL enters on the RETURN token.)
ex_return:
                ; If a trap is servicing and this RETURN's frame is the trap's own
                ; (GSP match), auto-resume it to ON before the normal pop
                ; (spec-traps-t1-stop-reslice.md §8). The gate is one RAM load on
                ; every RETURN in the common (no-trap) case.
                push    hl                  ; the token cursor, across both the trap
                                            ; check and the empty-stack check below
                                            ; (each needs HL). The push must precede
                                            ; trap_return_check, which destroys HL
                                            ; unconditionally.
                ld      a,(TRAPSVC)
                or      a
                call    nz,trap_return_check
                                            ; The ex_ret_under arm leaves the pushed
                                            ; HL on the stack on purpose: both of
                                            ; raise_error's exits reset SP from
                                            ; SAVSTK, so a `pop hl` there would be
                                            ; wasted.
                ld      hl,(GSP)            ; empty stack -> RETURN without GOSUB
                ld      de,(CTLTOP)         ; this check comes first, before the
                or      a                   ; argument is parsed or resolved, as on
                sbc     hl,de               ; both references: `RETURN B` with an
                jr      z,ex_ret_under      ; empty stack is ERR 3, not ERR 2, and
                                            ; `RETURN 99` is ERR 3, not ERR 8.
                pop     hl
                call    stmt_bare_end       ; Z iff the statement ends here
                jr      z,ret_frame_bare
                                            ; whatever follows the bare RETURN does
                                            ; not run
                ; `RETURN <line>` (docs/spec-basic-retln.md §2): pop the frame and
                ; hand the cursor to GOTO's own parser -- $0E branches, anything else
                ; is ex_goto_at's own `jp nz,stmt_error` (ERR 2). The pop comes
                ; first because both references pop before they raise (a handler's
                ; bare RETURN reports ERR 3 after `RETURN 99` and after `RETURN B`).
                ; Neither path writes CURLINE, so the error is filed against the
                ; RETURN's own line, not the caller's; that rules out reusing the
                ; bare tail below, whose `ld (CURLINE),de` would file it against the
                ; caller.
                push    hl
                call    ret_frame           ; GSP -= GOSUB_FRAME; the frame's contents are dead
                pop     hl                  ; on this path (BC is the branch target)
                jp      ex_goto_at          ; its own skip_spaces is a no-op here --
                                            ; HL is already past the blanks
ret_frame_bare:
                call    ret_frame
                ld      (CURLINE),de
                ld      h,b
                ld      l,c
                jp      go_stmt
ex_ret_under:
                ; No GOSUB frame: the reference's walk (both references) runs the whole stack and
                ; discards every open FOR before it gives up and raises. The FOR
                ; run is [CSP,FSP), so dropping the frontier to the floor discards
                ; every open FOR in one store.
                ld      hl,(FSP)
                ld      (CSP),hl
                ld      a,$CD               ; "return without gosub" landmark
                ld      (ERRMARK),a
                ld      a,3                 ; ERR 3: return without gosub
                jp      raise_error
; ret_frame: pop the top GOSUB frame. out: DE = its saved CURLINE, BC = its resume
; pointer, GSP -= GOSUB_FRAME, HL = the new GSP, and FSP is truncated back to the
; frame's recorded depth. The caller has already established that the stack is
; non-empty. A subroutine because the bare arm needs the contents while the
; `RETURN <line>` arm needs only the GSP decrement and must not let the contents
; reach CURLINE.
; Notes on its body (in basic/files.asm):
;   * Restoring the FOR run's floor (`ld (FSP),hl` of prevFSP) discards the
;     frames opened since this GOSUB; `RETURN <line>` discards the same ones as a
;     bare RETURN (both references), which is why both arms pop.
;   * DE has walked to base+GOSUB_FRAME exactly, so `ld (CSP),de` drops the
;     frame, every FOR opened since it, and a trap service record if this RETURN
;     is a handler's -- all sit at lower addresses than DE.

; --- var_store_at: HL = a scalar's ENTRY -> coerce the live RHS into it ------
; in:  HL = the entry (type, name, value), DE valid iff (FACTYP) == 2,
;      else FAC/FACTYP hold the RHS's own float value -- var_store_fac's RHS
;      contract exactly.
; out: the value field holds the RHS coerced into the ENTRY's own type, by
;      var_store_fac's rules (§11.2): int TRUNCATES in the strict int16 domain
;      (fac_to_int_strict), single ROUNDS to 6 digits, a double already in FAC is
;      written as it stands and anything else is widened and packed; a FAC with
;      exponent byte 0 keeps its digit bytes (vsf_float_coerce).
; A coercion Overflow is raised with nothing written. Clobbers A, B, C, D, E, H, L.
; var_store_fac's store with its lookup taken out: LET and FOR find-or-create the
; target before the right side and hand the entry here, so there is one lookup
; and no key/type carried across the coercion. The type comes from the entry's
; own type byte. var_store_fac stays for its keyed callers (NEXT, READ / INPUT
; targets, an FN call's formals).
var_store_at:
                ld      a,(hl)              ; A = the entry's own type (2/4/8)
                inc     hl
                inc     hl
                inc     hl
var_store_val:                              ; HL = the value field, A = the type
                push    hl                  ; [value] across the coercion
                cp      2
                jr      z,vsa_int
                push    af
                call    vsf_float_coerce    ; var_store_fac's coercion (basic/pubent-ptrget.inc)
                pop     af                  ; A = 4 / 8: the byte count
                jr      vsa_copy
vsa_dwiden:                                 ; ary_store_write enters here
                call    fac_to_dbl
                ld      a,8                 ; the byte count
                jr      vsa_copy
vsa_single:
                call    fac_to_sng
                ld      a,4
vsa_copy:
                pop     de                  ; DE = the value field
                ld      c,a                 ; C = the byte count
                ld      b,0
                ld      hl,FAC
                ldir                        ; FAC -> value field, verbatim
                ret
vsa_int:
                call    fac_to_int_strict   ; DE = the value (truncated); past int16 raises
                                            ; Overflow
                pop     hl                  ; HL = the value field
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ret
; --- ary_store_write: an ARRAY element's store (ex_let_arr, and READ / INPUT /
; INPUT # through tgt_store_fac). HL = the element's value field, A = its type
; (2/4/8); DE / FAC = the RHS, var_store_fac's RHS contract. It is var_store_at
; past its entry-type read -- the same frame ([value] pushed, A = type) -- and the
; double arm enters at vsa_dwiden, below the FACTYP==8 skip, so an element is
; always widened + repacked. An Overflow is raised with nothing written.
ary_store_write:
                push    hl
                cp      2
                jr      z,vsa_int
                cp      4
                jr      z,vsa_single
                jr      vsa_dwiden

; --- ex_next: NEXT [<variable>[,<variable>]...] ----------------------------------
; A loop is found by the address of its variable, so an array element matches none, though
; its subscript is worked out: `NEXT A(99)` is Subscript out of range. A variable that does
; not exist is made, as any other target. The FOR frames in reach are [CSP, FSP), down to
; the innermost GOSUB. The loops inside the one found are closed; if none is, all stay.
; `NEXT B,A` is `NEXT B : NEXT A`; the comma is read only when B's loop has ended.
ex_next:
                rst     $10
                jr      nz,nx_item
                push    hl                  ; no variable: the newest loop
                ld      hl,(CSP)
                call    nx_more
                jr      nx_have
nx_comma:
                rst     $10
                ld      de,0                ; `NEXT B,`: matches none
                jr      z,nx_find
nx_item:
                call    is_letter
                jp      nc,stmt_error
                call    var_str_type
                call    tgt_parse           ; BC = the name, (TGT_ADDR) = an element or 0
                ld      de,(TGT_ADDR)
                ld      a,d
                or      e
                jr      nz,nx_find
                push    hl
                ld      a,(VARTYPE)
                call    var_alloc_or_find
                ex      de,hl
                pop     hl
                inc     de
                inc     de
                inc     de
nx_find:                                    ; DE = the variable's value, HL = the cursor
                push    hl
                ld      hl,(CSP)
nx_scan:
                call    nx_more
                push    hl
                inc     hl                  ; FRM_VALUE
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                rst     $20
                pop     hl
                jr      z,nx_found
                ld      bc,FOR_FRAME
                add     hl,bc
                jr      nx_scan

; nx_more: back if a FOR frame is left at HL, else NEXT without FOR. Keeps DE, HL.
nx_more:
                ld      bc,(FSP)
                ld      a,l
                cp      c
                ret     nz
                ld      a,h
                cp      b
                ret     nz
                ld      a,1
                jp      raise_error

; HL = the frame, [cursor]. IX is the frame from here on: the number routines keep it.
nx_found:
                ld      (CSP),hl
nx_have:
                push    hl
                pop     ix
                ld      l,(ix+FRM_VALUE)
                ld      h,(ix+FRM_VALUE+1)
                ld      a,(ix+FRM_KIND)
                cp      2
                jr      nz,nx_real
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                push    hl
                ld      l,(ix+FRM_STEP)
                ld      h,(ix+FRM_STEP+1)
                or      a
                adc     hl,de
                ld      a,6                 ; past the integers: Overflow, nothing stored
                jp      pe,raise_error
                ex      de,hl
                pop     hl
                ld      (hl),d
                dec     hl
                ld      (hl),e
                ld      l,(ix+FRM_LIMIT)
                ld      h,(ix+FRM_LIMIT+1)
                ex      de,hl
                call    cmp16_bits
                jr      nx_test
nx_real:
                ld      bc,DAC
                call    opd_dbl             ; DAC := the variable
                ld      e,FRM_STEP
                call    nx_arg
                call    fp_add
                ld      a,(ix+FRM_KIND)
                cp      8
                jr      z,nx_put
                call    sng_round           ; a single: compared as it is stored
                ld      hl,DAC
                call    dbl_tail
nx_put:
                ld      e,(ix+FRM_VALUE)
                ld      d,(ix+FRM_VALUE+1)
                ld      c,(ix+FRM_KIND)     ; 4 or 8, its size too
                ld      b,0
                ld      hl,DAC
                ldir
                ld      e,FRM_LIMIT
                call    nx_arg
                call    fp_cmp
nx_test:                                    ; A = 1 / 2 / 4: the variable <, =, > the limit
                cp      (ix+FRM_ENDS)
                jr      z,nx_end
                ld      l,(ix+FRM_LINE)     ; on with the body
                ld      h,(ix+FRM_LINE+1)
                ld      de,(CURLINE)
                ld      (CURLINE),hl
                rst     $20
                ld      l,(ix+FRM_BODY)
                ld      h,(ix+FRM_BODY+1)
                jp      nz,go_stmt
                scf                         ; a loop within one line
                jp      go_same
nx_end:
                ld      de,FOR_FRAME        ; the loop is over: its frame goes
                add     ix,de
                ld      (CSP),ix
                pop     hl
                call    skip_comma
                jp      z,nx_comma
                jp      exec_stmt

; nx_arg: ARG := the frame's double at offset E. Clobbers BC, DE, HL.
nx_arg:
                push    ix
                pop     hl
                ld      d,0
                add     hl,de
                ld      de,ARG
                ld      bc,8
                ldir
                ret

err_stack       equ     err_mem             ; shares sl_oom's "out of memory" text
; err_noret / err_nofor are sub-ROM-hosted (em_noret, em_nofor; ERRFLG 3 / 1) and
; reached only through err_msgtab.

; --- ex_read: READ <var> [, <var> ...] ---
; Fill each variable from the next DATA item. DATA items are stored as verbatim
; ASCII, so read_one_value parses ASCII from the program text.
;
; A target is an ordinary variable reference (any name, any type suffix, the DEFtbl
; default when there is none; docs/spec-basic-readvar.md) or an array element (any rank,
; any expression per subscript; docs/spec-basic-arylv.md), exactly what LET and INPUT accept. The shape is
; ex_input's
; (basic/input.asm inpc_vloop/inpc_vstr/inpc_after), which already carries the
; sub/main split this needs: STRSCR is filled where the bytes are and wrapped where
; strscr_desc lives. The three tgt_* helpers (basic/vars.asm) are shared with
; input.asm; this differs only in reading its value from a DATA item instead of a
; console field.
;
; The target's type decides: a number is found and parsed in one sub-ROM call, a string is taken by reference.
ex_read:
                inc     hl                  ; past the READ token
exr_lp:
                call    rl_vst              ; READ needs a variable, then
                                            ; var_str_type: A = 1 iff the name carries a '$' (or its
                                            ; DEFtbl default is a string)
                call    tgt_parse      ; BC = key, HL past the whole
                                            ; reference, (TGT_ADDR) = element address or
                                            ; 0; (VARTYPE) = the resolved type.
                                            ; A already holds the mode tgt_parse wants.
                                            ; A bad subscript aborts with the array engine's own error
                                            ; (`READ A(9)` on `DIM A(3)` is Subscript out of range,
                                            ; not Syntax error).
                push    hl                  ; [exec cursor], guarded across
                                            ; the read and the store
                push    bc                  ; [exec cursor, key]
                ld      a,(VARTYPE)
                cp      DEFTBL_STR
                jr      z,exr_str
                ld      a,SHOP_READNUM
                call    inp_num_op          ; VAL's parse of the item (`1.5`, `2E3`, `&H10`, 40000)
                pop     bc                  ; the key (inp_num_op clobbers BC)
                jr      c,exr_nan           ; CF: not a number (only blanks may follow)
                call    inp_store           ; int16 or float -> the target (scalar or element), coerced
                jr      exr_chk             ; (`99999` into A% raised Overflow in inp_store)
exr_str:
                call    read_one_value      ; A = status; STRSCR[0] = the length; DE = the
                                            ; first byte (tgt_store_ref's inputs)
                dec     a
                jr      nz,exr_bad          ; 0 -> out of data
                pop     bc                  ; the key
                call    tgt_store_ref       ; var$[key] = the DATA item's bytes
                                            ; or the resolved element (op=3 COPY_STR)
exr_chk:
                pop     hl
                call    skip_comma          ; more variables to fill?
                jp      nz,exec_stmt        ; READ statement done
                jr      ex_read             ; a comma: ex_read's own `inc hl` steps
                                            ; past it, then the next variable
exr_nan:                                    ; the item is not a number, or there is none
                cp      4
                jr      z,exr_bad
                cp      6                   ; Overflow (`1E99`) is raised as it is
                                            ; (the flags ride over the loads and stores below)
                ld      hl,(RDV_VAL)        ; leave the item unread, as the VG-8020:
                ld      (DATAPTR),hl        ; a second READ refuses it again
                ; The tenant's seek for the next item has already moved DATALINE on, so restore
                ; the item's own line, kept in RDV_LINE.
                ; Evidence: evidence/readerl_trace.out.
                ld      hl,(RDV_LINE)
                ld      (DATALINE),hl       ; HL stays the item's line for exr_syn
                ld      a,1
                ld      (DATASTATE),a
                jr      nz,exr_syn          ; `12X`, `"5"`, `HELLO` -> ERR 2 on both
                ld      a,6
                jp      raise_error
; exr_syn: a DATA item that is not a number is a Syntax error in the DATA line (ERL,
; `Syntax error in 20` and `LIST .` all name it), from a program and from the prompt
; alike, while RESUME NEXT still goes on after the READ. So ERL and `.` come from the
; item's line (HL, from RDV_LINE above), not from record_errline, and the raise
; enters at rerr_msg, past it; the trap capture (CURLINE / SAVTXT, the resume point)
; is untouched.
; Evidence: evidence/readerl_run.out.
exr_syn:
                inc     hl
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; ... DE = its line number
                ld      (ERRLIN),de
                ld      (DOT),de
                ld      a,2                 ; Syntax error
                call    set_errflg
                jp      rerr_msg
exr_bad:                                    ; no `pop` -- raise_error resets SP
                ld      a,$CA               ; "out of data" landmark
                ld      (ERRMARK),a
                ld      a,4                 ; ERR 4: out of data
                jp      raise_error

; --- ex_restore: RESTORE [<line>] --------------------------------------------
; Reset the DATA cursor to the program start, or to a given line. The optional
; line arrives as the $0E line-number reference (branch_lineno tokenises it).
ex_restore:
                rst    $10                ; past the RESTORE token
                cp      LINENO_TOKEN        ; $0E,<lineno LE> -> restore to a line
                                            ; (not $0D: the VG-8020 raises 8 for a
                                            ; RESTORE pointer)
                jr      z,ers_line
                ; A bare RESTORE falls back into the statement loop (the dispatcher enters handlers
                ; by push/ret, so a `ret` here would end the whole line). Junk after the word
                ; (`RESTORE X`) is RESTORE-to-nothing, ERR 8: it takes the line path with BC=0 and
                ; fails the lookup there.
                or      a
                jr      z,ers_bare          ; end of line
                cp      COLON
                jr      z,ers_bare          ; ':' -> the next statement runs
                ld      bc,0                ; junk -> RESTORE to line 0: undefined
                push    hl                  ; (unless a line 0 exists)
                jr      ers_find
ers_bare:
                push    hl                  ; keep the exec cursor
                ld      hl,(TXTTAB)          ; HL = the program start
                ; Canonical RESTORE tail: pin the line, clear the DATA state, resume. Both
                ; arms end here.
restore_done:
                ld      (RESTORE_LINE),hl
                xor     a
                ld      (DATASTATE),a
                jp      pop_exec            ; pop hl + exec_stmt
ers_line:
                call    lref_bc             ; BC = the target line ($0E only reaches here)
                push    hl
ers_find:
                call    goto_find
                jr      restore_done

; --- READ/DATA value engine (read_one_value / data_seek / data_parse_int) ---
; A page-0 sub-ROM tenant (docs/spec-eviction-g7-space.md); the body is basic/readdata-body.inc. This
; resident stub
; CALSLTs the tenant, then rebuilds the (A, DE) contract from the RDV_ST/RDV_VAL
; cells, since registers cannot ride back through subrom_call.
; in:  (VARTYPE) = the target's type.
; out: A = 0 out of data / 1 item read, DE = its first byte, STRSCR[0] = its length.
; read_one_value's body sits in basic/files.asm (beside fch_select). Its `ld a,0`,
; not `xor a`, keeps subrom_call's CF: no tenant -> out of data.

; --- ex_on: ON <expr> GOTO/GOSUB <line>[,<line>...] -------------------------
; Evaluates expr (1-based index N). Finds the Nth branch target in the
; comma-separated $0E list and branches (GOTO) or calls (GOSUB) to it.
; N=0 or N > count of targets falls through to the next statement.
; Source: public MSX-BASIC language reference (ON...GOTO/GOSUB semantics).
ex_on:
                rst    $10                ; past ON_TOKEN
                cp      ERROR_TOKEN         ; ON ERROR GOTO / GOTO 0
                jp      z,ex_on_error       ; (not an <expr> ON...GOTO/GOSUB list)
                cp      STOP_TOKEN          ; ON STOP GOSUB <line>
                jp      z,ex_on_stop        ; arm the STOP trap handler
    IF TRAPS_T4
                cp      SPRITE_TOKEN        ; ON SPRITE GOSUB <line>
                jp      z,ex_on_sprite      ; a single-byte token ($C7), like KEY
    ENDIF
    IF TRAPS_T3
                cp      KEY_TOKEN           ; ON KEY GOSUB <list>
                jp      z,ex_on_key         ; a single-byte token, so cheaper than the
                                            ; two-byte $FF $A3 STRIG peek below
    ENDIF
                cp      PEEK_PREFIX         ; $FF -> a two-byte function token. STRIG
                jr      nz,ex_on_expr       ; ($FF $A3) is the one trap event spelled that
                inc     hl                  ; way; every other $FF function is an ordinary
                ld      a,(hl)              ; selector expression (`ON VAL(x$) GOTO ...`),
                cp      STRIG_TOKEN         ; so put the cursor back and fall through.
                jp      z,ex_on_strig       ; (entered with HL on the selector byte)
    IF TRAPS_T5
                call    iv_match            ; ON INTERVAL=n GOSUB <line>:
                jp      c,ex_on_interval    ; a reserved-word compound, not a token,
                                            ; so this is a literal compare, not a `cp`.
                                            ; CF=0 leaves HL on the selector for the
                                            ; dec below.
    ENDIF
                dec     hl
ex_on_expr:                                 ; ON <expr> GOTO/GOSUB -- the ordinary form
                call    eval                ; DE = N (1-based index), HL past expression
                call    get_byte_arg        ; ON's selector is a byte 0..255 (>int16: ERR 6,
                                            ; 256..: ERR 5); E = N.
                                            ; ON 0 is a valid no-branch (falls through).
                call    skip_spaces
                ld      d,a
                cp      GOTO_TOKEN
                jr      z,eon_lp
                cp      GOSUB_TOKEN
                jp      nz,stmt_error
; The Nth line of the list is GOTO's or GOSUB's own operand. A list that is too short, or N = 0 (which
; counts on from 255), goes on with the next statement; so does one that breaks off before the Nth.
eon_lp:
                rst     $10                 ; past GOTO, GOSUB or the comma
                dec     e
                jr      z,eon_jump
                call    is_lref
                jr      nz,eon_none
                call    lref_bc
                call    skip_comma
                jr      z,eon_lp
eon_none:
                jp      exec_stmt
eon_jump:
                bit     2,d                 ; GOTO is $89, GOSUB $8D
    IF (GOTO_TOKEN & 4) != 0 || (GOSUB_TOKEN & 4) = 0
                db      ON_TELLS_GOSUB_FROM_GOTO_BY_BIT_2
    ENDIF
                jp      nz,ex_gosub_at
                jp      ex_goto_at

; --- skipsp_test / diskslot_test: two parser/disk idioms ---
; `call skip_spaces`+`or a` and `ld a,(DISKSLOT_OK)`+`or a`. Both are flag-transparent
; by construction (the `or a` is the result and `ret` writes no flag), so every site
; branches on exactly what the inline pair gave, with A unchanged too.
; Sited after an unconditional `jp`: a helper spliced where the instruction above can
; fall into it would run the helper and `ret` instead of continuing (errmark_expr once
; sat before raise_error_hl, which rerr_msg falls through into, and every untrapped
; error then returned instead of aborting).
; 17 T per call, on parse and disk-entry paths only; none in expr.asm or
; float-arith.asm.
    IF BASICINT_PINS
                                            ; (diskslot_test lives in basic/files.asm
                                            ; in the shipping build)
    ELSE
diskslot_test:
                ld      a,(DISKSLOT_OK)
                or      a
                ret
    ENDIF

    IF BASICINT_PINS
; MS-BASIC's two boot locations an MSX1 disk ROM's H.RUNC handler uses (docs/archive/disk/disk-basic-hooks.md):
; the word at $7D2F, the start-up screen's routine (STARTUP_SCREEN, basic/sysvars.inc), and $7D31, the version line.
                ds      $7D2F - $, $00
                dw      STARTUP_SCREEN      ; $7D2F
                jp      init_ceil           ; $7D31 (basic/files.asm)
    ENDIF
; --- ex_on_error: ON ERROR GOTO <line> / GOTO 0 ---
; (docs/spec-basic-error-handling-s2b-packet.md §5.3.) HL enters on the ERROR token
; (ex_on has already peeked ON_TOKEN,ERROR_TOKEN).
; `GOTO 0` disables the handler (ONELIN:=0) and also clears an in-progress handler
; state (ON ERROR GOTO 0 re-enables normal aborts even from inside a handler). An
; undefined <line> aborts with "Undefined line number" at definition time. Success
; falls through to exec_stmt: ON ERROR GOTO is an ordinary non-branching statement,
; so `ON ERROR GOTO 100:PRINT"x"` still runs the rest of the line.
; Clobbers A, BC, DE, HL.
ex_on_error:
                rst    $10                ; past ERROR_TOKEN
                cp      GOTO_TOKEN          ; syntax: ON ERROR *GOTO* <line>
                jp      nz,stmt_error
                rst    $10                ; past GOTO_TOKEN
                ; The operand stage has three outcomes, measured on both references
                ; (docs/spec-basic-onerrgo.md):
                ;   * no operand (end of line, or `:`) is exactly `ON ERROR GOTO 0`: it disarms,
                ;     re-raises inside an active handler, and the rest of the line still runs. It
                ;     routes to oe_disable.
                ;   * an operand that is present but not a line number raises Syntax error
                ;     untrapped (oe_badop below).
                ;   * a line number takes the usual path, undefined-line included (ERR 8, trapped).
                jr      z,oe_disable        ; `ON ERROR GOTO` <eol> or `:` == GOTO 0
                                            ; (rst $10's own Z: a 0 or a ':')
                call    is_lref
                jr      nz,oe_badop         ; present, not a line number
                call    lref_bc             ; $0E,lo,hi (is_lref said so): BC = the line,
                                            ; HL past the operand
                ld      a,b
                or      c
                jr      z,oe_disable        ; GOTO 0 -> disable
                push    hl                  ; [cursor] guard across find_line_bc (which
                                            ; clobbers HL, returning the match in it)
                call    goto_find
                ld      (ONELIN),hl         ; ONELIN := the handler line's LINK address
                                            ; (as go_line takes it)
                jp      pop_exec            ; pop hl = cursor again (ON ERROR GOTO does
                                            ; not redirect flow -- continue the same line)
; --- oe_badop: the operand is present and is not a line number ---
; `ON ERROR GOTO A` / `ON ERROR GOTO "X"` -> `Syntax error in <line>`, untrapped (both references), with
; ERR/ERL set to 2 / the erroring line, so record_errline is called, not skipped.
; Entering at ra_abort (raise_error's abort body, below raise_error_hl, which makes the
; trap decision) with the message in HL is the untrapped raise, the same steps
; raise_error_forced (ERR 22) uses.
oe_badop:
                ld      a,2
                call    seterr_rec          ; ERRFLG + ERRLIN := this line (ERL reads it)
                ld      hl,err_syntax       ; err_msgtab entry 2
                jp      ra_abort            ; PAST raise_error_hl -> never traps

oe_disable:
                ld      de,0                ; (DE, not HL -- HL still holds the cursor
                ld      (ONELIN),de         ; to continue the line with)
                ; Inside an active handler this re-raises (docs/spec-basic-onerr0.md, both references;
                ; docs/onerr0-msx1-characterization.md): `ON ERROR
                ; GOTO 0` executed while ONEFLG is set puts the erroring statement's context back
                ; and re-raises the error that entered the handler, untrapped (ONELIN is 0 by the
                ; two instructions above, so raise_error_hl can only abort). The test is on `GOTO 0`,
                ; not on `ON ERROR`: `ON ERROR GOTO <n>` inside a handler re-arms and runs on.
                ld      a,(ONEFLG)
                or      a
                jr      nz,oe_reraise
                ; ONEFLG is already 0 on this arm, so no store is needed.
                jp      exec_stmt
oe_reraise:
                ; res_ctx (basic/interp.asm) is RESUME's leave-the-handler restore: ONEFLG:=0,
                ; CURLINE:=the erroring statement's line, HL:=its text pointer. The re-raise wants
                ; that context and then an abort instead of a resume, so SAVTXT names the statement
                ; (ra_abort hands it to cont_record, so a CONT after the re-raise re-raises at the
                ; erroring statement) and rerr_msg raises ERRFLG's code without re-recording ERRLIN.
                ; Not "disarm, then RESUME": the reference does not re-execute the statement it
                ; re-raises from (`PRINT"[X]";ASC("")` prints `[X]` once; docs/spec-basic-onerr0.md §4.1).
                call    res_ctx
                ; The MODE too, derived from the CURLINE res_ctx just restored: rerr_msg does not
                ; pass rp_exec, so without this the report would carry the re-raising statement's
                ; mode and the " in <line>" suffix would be wrong (see derive_directf's header).
                call    derive_directf      ; HL = the statement
                jp      rerr_msg

; --- the event-trap statements, in main's low region --------------------------
; ON STOP / SPRITE / STRIG / KEY / INTERVAL GOSUB, INTERVAL ON|OFF|STOP, STRIG(n)
; ON|OFF|STOP and KEY(n) ON|OFF|STOP live in basic/trapstmt.asm, under the same labels
; (ex_on_stop .. ex_key_stmt), so ex_on / ex_ff_stmt reach them directly. The trap
; machinery (check_traps, set_state, ztrap_entry, the ISR side) is elsewhere.
; --- OPEN / CLOSE / MERGE / MAXFILES: a sub-ROM page-0 tenant ---
; The handlers are sub/filestmt.asm's (OPEN "GRP:"'s arm is basic/grpdev.asm). The
; four stmt_table rows land on one byte: exec_stmt enters every handler with A = its
; token (tests/test_stmt_dispatch.py asserts it), so `ld c,a` hands the token over and
; file_tenant (zerobas-sub's page-0 tenant SUBROM_IDX_FILESTMT) dispatches on it; ex_file
; is a plain subrom_call, and the tenant calls main back through p0cb. The
; continuations it hands back in DE: exec_stmt, clr_wipe (MAXFILES), end_line_end
; (MERGE), and disk_error / load_error, which print and return to the statement's
; caller, which is why they are continuations, never p0cb calls.
; --- SAVE / CSAVE / BSAVE / LOAD / CLOAD / BLOAD ---
; Their parse and end-of-statement decisions are sub/loadsave.asm's, zerobas-sub's
; page-1 tenant SUBROM_IDX_LOADSAVE (it calls main back through p1cb). The six rows
; land on their own `ld c,a` in front of ex_ls (below), a subrom_call that shares
; exs_tail. RUN <name> joins ex_ls from do_run (basic/cload.asm) with C = RUN_TOKEN;
; bare RUN and RUN <line> stay there. The loaders and writers stay in main
; (do_tape_prog, disk_prog_load, sv_tenant, bload_sub) and are called back through
; p0cb; the continuations: run_prog_top, load_handoff and bp_ret (a handler's own
; `ret`).
; --- SCREEN / COLOR / WIDTH / KEY ---
; basic/screen.asm's four handlers (and SCREEN's sprite-size arms from
; graphics.asm, COLOR's helpers from main's low region) are sub/scrstmt.asm's.
; That file (with pgmedit.asm behind it) is zerobas-sub's
; page-1 tenant SUBROM_IDX_SCRSTMT, calling main back through p1cb. Their seven rows
; land on their own `ld c,a` in front of a subrom_call that shares exs_tail.
; KEY(n) ON|OFF|STOP comes as KEY_TOKEN and goes back out as the continuation
; ex_key_stmt. What stays in main: CLS, key_repaint, key_op (the keystr tenant's
; inline-byte call) and the continuation key_drain (KEY LIST's print loop).
; --- DELETE / AUTO / RENUM ---
; Their statement halves are sub/pgmedit.asm's (scr_tenant forwards the token); the
; engines are the sub ROM's lineedit tenant, through le_call_op. AUTO's modal loop
; stays here as the continuation exa_loop.
ex_save:
ex_csave:
ex_bsave:
ex_load:
ex_cload:
ex_bload:
                ld      c,a                 ; C = the statement token
ex_ls:                                      ; do_run's name arm: C = RUN_TOKEN
                ld      ix,SUBROM_ENTRY_BASE_P1+3*SUBROM_IDX_LOADSAVE
                call    subrom_call         ; HL / C in; DE / HL out
                jr      exs_tail            ; the same absent test and continuation
ex_delete:
ex_auto:
ex_renum:
ex_screen:
ex_color:
ex_width:
ex_key:
                ld      c,a                 ; C = the statement token
                call    scr_call            ; the SCRSTMT tenant (+ CLMLST, basic/catalias.asm)
                jr      exs_tail            ; the same absent test and continuation
ex_open:
ex_close:
ex_merge:
ex_maxfiles:
                ld      c,a                 ; C = the statement token
ex_file:
                ld      ix,SUBROM_ENTRY_BASE_P0+3*SUBROM_IDX_FILESTMT
                call    subrom_call         ; HL / C in; DE / HL out
exs_tail:
                jp      c,subrom_absent_error
                push    de
                ; DE = the tenant's continuation: every `ld de,p0_X / ret` exit of
                ; file_tenant (sub/filestmt.asm; sub.sym: p0_X = main's X), of ls_tenant
                ; (sub/loadsave.asm) and of scr_tenant (sub/scrstmt.asm); ex_key_stmt is
                ; scr_key's KEY(n) exit (basic/trapstmt.asm)
                ; z80flow: targets exec_stmt run_prog_top end_line_end bp_ret bload_cont ms_bsave ms_bload key_drain disk_error load_error clr_wipe exa_loop ex_key_stmt
                ret                         ; -> the continuation, HL = its cursor

; (trap_syntax, the trappable ERR 2 of the trap statements, is an alias of pl_syntax
; in basic/aliases-early.inc: its users sit above this file, and pasmo 0.5.3 reads such
; an alias as 0 there.)

; --- onoff_decode: in basic/files.asm ---


    IF TRAPS_T5
; ===========================================================================
; INTERVAL (docs/spec-traps-t5-interval.md).
;
; INTERVAL is not a keyword. It is a reserved-word compound: `INT` + the literal bytes
; "ER" + `VAL`, i.e. FF 85 45 52 FF 94 (the same shape as MAXFILES = MAX+FILES in
; kwtable.inc; byte-identical to the VG-8020's crunch). The crunch finds INT first and the statement layer
; matches the
; resulting byte sequence, so both entry points need a literal compare instead of a
; `cp`.

; --- iv_match: does the cursor spell INTERVAL's compound? --------------------
;   IN:  HL -> the selector byte AFTER the $FF prefix (the caller consumed it).
;   OUT: CF=1 -> HL is past the whole compound (on the `=` or the ON/OFF/STOP).
;        CF=0 -> HL UNMOVED, so the caller's fall-through is undisturbed.
;   Clobbers A, B, DE.
iv_match:
                push    hl
                ld      de,iv_seq
                ld      b,5
iv_m_lp:
                ld      a,(de)
                cp      (hl)
                jr      nz,iv_m_no
                inc     hl
                inc     de
                djnz    iv_m_lp
                pop     de                  ; discard the saved cursor; HL is past
                scf
                ret
iv_m_no:
                pop     hl                  ; restore -- the caller still needs it
                or      a                   ; CF = 0
                ret
; (iv_seq, which `ld de,iv_seq` reads, lives in basic/graphics.asm.)

    ENDIF

; --- ex_ff_stmt: the `$FF <selector>` statement fork ---
; A statement that starts with a two-byte function token. MID$ ($FF $83) is the
; string-assignment form; STRIG ($FF $A3) arms the STRIG trap. Anything else falls
; into ex_mid_stmt's Syntax error. ex_mid_stmt is entered on the selector byte: this
; fork has already done the `inc hl` and fetched it, so the byte is not re-fetched.
ex_ff_stmt:
                inc     hl                  ; -> the selector byte
                ld      a,(hl)
                cp      STRIG_TOKEN         ; STRIG(n) ON|OFF|STOP
                jp      z,ex_strig_stmt     ; (entered with HL on the selector)
    IF TRAPS_T5
                call    iv_match            ; INTERVAL ON|OFF|STOP
                jp      c,ex_interval       ; CF=0 leaves HL on the selector, so
    ENDIF                                   ; ex_mid_stmt's Syntax error is unchanged
                jp      ex_mid_stmt
