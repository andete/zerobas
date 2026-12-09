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
                ; The typed line is executed as a virtual line through the ordinary
                ; run loop, not by a bare `jp exec`. `exec` only walks statements; the
                ; three control-transfer protocols (GOTOFLAG, RESUMEFLAG+RESUMEPTR,
                ; ENDFLAG) are serviced by the loop around it, so GOTO / GOSUB /
                ; RETURN / a continuing NEXT typed directly need it to take effect.
                ld      hl,dir_line         ; CURLINE := the ROM line header -- which IS
                ld      (CURLINE),hl        ; the definition of direct mode (see rp_exec)
                xor     a                   ; the loop's own flags must start clean:
                ld      (ENDFLAG),a         ; a leftover ENDFLAG from the last STOP
                ld      (RESUMEFLAG),a      ; would abort this line before statement 1,
                ld      (GOTOFLAG),a        ; and a stale RESUMEFLAG would divert it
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
                ; Evidence: scratchpad/prgend_overrun.py.
                push    hl                  ; tokenise's source cursor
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
                ; rp_lp` whenever a handler is armed -- from the REPL that would jump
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

; Evidence: scratchpad/fnamedev_probe.py.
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
; Clears variables and the control stacks, then runs lines from CURLINE. A
; statement may redirect the flow: GOTO sets GOTOFLAG + GOTOTGT (branch to a
; line start); RETURN / a continuing NEXT set RESUMEFLAG + RESUMEPTR (resume at
; an exact token position, CURLINE already pointing at its line); END/STOP set
; ENDFLAG (stop). Otherwise execution falls through to the next line. BLOAD,R
; hands off.
; `RUN <lineno>` (docs/spec-basic-runline.md) starts execution AT that line; the only difference from a bare
; RUN
; is which line CURLINE names. GOTOTGT carries it (safe as a second tenant: run_prog
; clears GOTOFLAG, so the only reader, rp_goto, cannot fire on a stale value, and
; every path that reads GOTOTGT sets it first). Bare RUN seeds it with TXTTAB, so
; run_prog_at is entered with the invariant already true.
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
                xor     a                   ; (CONTVALID was dropped by clear_vars above)
                ld      h,a                 ; GOTOFLAG and ENDFLAG are adjacent:
                ld      l,a                 ;  one word store clears both
                ld      (GOTOFLAG),hl
    IF ENDFLAG != GOTOFLAG+1
                db      RUN_CLEARS_GOTOFLAG_AND_ENDFLAG_AS_ONE_WORD
    ENDIF
                ld      (RESUMEFLAG),a
                ld      (DIRECTF),a         ; run mode (0): errors get " in <line>"
                ; SAVSTK is not written here: rp_lp writes it on every pass, before
                ; anything can read it.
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
                ld      hl,(GOTOTGT)        ; the line to begin at (TXTTAB for a bare
                ld      (CURLINE),hl        ; RUN, set at run_prog above)
rp_lp:
                ; Re-base the stack on the frontier. ctl_alloc is the only path that
                ; moves the stack (ctl_reloc, below); the sites that raise the frontier
                ; (RETURN, NEXT x2, the DEF FN frame x3, the string-heap frame) move
                ; nothing, so without this every alloc/free cycle would leak the
                ; frame's size out of the machine stack (`FOR I=1 TO 800:GOSUB:RETURN:
                ; NEXT` would stall after ~360 iterations). This reclaims whatever was
                ; freed, wherever and by whoever, on the next pass through the loop.
                ; Sited here because the live block is exactly one word: the loop is
                ; entered by `call run_loop` and everything a line pushed is gone by the
                ; time it comes back, so run_prog's return address is all there is.
                ; Every entry (rp_run's fallthrough, rp_goto, the trap-fired branch,
                ; rp_resume) arrives with SP == SAVSTK, so the word is in the same place
                ; on all four.
                ; SP is briefly CSP itself, which is safe: frames live above the
                ; frontier, in [CSP, CTLTOP), so an interrupt landing in the two
                ; instructions pushes into stack territory and pops back out.
                ; Evidence: scratchpad/spmerge_gosubdrain.py.
                pop     de                  ; run_prog's return address
                ; z80flow: ld-sp -2
                ld      sp,(CSP)            ; the frontier, re-read every line so the
                                            ; stack follows CLEAR/RUN for free
                push    de
                ld      (SAVSTK),sp         ; the anchor moves with it -- an abort or
                                            ; RESUME unwinds to the word just pushed
                ld      a,(RESUMEFLAG)      ; resume mid-line (RETURN / NEXT)?
                or      a
                jr      nz,rp_resume
                ld      hl,(CURLINE)
                ld      e,(hl)              ; DE = link to next line
                inc     hl
                ld      d,(hl)
                dec     hl
                ld      a,d
                or      e
                ; Falling off the end while still owing a RESUME is an error (docs/spec-basic-err21-
                ; no-resume.md §3.1) (`No RESUME in <line>`): the test is a prefix, above everything else
                ; this exit does. On the arm that survives, ONEFLG is 0 by the test just
                ; below; on the other, the ERR 21 abort funnels through fre_abort_low,
                ; which clears ONEFLG unconditionally. A is d|e, i.e. already 0 on this
                ; arm; the test clobbers it.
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
                inc     hl                  ; skip link (2) + lineno (2)
                inc     hl
                inc     hl
                inc     hl                  ; HL -> token body
                ; TRON: decorate this line with `[<lineno>]` before it runs
                ; (basic/missing.asm). This is the only fresh-line entry point, which
                ; gives the measured trace shapes without any extra test:
                ;   * rp_goto (GOTO/GOSUB/trap dispatch) and the fall-through to
                ;     the next line both re-enter at rp_lp, so both are traced;
                ;   * a mid-line resume (RETURN, a continuing NEXT) takes the
                ;     rp_resume branch above this and reaches rp_exec without
                ;     passing here, so it is silent.
                ; (FOR/NEXT traces [20][30][30][40]; GOSUB [40][20].)
                ;
                ; No direct-mode test is needed: a typed line runs via `jp rp_exec`
                ; (dispatch_line), which never enters rp_lp. The one case that comes
                ; back through here after a typed line, the fall-through off dir_line,
                ; returns to the REPL on the $0000 link above.
                ld      a,(TRACEFLAG)
                or      a
                call    nz,trace_line       ; preserves HL (the token cursor)
                jr      rp_exec

rp_resume:
                xor     a
                ld      (RESUMEFLAG),a
                ld      hl,(RESUMEPTR)      ; HL -> exact statement to resume at
rp_exec:
                ; Before the next line / statement: derive DIRECTF, then check the interrupt
                ; latch for a break. HL = the statement about to run, CURLINE already correct.
                call    savtxt_of           ; SAVTXT := the byte before it, as MS-BASIC keeps it
                push    hl                  ; guard the resume pointer across the derive
                ; DIRECTF is derived, not carried, and this is the point every line
                ; entry and every mid-line resume passes through
                ; (docs/spec-basic-direct-ctrl.md §5; see derive_directf).
                call    derive_directf
                pop     hl
                ; Break on the interrupt's INTFLG latch, as the VG-8020 does, not on
                ; the key's level (BREAKX). INTFLG is an edge latch: 3 once per
                ; CTRL-STOP press, 4 per STOP press. 4 pauses the program until the
                ; next STOP; a CTRL-STOP there breaks. One press = one latch.
                ; Evidence: scratchpad/brkconsume_run.out.
                ld      a,(INTFLG)
                or      a
                call    nz,es_latch         ; the one consumer (below), also called by
                                            ; exec_stmt at every statement
                jr      rp_trapchk
                ; Evidence: scratchpad/stoptrap_wp_draft.out.
rp_trapchk:                                 ; interrupt-trap dispatch point; also
                                            ; re-entered by rp_break after latching STOP.
                                            ; Gate is one RAM load in the no-trap case.
                ; Direct mode does not dispatch traps (docs/spec-basic-direct-
                ; ctrl.md §6): routing it through this loop must not make traps fire at
                ; the prompt, and whether the reference does so is unmeasured. The same
                ; reason makes rp_break skip the STOP trap's latch arm in direct mode.
                ; The trap test itself is in exec_stmt (es_trap, basic/traps.asm),
                ; which every statement of the line passes through; kept here it would
                ; count a deferred `X ON` twice at a line start.
rp_run:
                call    exec                ; run line (may set flags or hand off)
rp_ran:                                     ; (NEWSTT $4601 goes on here too: basic/vars.asm)
                ld      a,(ENDFLAG)
                or      a
                ret     nz                  ; END / STOP
                ld      a,(RESUMEFLAG)      ; RETURN / continuing NEXT -> resume
                or      a
                jr      nz,rp_lp
                ld      a,(GOTOFLAG)
                or      a
                jr      nz,rp_goto
                ld      hl,(CURLINE)        ; fall through to the next line
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ex      de,hl               ; HL = link (next line)
                ld      (CURLINE),hl
                jp      rp_lp
rp_goto:
                xor     a
                ld      (GOTOFLAG),a
                ld      hl,(GOTOTGT)
                ld      (CURLINE),hl
                jp      rp_lp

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
; Evidence: scratchpad/kwdrain_newdefect.py.
    IF BASICINT_PINS
                                            ; (ex_new and the end_line_end it falls
                                            ; into live in basic/files.asm in the
                                            ; shipping build)
    ELSE
ex_new:
                ; NEW takes no argument (as the VG-8020): `NEW 1` is `Syntax error` and the program
                ; survives, so the check comes first, before anything is cleared.
                ; Evidence: scratchpad/newarg_before.out.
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
; Clobbers A (and the flags). Everything else is preserved -- rp_exec calls it
; with the resume pointer live in HL.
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
; dir_line+2 -- and rp_lp returns to the REPL on that one before reaching rp_exec.
;
; It is a routine, not inline in rp_exec, because rp_exec is not the only place that
; needs it (docs/spec-basic-locarg.md §5): the ON ERROR re-raise restores the erroring statement's CURLINE
; and
; aborts through rerr_msg, which never passes rp_exec. The two cases that disagree
; fail in opposite directions: a typed disarm after a stored-line error must print
; the " in <line>" suffix, and a stored-handler disarm after a typed error must not
; print one (docs/spec-basic-onerr0.md §7). Opposite directions is why this is a
; derive and not a constant.
; (derive_directf's body is in basic/field.asm; it is entered only by `call`, from
; rp_exec.)
rp_break:
                ; Consume the interrupt's CTRL-STOP latch: the VG-8020's interpreter
                ; leaves INTFLG 0 once it has handled the key, so a later ISCNTC does
                ; not break on a press BASIC already handled.
                ; Evidence: scratchpad/intflg_left_run.out.
                xor     a
                ld      (INTFLG),a
                ld      a,(DIRECTF)         ; direct mode: no trap machinery (see
                or      a                   ; rp_trapchk) -> always the classic break,
                jr      nz,rp_do_break      ; reported as a bare "break" by do_break
                ; STOP trap (spec-traps-t1-stop-reslice.md §6/§12.3). `ON STOP GOSUB`
                ; + `STOP ON` makes the program unbreakable from the keyboard. While the
                ; STOP entry is ON or SERVICING the key never breaks (as the VG-8020); a press is
                ; latched into PENDING and fires the handler once.
                ;   ON / SERVICING -> latch, never break
                ;   OFF / STOP     -> the classic break
                ; Both sampled states have bit 0 set (ON=01, SERVICING=11) and neither
                ; unsampled one does (OFF=00, STOP=10), so the state test is one `bit 0`,
                ; the same test ep_strig_lp uses (the T2 STRIG model, spec-traps-t2-
                ; strig.md §4).
                ; A press while the handler runs cannot fire then (state != ON), but
                ; trap_return_check re-raises TRAPPEND when RETURN restores ON, so it
                ; fires exactly once afterwards; it never breaks out of the handler.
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
                                            ; Evidence: scratchpad/jr_mapper.py.
rp_real_break:
                ; The break is edge-triggered on this path too: with `ON STOP GOSUB` +
                ; `STOP ON`, the handler running, and then `STOP OFF` while the key is
                ; still down, the VG-8020 answers `< 1 >` (the trap took the edge),
                ; not `Break in 50`. A press the trap took was consumed (INTFLG cleared
                ; at rp_break) and does not latch again while held, so there is no
                ; shadow to ask.
                ; Evidence: scratchpad/ctrlstop_probe.py.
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
;   rp_lp's $0000-link exit      HL = 0, the "re-enter FRESH at CONTLINE" sentinel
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
; RESUMEPTR and re-enter the run loop. Otherwise report "Can't CONTINUE".
; Reached as a direct-mode statement from the REPL.
; CONT does not consume the resume point (docs/spec-basic-cont-record.md §2.1): a second bare CONT
; re-resumes the
; same point, and after a run that has finished that point is the $0000 end
; marker, so it resumes past the end, runs nothing and returns silently to Ok.
ex_cont:
                ld      a,(CONTVALID)
                or      a
                jr      z,ex_cont_no        ; nothing to continue
                ; flags and stacks are intact from the suspended run (a break
                ; never clears them); just point the loop at the saved resume
                ; position and run.
                ld      hl,0                ; GOTOFLAG and ENDFLAG are adjacent: one
                ld      (GOTOFLAG),hl       ; word store clears both
    IF ENDFLAG != GOTOFLAG+1
                db      CONT_CLEARS_GOTOFLAG_AND_ENDFLAG_AS_ONE_WORD
    ENDIF
                                            ; DIRECTF is not set here: rp_exec derives
                                            ; it from CURLINE (docs/spec-basic-direct-ctrl.md
                                            ; §5), and CONTLINE is always
                                            ; a stored line's link address (a
                                            ; direct-mode break leaves no resume point).
                ld      hl,(CONTLINE)
                ld      (CURLINE),hl
                ld      hl,(CONTPTR)
                ld      (RESUMEPTR),hl
                ; RESUMEFLAG is derived from CONTPTR (it only has to be non-zero;
                ; docs/spec-basic-cont-record.md §3.5).
                ; CONTPTR = 0 -> RESUMEFLAG = 0 -> rp_lp enters the line fresh (and
                ; CONTLINE is the $0000 marker, so it stops again, silently). Any
                ; real pointer resumes mid-line. A constant `ld a,1` would resume
                ; mid-line at address 0.
                ld      a,h
                or      l
                ld      (RESUMEFLAG),a      ; resume mid-line at CONTPTR (0 = fresh)
                ; Re-enter the loop at the depth its exit `ret` unwinds from
                ; (docs/spec-basic-cont-depth.md §2/§3). CONT
                ; is reached from inside the loop's own `call exec`, so without
                ; this a stale return frame sits underneath and the loop's exit
                ; `ret` lands back inside the loop body instead of at the REPL (and
                ; after the $0000-link exit ENDFLAG is 0, so the loop would run
                ; whatever follows the program).
                ; SAVSTK is dl_cmd's anchor for the CONT line itself (written just
                ; before its `jp rp_exec`), so it is fresh here -- the same anchor
                ; raise_error's trap branch restores.
                ; This discards exec's frame, so anything after CONT on the typed
                ; line is dropped, as on the VG-8020. GOSUB/FOR frames are untouched
                ; (they live in their own RAM stacks, GSP/FSP).
                ld      sp,(SAVSTK)
                jp      rp_lp               ; re-enter the run loop
ex_cont_no:
                ; Inside a running program this is a real, trappable ERR 17, as on the VG-8020.
                ld      a,(DIRECTF)         ; CONT inside a running program with
                or      a                   ; nothing to continue is a real, trappable
                ld      a,17                ; ERR 17 (`Can't CONTINUE in <line>` when
                jp      z,raise_error       ; untrapped, which stops the run)
                                            ; Evidence: scratchpad/contusr_run.out.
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

; --- DELETE / RENUM / AUTO: zerobas-sub2 page 0 ---------------------------------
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
; nested under sub2's CALSLT frame. The tenant parses, sets RL_AUTO and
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
; FOR opened since this GOSUB. Shared by ex_gosub / eon_gosub and the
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
; gosub_stk_over: shared control-stack-overflow tail (ex_gosub + eon_gosub).
gosub_stk_over:
                ; The VG-8020 empties its stack on this overflow, so the pool goes
                ; too: in the handler of a trapped GOSUB overflow FRE(0) reads nearly
                ; all memory and a RETURN is `RETURN without GOSUB` (a plain trapped
                ; ERROR inside one GOSUB keeps its frame, on both machines). ctl_reset empties the pool
                ; as RUN / CLEAR do (every GOSUB / FOR / DEF FN frame and trap
                ; record); the word at SAVSTK -- run_prog's return, just above this
                ; statement's own stack -- is untouched, so the trap branch and the
                ; abort still unwind to it, and the run loop re-bases SP on the new
                ; frontier at the handler's first line (rp_lp).
                ; Evidence: scratchpad/gosubedge_probe.py.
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
                call    req_lineno          ; $0E,<lineno LE> expected --
                                            ; BC = target, HL = just past the line
                                            ; number -- not yet the resume point
                ; The resume point is the end of the statement, not the byte after
                ; the line number: `GOSUB 100 ZZ` is accepted on both references
                ; and the ZZ never runs. Done here and at eon_gosub rather than at
                ; the shared `goto_take_bc` below, which serves GOTO too (GOTO never
                ; comes back to its tail).
                call    skip_stmt_tail      ; HL -> ':' or EOL; BC (the target) kept
                call    gosub_push          ; push frame; BC=target kept; CF set = full
                jr      c,gosub_stk_over
                jp      goto_take_bc        ; BC = target; arm GOTOTGT/GOTOFLAG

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
                ld      (RESUMEPTR),bc
; set_resumeflag_ret: shared tail -- ex_resume's res_setptr (basic/interp.asm)
; jumps in here after its own `ld (RESUMEPTR),hl`.
set_resumeflag_ret:
                ld      a,1
                ld      (RESUMEFLAG),a
                ret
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

; --- for_name: parse a FOR/NEXT loop variable into the frame key -------------
; Shared by ex_for and ex_next (docs/spec-basic-forvar.md §4.3).
; in:  HL = cursor at the name's first letter (the caller has run is_letter).
; out: FOR_CUR[0..2] = the frame's KEY; A = the resolved type; BC = the key
;      (var_name_key's, untouched by for_key -- ex_for hands A and BC straight to
;      var_alloc_or_find); HL advanced past the whole name and its type suffix.
; Clobbers A, BC, DE, HL (var_name_key's own contract).
;
; The key is [name1][name0][type], not [name0][name1][type]: `LD (nn),BC` writes
; C first and var_name_key returns B = name0 / C = name1, and for_get/
; for_set_typed read it straight back with `ld bc,(FOR_CUR)`. So name0 lives at
; FOR_CUR+1, and every reader says +1 deliberately; name1 is 0 for any
; single-character name, so a bare-NEXT sentinel on FOR_CUR+0 would match
; `NEXT A` against any top frame.
;
; FOR_CUR is also NEXT's key: it is scratch that only ex_for and nx_have write,
; and nx_have writes it after the match, so ex_next parks its parsed key here
; and nx_scan compares each frame against it in place; the ldir after a match
; rewrites the same three bytes.
;
; for_key is the second entry point (for_name falls into it): ex_next parses
; with tgt_parse, which resolves a subscript too, but the frame-key store is the
; same three fields. ex_for must not switch to tgt_parse (spec-basic-nxary.md
; §5.2).
for_name:
                call    var_name_key        ; BC = key, HL past name + suffix,
for_key:                                    ; (VARTYPE) = the resolved type (the
                ld      (FOR_CUR),bc        ; suffix, or the DEFtbl default for
                ld      a,(VARTYPE)         ; name0 when there is none)
                ld      (FOR_CUR+2),a
                ret

; --- for_set_at: FOR's start value -> the loop variable's ENTRY --------------
; in:  HL = the entry ex_for created-or-found before the start expression, the
;      value live as eval left it, FOR_CUR[2] = the type.
; A `%` loop variable keeps eval's int16 tail (FACTYP forced to 2), so
; `FOR A%=1.7 TO 3` starts at 2 on both references (the int coercion would
; truncate to 1). Any other type takes the value whole (`FOR A=.5` starts at
; .5). Falls into var_store_at.
; With I new, the VG-8020's `FOR I=FRE(0) TO ...` reads 11 B less than if I were
; created after the start expression: it makes I's 11 B double before that
; expression runs. ex_for's header has the order.
; Evidence: scratchpad/letnew_run.out.
for_set_at:
                ld      a,(FOR_CUR+2)
                cp      2
                call    z,set_factyp2       ; a `%` loop keeps eval's int16 tail;
                                            ; set_factyp2 touches A and FACTYP only
; --- var_store_at: HL = a scalar's ENTRY -> coerce the live RHS into it ------
; in:  HL = the entry ([name0][name1][type][value]), DE valid iff (FACTYP) == 2,
;      else FAC/FACTYP hold the RHS's own float value -- var_store_fac's RHS
;      contract exactly.
; out: the value field holds the RHS coerced into the ENTRY's own type, by
;      var_store_fac's rules (§11.2): int TRUNCATES in the strict int16 domain
;      (fac_to_int_strict), single ROUNDS to 6 digits, a double already in FAC is
;      written as it stands and anything else is widened and packed.
;      A coercion-time Overflow sets FPERR and writes NOTHING -- the caller's
;      fp_stmt_done raises it. Clobbers A, B, C, D, E, H, L.
; var_store_fac's store with its lookup taken out: LET and FOR find-or-create the
; target before the right side and hand the entry here, so there is one lookup
; and no key/type carried across the coercion. The type comes from the entry's
; own type byte. var_store_fac stays for its keyed callers (NEXT, READ / INPUT
; targets, an FN call's formals).
var_store_at:
                inc     hl
                inc     hl
                ld      a,(hl)              ; A = the entry's own type (2/4/8)
                inc     hl                  ; HL = its value field
                push    hl                  ; [value] across the coercion
                cp      2
                jr      z,vsa_int
                cp      4
                jr      z,vsa_single
                ld      a,(FACTYP)          ; a double already in FAC is
                cp      8                   ; already packed and rounded
                jr      z,vsa_dbl
vsa_dwiden:                                 ; ary_store_write enters here: an array
                                            ; element is always widened + repacked
                                            ; (no already-packed-double skip)
                call    widen_and_finalize  ; exact widen + pack as double
vsa_dbl:
                ld      a,8                 ; the byte count
                jr      vsa_copy
vsa_single:
                call    arga_widen
                call    round_single_and_pack ; 6-digit half-up round + pack
                ld      a,4
vsa_copy:
                pop     de                  ; DE = the value field
                ld      c,a                 ; C = the byte count
                ld      a,(FPERR)
                or      a
                ret     nz                  ; coercion Overflow -> nothing written
                ld      b,a                 ; B = 0
                ld      hl,FAC
                ldir                        ; FAC -> value field, verbatim
                ret
vsa_int:
                call    fac_to_int_strict   ; DE = the value (truncated, strict int16);
                                            ; FPERR on overflow
                pop     hl                  ; HL = the value field
                ld      a,(FPERR)
                or      a
                ret     nz                  ; Overflow -> nothing written
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ret
; --- ary_store_write: an ARRAY element's store (ex_let_arr, and READ / INPUT /
; INPUT # through tgt_store_fac). HL = the element's value field, A = its type
; (2/4/8); DE / FAC = the RHS, var_store_fac's RHS contract. It is var_store_at
; past its entry-type read -- the same frame ([value] pushed, A = type) -- and the
; double arm enters at vsa_dwiden, below the FACTYP==8 skip, so an element is
; always widened + repacked. Overflow: FPERR set, nothing written.
ary_store_write:
                push    hl
                cp      2
                jr      z,vsa_int
                cp      4
                jr      z,vsa_single
                jr      vsa_dwiden

; --- slot_store / slot_load: a FOR frame's typed limit/step slot -------------
; A slot is [FACTYP][8]: an int16 in its first two bytes, or FAC's eight. Its
; job is to hand NEXT the value exactly as the factor that FOR evaluated left it,
; so combine_add / combine_cmp see the same operand an expression would.
; slot_store: HL = slot, the value live (FACTYP + DE or FAC). Clobbers A,BC,DE,HL.
; An exact-int16 limit/step is kept as an int16 slot -- an int16 as eval left it,
; or a single/double that holds an exact int16 (`TO N` with N = 300) converted
; (nx_pki), for `%` loops too. Both slots int16 sends NEXT down its int path
; (nx_fast); the first NEXT that cannot take it widens the int16 slots for good
; (nx_demote) into the packed double, so the BCD path never widens per pass. A
; fraction or a value past int16 is stored as it stands. A `%` loop with a
; fractional slot runs the general path, which gives the same answers (an exact
; int16 compares and adds the same as the double holding it, and an add past
; int16 is ERR 6 at the int store whichever operand type promoted it);
; nx_demote never widens a `%` loop's int16 slot back.
slot_store:
                ld      a,(FACTYP)
                ld      b,a                 ; B = the type = the byte count (4 / 8)
                and     3                   ; 2 = an int16 (kept); 3 = a string --
                jr      nz,sst_go           ; neither is a float to test
                push    hl
                ld      hl,FAC
                call    nx_pki              ; an exact int16 in a single/double?
                pop     hl
                jr      c,sst_go            ; no: stored as it stands
                ld      a,2                 ; yes: an int16 slot, DE = the value
                jr      sst_typ
sst_go:
                ld      a,(FACTYP)
sst_typ:
                ld      (hl),a
                inc     hl
                cp      2
                jr      nz,sst_fac
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ret
sst_fac:
                ex      de,hl
                ld      hl,FAC
                ld      bc,8
                ldir
                ret
; slot_load: HL = slot -> FACTYP, and DE (int16) or FAC. Out: A = the byte whose
; bit 7 is the value's SIGN -- an int16's high byte, a BCD value's lead byte
; (sign + exponent). Clobbers A,BC,DE,HL.
slot_load:
                ld      a,(hl)
                ld      (FACTYP),a
                inc     hl
                cp      2
                jr      nz,sld_fac
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ld      a,d
                ret
sld_fac:
                ld      de,FAC
                ld      a,(hl)
                ld      bc,8
                ldir
                ret

; --- ex_for: FOR <var> = <init> TO <limit> [STEP <step>] ---------------------
; Create-or-find the loop variable, assign init to it, then push a frame
; [name1][name0][type][limit slot:9][step slot:9][CURLINE:2][resume-ptr:2] (25 B,
; the reference's size; sysvars.inc FOR_FRAME) and fall through to run the loop
; body (the statements following FOR). NEXT consults the top frame.
;
; The loop variable is an ordinary scalar variable reference (docs/spec-basic-
; forvar.md): any name (2 significant chars), any type suffix, the DEFtbl
; default when there is none -- what LET and READ and INPUT accept.
;
; The type is in the frame because the references put it in the match:
; `FOR A%=1 TO 3` / `NEXT A` is NEXT without FOR on both machines, so the loop
; variable's identity is (name0, name1, type) and nx_scan compares all three.
; One field serves both the match and the store: var_find_typed keys on exactly
; that triple.
;
; The variable exists before the start expression runs (the VG-8020's
; `FOR I=FRE(0) TO ...` with I new reads 11 B less -- I's whole double entry),
; so the lookup is made in front of inc_eval and the store goes through the
; entry (for_set_at). Still one lookup; `FOR A$=` is refused before it, so a
; string name is never created here.
; `FOR A(1)=` is a Syntax error (both references): var_name_key walks a name and
; a suffix and never a subscript, so it leaves HL on the `(` and the EQ_TOKEN
; test below rejects it.
    IF BASICINT_PINS
                                            ; (ex_for lives in basic/fat.asm in the
                                            ; shipping build)
    ELSE
ex_for:
                inc     hl                  ; past the FOR token
                call    req_letter          ; FOR needs a loop variable
                call    for_name            ; FOR_CUR[0..2] = the key; A = the type
                cp      DEFTBL_STR          ; `FOR A$=` -- and `DEFSTR A` / `FOR AB=` --
                jp      z,type_mismatch_error ; are ERR 13, not ERR 2 (both refs). The test is on
                                            ; the resolved type, not on the `$`
                                            ; char.
                push    hl                  ; [cursor]
                call    vaof_oom            ; A = the type, BC = the key (for_name's
                                            ; out) -> HL = the variable's entry,
                                            ; created zero-valued if new, before
                                            ; the start expression; Out of memory
                                            ; raised inside (vaof_oom)
                ex      (sp),hl             ; HL = cursor, [entry] across '=' + eval
                call    skip_eq             ; '=' -> $EF
                jp      nz,stmt_error
                call    inc_eval            ; DE = initial value, HL advanced
                ex      (sp),hl             ; HL = entry, [cursor]
                push    hl                  ; [cursor][entry]
                call    for_set_at          ; var := initial value, through the entry
                pop     de                  ; DE = the entry
                pop     hl                  ; HL = the cursor
                push    de                  ; [entry] -- kept for the frame
                call    skip_spaces
                cp      TO_TOKEN           ; TO -> $D9
                jp      nz,stmt_error
                call    inc_eval            ; the limit, as a factor leaves it
                push    hl
                ld      hl,FOR_LIM
                call    slot_store          ; typed, not an int16 tail
                pop     hl
                call    set_factyp2         ; the default STEP below is an int16 1
                call    skip_spaces
                ; The default is loaded first and eval overwrites it, so the two
                ; arms need no join. `ld de,nn` touches no flag, so the CP below
                ; still reads skip_spaces' char.
                ld      de,1                ; default step = +1
                cp      STEP_TOKEN         ; STEP -> $DC (optional)
                jr      nz,ef_havestep
                call    inc_eval            ; DE = step
ef_havestep:
                push    hl
                ld      hl,FOR_STEP
                call    slot_store          ; the step, typed
                pop     hl
                ; The loop variable's entry is cached in the int16 limit's spare
                ; slot bytes (+3..+4 of FOR_LIM: an int16 uses two of the eight):
                ; nx_fast, which runs only when limit and step are int16, reads it
                ; instead of walking the scalar chain every pass. Safe for the
                ; frame's life: a new scalar is inserted at ARYTAB and shifts only
                ; the arrays (sub/arrays.asm scv_alloc), and CLEAR / RUN / NEW / a
                ; typed line drop every frame before anything else can move.
                pop     de                  ; DE = the entry
                ld      a,(FOR_LIM)
                cp      2
                jr      nz,ef_nocache       ; a float limit uses those bytes
                ld      (FOR_LIM+3),de
ef_nocache:
                ld      (FOR_BODY),hl       ; the resume ptr (loop body)
                push    hl                  ; and it rides the stack to the tail
                                            ; below instead of being re-loaded --
                                            ; ldir does not touch the stack
                ld      hl,(CURLINE)        ; HL is free: the body rides the stack and
                ld      (FOR_LINE),hl       ; HL is reloaded with FOR_FRAME just below
                ; FSP is not touched here, and the NEXT walk rests on that: the FOR
                ; run is [CSP, FSP), so lowering the frontier is the push and the run
                ; stays contiguous -- nothing but a FOR frame is pushed without also
                ; moving FSP.
                ; A fault the limit or STEP expression deferred (a string: Type
                ; mismatch; STEP with nothing: Missing operand) is raised here,
                ; before the frame is pushed, so the NEXT that RESUME NEXT reaches
                ; finds no frame, as on both references. The _popbc entry discards
                ; the body pointer pushed above along with its own return.
                ; The two calls below must stay the size of the `ld hl,FOR_FRAME /
                ; call ctl_alloc` pair they replace (6 B): an inline 3 B call here
                ; shifted the code up to the $6CF3 pin and machine code that calls
                ; into that stretch (Chuckie Egg) reset.
                ; Evidence: probes/basic/spec/kfor.py.
                call    check_expr_errors_popbc
                call    for_alloc           ; HL := FOR_FRAME, ctl_alloc (its carry out)
                jp      c,ef_over           ; collided with the variable area
                ex      de,hl               ; DE = the frame base (ldir destination)
                ld      hl,FOR_CUR          ; push the FOR_FRAME-byte frame
                ld      bc,FOR_FRAME
                ldir
                jp      pop_exec            ; HL = loop body -> run it
    ENDIF
; ef_over is an alias of gosub_stk_over (byte-identical, position-independent).
; Evidence: tools/dupspan_indep.py.
ef_over         equ     gosub_stk_over

; --- ex_next: NEXT [<var>] ---------------------------------------------------
; Step the loop variable of the matching FOR frame, test against the limit, and
; either resume at the frame's body (loop continues) or pop the frame and run on
; (loop ends). A named NEXT closes any inner frames above the matching one.
;
; The name parse is for_name's, shared with ex_for, and the match is a
; three-byte compare against FOR_CUR[0..2] -- name0, name1 and the resolved type.
;
; NEXT takes a comma-separated list (docs/spec-basic-nxlist.md): `NEXT B,A` is
; exactly `NEXT B : NEXT A`. nx_end reads the `,` and re-enters at nx_comma; the
; loop-continues exit (nx_again) resumes at the frame's own body and never sees
; it, so the inner body runs its full count before the list moves on.
; The list state is the sentinel's value, not a flag or a RAM cell: nx_scan
; treats FOR_CUR+1 = 0 as "match the top frame" and any other non-letter as
; "match nothing", so ex_next parks 0 and nx_comma parks 1. That one byte makes
; `NEXT B,` a NEXT without FOR while a bare `NEXT` takes the top frame.
;
; A `$` NEXT name is not rejected here: `FOR A=1 TO 3` / `NEXT A$` is NEXT
; without FOR on both references, not Type mismatch. var_name_key resolves a `$`
; name's type to DEFTBL_STR (docs/spec-basic-forvar.md §4.2), a code ex_for refuses to put in a frame, so
; such a
; key matches nothing, walks the stack out and raises ERR 1.
ex_next:
                xor     a                   ; 0 = "a bare NEXT here matches the TOP
                jr      nx_head             ; frame"
nx_comma:
                ; Reached only from nx_end, with HL on the `,` of a list.
                ; 1 = "a bare NEXT here matches NOTHING". A trailing comma is not a
                ; bare NEXT: `FOR A / FOR B / NEXT B,` is NEXT without FOR on both
                ; references even though an outer frame is standing. 1 is not 0 and
                ; is not a letter, so nx_scan's 3-byte compare walks the whole stack
                ; out and nx_nofor raises ERR 1.
                ld      a,1
nx_head:
                ld      (FOR_CUR+1),a       ; park the sentinel; for_name overwrites it
                rst    $10                ; past the NEXT token (or past the `,`)
                ; CHRGTR's Z is exactly "0 or `:`" -- the terminator nx_notletter
                ; accepts after is_letter fails -- and leaves A = that byte, NC. A
                ; bare NEXT goes straight on.
                jr      z,nx_find
                call    is_letter
                jr      nc,nx_notletter     ; no variable -- the parked sentinel stands
                ; A NEXT operand is an ordinary variable reference, subscript and
                ; all (docs/spec-basic-nxary.md). `NEXT A(1)` is NEXT without FOR
                ; but `NEXT A(99)` is Subscript out of range, so the subscript is
                ; evaluated -- and it auto-DIMs too (trap the error, then DIM, reads
                ; Redimensioned array on both references). That is tgt_parse's
                ; ary_op0_resolve op=0; the call sites are tabulated in tgt_parse's
                ; own header (basic/vars.asm).
                call    var_str_type        ; A = mode (0 num / 1 str); HL NOT advanced.
                                            ; The $ arm must pick the STRING array
                call    tgt_parse_req      ; BC=key, (VARTYPE)=type, (TGT_ADDR)=elem
                                           ; Subscript out of range
                call    for_key             ; FOR_CUR[0..2] = (BC, VARTYPE)
                ; On the array path BC and (VARTYPE) are whatever ary_op0_resolve
                ; left behind, so the key stored here is not the name's. That does
                ; not matter, because the store below makes it unmatchable, and it
                ; is cheaper to call for_key unconditionally than to branch around
                ; it.
                ; An element matches no frame: (TGT_ADDR) is 0 for a scalar and an
                ; array element lives in RAM above $8000, so the high byte is 0 iff
                ; scalar -- otherwise it is >= $80, which no is_letter-gated name0
                ; can be. The key is unmatchable and ERR 1 falls out with no error
                ; path.
                ld      a,(TGT_ADDR+1)
                or      a
                jr      z,nx_find           ; a scalar keeps its real key
                ld      (FOR_CUR+1),a
                jr      nx_find
; nx_nofor sits here, ahead of nx_find, to stay within `jr z` reach of nx_bound.
; Entered only by that `jr`; nothing falls into it.
nx_nofor:
                pop     hl                  ; discard the saved cursor
                ld      a,$CB               ; "next without for" landmark
                ld      (ERRMARK),a
                ld      a,1                 ; ERR 1: next without for
                jp      raise_error
nx_notletter:
                ; `NEXT 1` is ERR 2 on the reference, not "next without for" -- only a
                ; statement terminator is a variable-less NEXT. This one test serves
                ; both entries, and the parked sentinel decides what a terminator
                ; means: `NEXT` takes the top frame, `NEXT B,` matches nothing.
                ; `NEXT B,1` lands on the same ERR 2 as `NEXT 1` (both references), which is why this
                ; is a shared test and not a guard in nx_comma.
                or      a
                jr      z,nx_find
                cp      COLON
                jp      nz,stmt_error
                                            ; falls through to nx_find
nx_find:
                push    hl                  ; save the post-NEXT cursor
                ld      hl,(CSP)            ; the NEWEST frame -- the run's top
                jr      nx_bound
nx_miss:
                pop     hl                  ; the frame just rejected
                ld      de,FOR_FRAME
                add     hl,de               ; close it: on to the next-older frame
                ld      (CSP),hl            ; (a named NEXT closes inner frames as
                                            ;  it walks)
nx_bound:
                ; One frame-stack bound test (docs/spec-basic-nxlist.md §4.3), entered from nx_find ("is the
                ; stack
                ; empty?") and from nx_miss ("did the walk run out?"); both arrive
                ; with HL = FSP and both answer NEXT without FOR at zero. The
                ; subtraction that answers it also continues into the frame-base
                ; computation, so nx_scan need not reload (FSP).
                ; The run is [CSP, FSP) and HL walks it from the top. It is
                ; exhausted when HL reaches the floor, which is the base of the
                ; innermost live GOSUB frame (not the base of an array). That makes
                ; a NEXT stop at a GOSUB frame instead of matching past it:
                ; `NEXT without FOR` on both references (docs/control-stack.md §3).
                ld      de,(FSP)
                ld      a,h
                cp      d
                jr      nz,nx_scan
                ld      a,l
                cp      e
                jr      z,nx_nofor          ; reached the floor -> no frame left
nx_scan:
                ld      a,(FOR_CUR+1)       ; name0 (for_name's header: +1, not +0)
                or      a
                jr      z,nx_have           ; bare NEXT accepts the top frame
                push    hl
                ld      de,FOR_CUR
                ld      b,3                 ; name0, name1 and the TYPE:
nx_cmp:                                     ; `FOR A%` / `NEXT A` is NEXT without FOR on
                ld      a,(de)              ; both references, so the type is part of the
                cp      (hl)                ; identity and not just of the store.
                inc     hl                  ; INC touches no flag, so the CP result
                inc     de                  ; survives to the JR below.
                jr      nz,nx_miss
                djnz    nx_cmp
                pop     hl                  ; matched -- falls through to nx_have
nx_have:
                push    hl                  ; save the frame base (for pop / keep)
                ; An int16 limit and step (the fast path's condition, read in the
                ; frame itself) copy only the 15 bytes nx_fast and nx_again read --
                ; [name0 name1 type][limit type+2][step type+2][line][body] -- not
                ; all 25. A bail to the general path re-copies the whole frame.
                push    hl
                ld      de,3
                add     hl,de
                ld      a,(hl)              ; the limit's type
                ld      e,9
                add     hl,de
                cp      (hl)                ; == the step's type?
                pop     hl
                jr      nz,nx_fullcopy
                cp      2
                jr      nz,nx_fullcopy
                jp      nxi                 ; a `%` variable steps in the frame
nx_copy15:
                ld      de,FOR_CUR
                ldi
                ldi
                ldi
                ldi
                ldi
                ldi                         ; name, type, the limit's type + int16
                ldi
                ldi                         ; + the cached entry
                ld      bc,4
                add     hl,bc
                ex      de,hl
                add     hl,bc
                ex      de,hl
                ldi
                ldi
                ldi                         ; the step's type + int16
                ld      c,6
                add     hl,bc
                ex      de,hl
                add     hl,bc
                ex      de,hl
                ldi
                ldi
                ldi
                ldi                         ; FOR_LINE, FOR_BODY
                jp      nx_fast
nx_fullcopy:
                ld      de,FOR_CUR          ; work on a copy of the frame
                ld      bc,FOR_FRAME
                ldir
                ; Which path: a loop whose two slots are int16 tries nx_fast (a `%`
                ; loop has its own arm there); a float loop with exactly one int16
                ; slot (`FOR A=1 TO 9 STEP .5`) widens it for good first. A `%`
                ; loop's mixed slots (`FOR I%=1 TO 3.7`, `STEP .5`) reach nx_demote
                ; but must not be widened: they run the general path.
                ld      a,(FOR_LIM)
                cp      2
                ld      a,(FOR_STEP)        ; (ld: the flags are the limit's)
                jr      nz,nx_lnoint
                cp      2
                jp      z,nx_fast           ; both int16: the int path (`jp`: the
                                            ; NEXT re-entry's re-base)
                call    nx_demote           ; int16 limit, BCD step
                jr      nx_slow
nx_lnoint:
                cp      2
                call    z,nx_demote         ; BCD limit, int16 step
nx_slow:
                ; `var := var + step`, then `var : limit`, both through the
                ; evaluator's own operators and its LHS-frame protocol
                ; (push_lhs_frame with DE = the lhs, then the rhs as a factor leaves
                ; it). Each has an int16 fast path that promotes to BCD on overflow
                ; and a BCD path for anything fractional or past int16, so `STEP
                ; .25`, `FOR A=56700 TO 56702`, `FOR A=1 TO 32767 STEP 16384` (A
                ; ends at 32769) and a body that makes the variable fractional all
                ; work.
                ; Evidence: scratchpad/forfloat_probe.py.
                call    for_get             ; the variable, at its OWN type
                call    push_lhs_frame      ; (DE = an int16 variable's value)
                ld      hl,FOR_STEP
                call    slot_load           ; the step as the rhs; A = its sign byte
                ld      (FOR_SIGN),a
                call    combine_add         ; var + step
                ; as after combine_cmp below
                ; z80flow: depth 4
                call    for_set_typed       ; stored, and left in FAC/DE as stored
                call    check_expr_errors   ; a `%` loop's Overflow is ERR 6 HERE, on
                                            ; the NEXT line -- not at the body's
                                            ; first statement
                call    push_lhs_frame
                ld      hl,FOR_LIM
                call    slot_load
                call    combine_cmp         ; A = 1 <, 2 =, 4 >
                ; The two directions differ only in which verdict ends the loop (docs/spec-basic-nxlist.md
                ; §4.4).
                ; each push_lhs_frame / combine_* pair is balanced: back to nx_slow's depth,
                ; the post-NEXT cursor (nx_find) and the frame base (nx_have) pushed
                ; z80flow: depth 4
                ld      b,a
nx_cmpd:                                    ; (nx_fast joins here: B = its verdict)
                ld      a,(FOR_SIGN)
                rla                         ; CF = the step is negative
                ld      a,4                 ; step >= 0: end when value > limit
                jr      nc,nx_dir
                ld      a,1                 ; step <  0: end when value < limit
nx_dir:
                cp      b
                jr      z,nx_end
nx_again:
                pop     hl                  ; frame stays on the stack
                ld      hl,(FOR_LINE)       ; resume at the loop body
                ld      de,(CURLINE)
                ld      (CURLINE),hl
                ; C = 0 iff the line does not change (a FOR and its NEXT on one
                ; line): DIRECTF and CURLIN are already that line's, so
                ; derive_directf below is skipped.
                or      a
                sbc     hl,de
                ld      a,h
                or      l
                ld      c,a
                ; A continuing NEXT re-enters exec_stmt directly, as a statement
                ; handler does at a statement's end, instead of returning through
                ; the run loop (rp_lp's stack re-base, RESUMEFLAG, rp_exec's
                ; derive_directf / BREAKX / shadow test, `call exec`). The depth is
                ; the same -- both words this handler pushed are popped here, so
                ; `ret` would leave from exec_stmt's own entry depth. What the run
                ; loop did that must still happen: the Ctrl-STOP poll (a press, or
                ; the STOP shadow still set, takes the old road, where rp_exec
                ; breaks / releases it) and CURLIN for the line now running. No
                ; INTFLG test is needed: exec_stmt reads the latch at every
                ; statement boundary itself (es_bl -> es_latch, basic/interp.asm),
                ; and this path enters it at the body's first statement.
                ; DIRECTF is re-derived: a NEXT typed at the prompt continues a
                ; program's loop, and the body is program text.
                ; Evidence: scratchpad/pctloop_prof.out.
                inc     c
                dec     c
                call    nz,derive_directf   ; DIRECTF + CURLIN for the FOR's line
                pop     bc                  ; discard the post-NEXT cursor
                ; The stack is re-based here, as rp_lp does on every pass: that
                ; re-base reclaims a freed inner FOR / GOSUB frame, and without it
                ; every inner FOR of a nested loop made ctl_alloc relocate the stack
                ; under DI (long frame-interrupt gaps). The live block here is
                ; exactly two words: the return into the run loop (exec's caller)
                ; and, at SAVSTK, the loop's own anchor word -- checked, and
                ; anything else takes the old road.
                ; Evidence: scratchpad/nxdirect_gap_c3.out.
                ld      hl,2
                add     hl,sp
                ld      de,(SAVSTK)
                or      a
                sbc     hl,de
                jr      nz,nx_again_rs      ; not the run loop's layout: old road
                pop     de                  ; DE = the return into the run loop
                pop     bc                  ; BC = the anchor word
                ld      sp,(CSP)            ; the frontier
                push    bc
                ld      (SAVSTK),sp
                push    de
                ld      hl,(FOR_BODY)
                jp      exec_stmt
nx_again_rs:
                push    bc                  ; (the cursor slot nx_again_run pops)
nx_again_run:
                ld      hl,(FOR_BODY)
                ld      (RESUMEPTR),hl
                ld      a,1
                ld      (RESUMEFLAG),a
                pop     bc                  ; discard the post-NEXT cursor
                ret
nx_end:
                pop     hl                  ; frame base -> pop the frame
                ld      de,FOR_FRAME        ; the pool descends, so
                add     hl,de               ; freeing it means raising the frontier
                ld      (CSP),hl
                pop     hl                  ; restore the post-NEXT cursor
                ; `NEXT B,A` is `NEXT B : NEXT A`, and this is the only path that
                ; may read the comma: the loop-continues exit (nx_again) resumes at
                ; the frame's own body and never reaches the terminator, which keeps
                ; the rest of the list invisible while the inner loop runs.
                ; skip_comma also skips blanks, for `NEXT B , A`.
                call    skip_comma
                jp      z,nx_comma
                jp      exec_stmt           ; run on past NEXT
; --- nx_fast: NEXT of a loop whose limit and step are int16 ---
; (A `%` loop takes the `%` arm below, nx_fint.)
; When the limit and step are exact int16 (slot_store) and the variable's own packed
; bytes hold an exact int16, `var + step` and `var : limit` are int16 arithmetic with
; the same answers as the BCD path (an exact sum, packed canonically). This does them
; on int16s with one lookup and writes the packed sum in place. The proof is the
; variable itself (nx_pki), so no frame byte is needed and a body that writes an
; integer (`A=A+1`, `A=5`) stays on this path. A body that writes a fraction or a
; value past int16, or a sum that overflows int16, leaves through nx_fbail: the slots
; are widened for good (nx_demote) and the general path runs this NEXT from the
; start; nothing has been written yet.
; The frame is unchanged in size: an int16 slot is [2][lo][hi] + 6 unused bytes.
nx_fast:
                ld      hl,(FOR_LIM+3)      ; the entry ex_for cached
                inc     hl
                inc     hl
                ld      b,(hl)              ; B = the entry's type = its byte count
                inc     hl                  ; HL = its value field
                push    hl                  ; [value field]
                bit     1,b                 ; type 2 is a `%` loop (4 / 8
                jr      nz,nx_fint          ; have bit 1 clear)
                call    nx_pki              ; NC: DE = the variable, an exact int16
                jr      c,nx_fbail          ; (and B = 0: nx_pki counts it down)
nx_fadd:
                ld      hl,(FOR_STEP+1)
                ld      a,h
                ld      (FOR_SIGN),a        ; the step's sign byte, as slot_load gives it
                adc     hl,de               ; CF = 0 from nx_pki; P/V = int16 overflow
                jp      pe,nx_fbail         ; overflow: the BCD path promotes past 32767
                pop     de                  ; DE = the value field
                push    hl                  ; [the new value]
                bit     1,b                 ; still 2 on the `%` arm, 0 after nx_pki
                jr      nz,nx_fput
                call    nx_pack             ; written in place, the BCD path's bytes
nx_fcmp:
                pop     hl
                ld      de,(FOR_LIM+1)
                call    cmp16_bits          ; A = 1 <, 2 =, 4 > -- combine_cmp's code
                ld      b,a
                call    set_factyp2         ; as combine_cmp leaves FACTYP
                jp      nx_cmpd
nx_fbail:
                pop     hl                  ; drop [value field]
nx_fslow:
                pop     hl                  ; the frame base (nx_have's push)
                push    hl                  ; (the fast path copied only 15 bytes)
                ld      de,FOR_CUR
                ld      bc,FOR_FRAME
                ldir
                call    nx_demote           ; (a `%` loop: nx_demote returns at once)
                jp      nx_slow
; The `%` arm. A `%` loop's variable is an int16 and its two slots are int16, so
; the general path's `var + step` and its store are two-byte operations with the same
; sum (`adc hl,de` sets P/V the same for either operand order). This reads the two
; bytes, adds, and writes them back in place: one lookup and none of the operator
; plumbing. An overflow (`FOR I%=32760 TO 32767 STEP 5`) leaves through nx_fbail with
; nothing written, and the general path raises Overflow on the NEXT line as usual.
; FACTYP and the compare are nx_fast's own.
nx_fint:
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the variable
                or      a                   ; CF = 0 for the adc (var_find_typed set it)
                jr      nx_fadd
nx_fput:
                ex      de,hl               ; HL = the value field, DE = the new value
                ld      (hl),e
                inc     hl
                ld      (hl),d
                jr      nx_fcmp

; --- nxi: NEXT of a `%` loop, stepped and compared in the frame ---
; For an int16 limit and step (nx_have's test) and a type-2 variable (the entry cached
; in the frame's FOR_LIM+3..4). No 15-byte copy into FOR_CUR, no cmp16_bits. Same
; verdict as nx_fast's `%` arm: value += step (an int16 overflow falls back to the
; copy path, which raises as usual), then the end test, signed: step >= 0 ends when
; value > limit, step < 0 when value < limit, made unsigned by flipping both sign
; bits. FACTYP = 2 as combine_cmp leaves it. A continuing loop copies only FOR_LINE /
; FOR_BODY, which nx_again reads.
;   in: HL = the frame base, [frame base] on the stack (nx_have's push)
nxi:
                push    hl
                ld      de,6
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the cached entry
                ex      de,hl
                inc     hl
                inc     hl
                ld      a,(hl)              ; its type
                cp      2
                jr      nz,nxi_no           ; not `%`: the copy path (nx_fast's other arms)
nxi_take:                                   ; (a label only: tests/test_forfast.py counts it)
                inc     hl                  ; HL = its value field
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the variable
                pop     de                  ; DE = the frame base
                push    hl                  ; [value field + 1]
                ld      hl,13
                add     hl,de
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a                 ; HL = the step
                ld      a,h                 ; A = its sign byte (kept to the test)
                or      a
                adc     hl,bc               ; HL = the new value; P/V = int16 overflow
                jp      pe,nxi_ovf
                ex      (sp),hl             ; HL = value field + 1, [the new value]
                pop     bc                  ; BC = the new value
                ld      (hl),b
                dec     hl
                ld      (hl),c              ; stored
                ld      hl,4
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the limit
                ld      h,a                 ; H = the step's sign byte
                ld      a,b
                xor     $80
                ld      b,a
                ld      a,d
                xor     $80
                ld      d,a                 ; both biased: unsigned order = signed order
                bit     7,h
                jr      nz,nxi_neg
                ld      h,d
                ld      l,e
                or      a
                sbc     hl,bc               ; CF = value > limit: the loop ends
                jr      nxi_dec
nxi_neg:
                ld      h,b
                ld      l,c
                or      a
                sbc     hl,de               ; CF = value < limit: the loop ends
nxi_dec:
                ld      a,2
                ld      (FACTYP),a          ; as combine_cmp leaves it (CF kept)
                jp      c,nx_end            ; [frame base] is what nx_end pops
                pop     hl
                push    hl                  ; HL = the frame base
                ld      de,21
                add     hl,de
                ld      de,FOR_LINE
                ldi
                ldi
                ldi
                ldi                         ; FOR_LINE, FOR_BODY
                jp      nx_again
nxi_ovf:
                pop     hl                  ; drop [value field + 1]
                pop     hl
                push    hl                  ; HL = the frame base
                jp      nx_fullcopy         ; the general path raises the overflow
nxi_no:
                pop     hl                  ; HL = the frame base
                jp      nx_copy15
; --- nx_demote: widen a float loop's int16 slots for good ---
; FOR_CUR's int16 slot(s) become the packed double slot_store wrote (arga_widen +
; round_and_finalize, type 8), and both slots are written back into the frame, so
; the BCD path never widens per pass. A `%` loop is never widened: its slots stay as
; FOR left them (nx_have's mixed-slot arms and nx_fast's bail all reach a `%` loop
; here).
; In: the frame base is the word under our return address (nx_have's push).
; Clobbers A, BC, DE, HL.
nx_demote:
                ld      a,(FOR_CUR+2)
                cp      2
                ret     z                   ; a `%` loop: nothing to widen
                ld      hl,FOR_LIM
                call    nxd_slot
                ld      hl,FOR_STEP
                call    nxd_slot
                pop     bc                  ; our return address
                pop     hl                  ; HL = the frame base
                push    hl
                push    bc
                ld      de,FOR_LIM - FOR_CUR
                add     hl,de
                ex      de,hl               ; DE = the frame's limit slot
                ld      hl,FOR_LIM
                ld      bc,FOR_LINE - FOR_LIM ; both slots, 18 B
                ldir
                ret
nxd_slot:
                ld      a,(hl)
                cp      2
                ret     nz                  ; already BCD (or not a number)
                push    hl
                call    slot_load           ; FACTYP = 2, DE = the int16
                call    widen_and_finalize  ; -> a packed double, FACTYP = 8
                pop     hl
                jp      sst_go              ; [8][FAC] into the slot

; --- nx_pki: HL = a packed single/double, B = its byte count (4 / 8) ---
; -> NC and DE = its value iff it is an exact int16 in -32767..32767 (and every digit
; past the point zero, to the last byte); CF otherwise. Read straight off the packed
; bytes [sign + exponent $40 + digits][BCD pairs], with no unpack. -32768 answers CF
; (the general path handles it).
; Clobbers A, BC, DE, HL.
nx_pki:
                ld      a,(hl)
                ex      de,hl               ; DE -> the lead byte
                ld      hl,0                ; the magnitude
                dec     b                   ; B = the mantissa bytes left to check
                push    af                  ; [lead] -- its bit 7 is the sign
                or      a
                jr      z,npi_tail          ; zero: every mantissa byte must be 0
                and     $7F
                sub     $41                 ; A = digits before the point - 1
                cp      5
                jr      nc,npi_no           ; |x| < 1 or >= 100000
                ld      c,a                 ; C = digits still to take - 1
                ; one or two digits (a loop counter) are the first packed byte alone;
                ; the rest must be 0 (npi_tail).
                cp      2
                jr      nc,npi_gen
                inc     de
                dec     b
                ld      a,(de)
                dec     c
                jr      z,npi_f2
                and     $0F
                jr      nz,npi_no           ; one digit: its low nibble is 0
                ld      a,(de)
                rrca
                rrca
                rrca
                rrca
                ld      l,a                 ; HL = the digit (H = 0)
                jr      npi_tail
npi_f2:
                and     $F0
                rrca                        ; hi x 8
                ld      l,a
                rrca
                rrca                        ; hi x 2
                add     a,l
                ld      l,a                 ; hi x 10
                ld      a,(de)
                and     $0F
                add     a,l
                ld      l,a                 ; HL = hi x 10 + lo
                jr      npi_tail
npi_gen:
                cp      4
                jr      nz,npi_byte
                inc     de                  ; five digits: the first must be <= 3, so
                ld      a,(de)              ; the magnitude stays below 40000 and
                dec     de                  ; never wraps 16 bits
                cp      $40
                jr      nc,npi_no
npi_byte:
                inc     de
                dec     b
                ld      a,(de)
                rrca
                rrca
                rrca
                rrca
                call    npi_x10             ; the high digit
                dec     c
                jp      m,npi_lowz          ; that was the last: the low one must be 0
                ld      a,(de)
                call    npi_x10             ; the low digit
                dec     c
                jp      p,npi_byte
                jr      npi_tail
npi_lowz:
                ld      a,(de)
                and     $0F
                jr      nz,npi_no
npi_tail:
                inc     b
                dec     b
                jr      z,npi_end
npi_tlp:
                inc     de
                ld      a,(de)
                or      a
                jr      nz,npi_no
                djnz    npi_tlp
npi_end:
                bit     7,h
                jr      nz,npi_no           ; 32768..39999: not an int16
                ex      de,hl               ; DE = the magnitude
                pop     af
                rla                         ; CF = the sign
                call    c,neg_de
                or      a                   ; NC: exact
                ret
npi_no:
                pop     af
                scf
                ret
; HL = HL * 10 + (A & 15). Keeps BC, DE.
npi_x10:
                and     $0F
                push    de
                ld      d,h
                ld      e,l
                add     hl,hl
                add     hl,hl
                add     hl,de
                add     hl,hl
                ld      e,a
                ld      d,0
                add     hl,de
                pop     de
                ret

; --- str_alias_or_snap: str_concat_tail's operand 1 ---
; A body in the program text never moves during a statement, so the temp slot aliases
; it ([len][ptr into the text], no body) instead of snapshotting a copy. The first `+`
; then finds R is not the heap's top body and takes its realloc path: one allocation
; of len1 + len2, both copied, R repointed. The GC skips a slot whose ptr is below the
; heap (the offset-temp rule, sub/strheap.asm she_snap_slice). Anything else (a
; variable, a temp, the line buffer, a full temp stack) takes str_snapshot_arg, whose
; overflow is the raise. out as str_snapshot_arg: HL = R = STRPTR.
str_alias_or_snap:
                ld      hl,(STRPTR)
                call    desc_in_text        ; Z: the body is program text
    IF CLEARPOOL
                jp      nz,sas_var          ; a variable stays put (basic/catalias.asm)
    ELSE
                jp      nz,str_snapshot_arg
    ENDIF
                ld      de,(TEMPPT)
                ld      hl,TEMPBASE-3
                or      a
                sbc     hl,de               ; CF iff the slot would pass TEMPBASE
                jp      c,str_snapshot_arg  ; full: the snapshot raises it
                ld      hl,(STRPTR)
                ld      bc,3
                push    de                  ; [slot]
                ldir                        ; the slot = op 1's [len][ptr]
                ld      (TEMPPT),de
                pop     hl                  ; HL = the slot
                ld      (STRPTR),hl
                ret

; --- nx_pack: HL = an int16, DE -> a variable's value field -------------------
; Writes [lead][3 BCD pairs] -- what round_and_finalize / round_single_and_pack
; pack for the same exact value, single or double alike (an int16 has at most
; five digits; a double's last four bytes are already 0, nx_pki said so).
; Clobbers A, BC, DE, HL.
nx_pack:
                ld      a,h
                or      l
                jp      z,npk_zero
                push    de                  ; [dest]
                ld      a,h
                and     $80
                push    af                  ; [sign]
                jr      z,npk_pos
                ex      de,hl
                call    neg_de_hl           ; HL = |value| (32768 stays 32768)
npk_pos:
                ; under 100 (a loop counter) is one pair: tens by subtracting 10, then
                ; [$41|$42][pair][0][0].
                ld      a,h
                or      a
                jr      nz,npk_big
                ld      a,l
                cp      100
                jr      nc,npk_big
                ld      c,h                 ; C = tens (H = 0)
npk_t:
                cp      10
                jr      c,npk_t1
                sub     10
                inc     c
                jr      npk_t
npk_t1:
                ld      b,a                 ; B = ones
                ld      e,$41
                ld      a,c
                or      a
                jr      z,npk_one
                inc     e                   ; two digits: $42
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                or      b                   ; A = tens | ones
                jr      npk_small
npk_one:
                ld      a,b
                add     a,a
                add     a,a
                add     a,a
                add     a,a                 ; A = ones | 0
npk_small:
                ld      c,a                 ; C = the first pair
                xor     a
                ld      b,a                 ; B = 0, and A = 0 for the third (npk_put)
                jr      npk_put
npk_big:
                ld      de,-10000
                call    npk_sub
                ld      c,a                 ; C = d4
                ld      de,-1000
                call    npk_sub
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                ld      b,a
                ld      de,-100
                call    npk_sub
                or      b
                ld      b,a                 ; B = d3 d2
                ld      de,-10
                call    npk_sub
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                or      l                   ; A = d1 d0
                ld      e,$46               ; $40 + six nibbles: 0 d4 d3 d2 d1 d0
npk_byte:
                inc     c
                dec     c
                jr      nz,npk_nib
                ld      c,b                 ; a zero byte in front: shift by a byte
                ld      b,a
                xor     a
                dec     e
                dec     e
                jr      npk_byte
npk_nib:
                ld      d,a
                ld      a,c
                cp      $10
                ld      a,d
                jr      nc,npk_put          ; the leading digit is in the high nibble
                ld      d,4                 ; else shift by a nibble
npk_shl:
                add     a,a
                rl      b
                rl      c
                dec     d
                jr      nz,npk_shl
                dec     e
npk_put:
                ld      d,a                 ; D = the third pair
                pop     af                  ; A = the sign
                or      e                   ; the lead byte
                pop     hl                  ; HL = dest
                ld      (hl),a
                inc     hl
                ld      (hl),c
                inc     hl
                ld      (hl),b
                inc     hl
                ld      (hl),d
                ret
npk_zero:
                ex      de,hl               ; A = 0: the canonical zero, all four bytes
                ld      b,4
npkz_lp:
                ld      (hl),a
                inc     hl
                djnz    npkz_lp
                ret
; A = how many times -DE fits in HL (one decimal digit); HL reduced. Keeps BC.
npk_sub:
                ld      a,-1
npks_lp:
                inc     a
                add     hl,de
                jr      c,npks_lp
                sbc     hl,de               ; CF = 0 here: undo the last add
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
; var_str_type already returns the item mode: 1 for a string target and 0 for a
; numeric one, which is RDV_MODE's encoding, so the branch is stored once and re-read
; after the DATA read.
ex_read:
                inc     hl                  ; past the READ token
exr_lp:
                call    rl_vst              ; READ needs a variable, then
                                            ; var_str_type: A = 1 iff the name carries a '$' (or its
                ld      (RDV_MODE),a        ; DEFtbl default is a string) = the DATA-item read mode
                call    tgt_parse_req      ; BC = key, HL past the whole
                                            ; reference, (TGT_ADDR) = element address or
                                            ; 0; (VARTYPE) = the resolved type.
                                            ; A already holds the mode tgt_parse wants.
                                            ; A bad subscript aborts with the array engine's own error
                                            ; (`READ A(9)` on `DIM A(3)` is Subscript out of range,
                                            ; not Syntax error).
                push    hl                  ; [exec cursor], guarded across
                                            ; the read and the store
                push    bc                  ; [exec cursor, key]
                call    read_one_value      ; A = status; STRSCR = the item; DE = its
                                            ; first byte (tgt_store_ref's input)
                dec     a
                jr      nz,exr_bad          ; 0 -> out of data
                ld      a,(RDV_MODE)
                or      a
                jr      nz,exr_str
                call    inp_num             ; VAL's parse of the item (`1.5`, `2E3`, `&H10`, 40000)
                pop     bc                  ; the key (inp_num clobbers BC)
                jr      c,exr_nan           ; CF: not a number (only blanks may follow)
                call    inp_store           ; int16 or float -> the target (scalar or element), coerced
                jr      exr_chk             ; `99999` into A% is Overflow: the check below
exr_str:
                pop     bc                  ; the key
                call    tgt_store_ref       ; var$[key] = the DATA item's bytes
                                            ; or the resolved element (op=3 COPY_STR)
exr_chk:
                pop     hl
                ; The ex_input hazard: a scalar-chain OOM in str_set_key sets FPERR without
                ; aborting on its own, and would otherwise be cleared at the next exec_stmt. The
                ; boundary reports a live code rather than clearing it, so this check decides where
                ; the abort lands, not whether there is one (spec-basic-stmtpend.md §6.3). Both guard
                ; words are already popped, so this is the SP-clean site variant (TMISMATCH is always
                ; 0: READ never sets it). The numeric store joins here, for its Overflow.
                call    check_expr_errors
                call    skip_comma          ; more variables to fill?
                jp      nz,exec_stmt        ; READ statement done
                jr      ex_read             ; a comma: ex_read's own `inc hl` steps
                                            ; past it, then the next variable
exr_nan:                                    ; the item is not a number
                cp      5                   ; VAL's code 5: `1E99` -> Overflow (6)
                                            ; (the flags ride over the loads and stores below)
                ld      hl,(RDV_VAL)        ; leave the item unread, as the VG-8020:
                ld      (DATAPTR),hl        ; a second READ refuses it again
                ; The tenant's seek for the next item has already moved DATALINE on, so restore
                ; the item's own line, kept in RDV_LINE.
                ; Evidence: scratchpad/readerl_trace.out.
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
; is untouched. A pending numeric fault still outranks it, as in stmt_error;
; check_fperr_only returns only with FPERR already 0.
; Evidence: scratchpad/readerl_run.out.
exr_syn:
                call    check_fperr_only    ; keeps HL: the DATA line's link field ...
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
                call    find_line_bc        ; CF set + HL = line link-field
                jr      nc,ers_undef
                jr      restore_done
ers_undef:
                pop     hl                  ; balance the stack
                jp      ex_goto_undef       ; reuse "undefined line"

; --- READ/DATA value engine (read_one_value / data_seek / data_parse_int) ---
; A page-0 sub-ROM tenant (docs/spec-eviction-g7-space.md); the body is basic/readdata-body.inc. This
; resident stub
; CALSLTs the tenant, then rebuilds the (A, DE) contract from the RDV_ST/RDV_VAL
; cells, since registers cannot ride back through subrom_call.
; in:  (RDV_MODE) 0 = numeric / 1 = string (the caller sets it).
; out: A = 0 out of data / 1 item read / 2 the item is not a number;
;      DE = the value in numeric mode, STRSCR = [len][bytes] in string mode.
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
                                            ; 256..: ERR 5); DE=N, D=0 for eon_seek_nth.
                                            ; ON 0 is a valid no-branch (falls through).
                call    skip_spaces
                cp      GOTO_TOKEN
                jr      z,eon_goto
                cp      GOSUB_TOKEN
                jr      z,eon_gosub
                jp      stmt_error

eon_goto:
                inc     hl                  ; past GOTO token
                call    eon_seek_nth        ; BC = line number, HL past list; CF set if found
                jr      nc,eon_notfound
                jr      goto_take_bc        ; BC = target; arm GOTOTGT/GOTOFLAG

; eon_gosub (repack: via gosub_push, sharing gosub_stk_over)
eon_notfound:                               ; eon_seek_nth found no Nth entry.
                                            ; Z = the list legitimately ran out;
                                            ; NZ = the sought position held
                                            ; something that is not a lineno.
                                            ; The raise lives here, not in eon_seek_nth: the abort chain
                                            ; prints and returns without resetting SP, so it is only
                                            ; correct at the statement handler's own depth. From one
                                            ; `call` deeper, a `jp stmt_error` would land back inside
                                            ; eon_seek_nth's caller instead of the run loop.
                jp      nz,stmt_error       ; malformed -> ERR 2 (trappable)
                jp      exec_stmt           ; legal -> fall through
eon_gosub:
                inc     hl                  ; past GOSUB token
                call    eon_seek_nth        ; BC = line number, HL past list; CF set if found
                jr      nc,eon_notfound
                call    skip_stmt_tail      ; resume after the statement
                call    gosub_push          ; push [CURLINE][resume=HL]; BC kept; CF=full
                jp      c,gosub_stk_over    ; jp (not jr): gosub_stk_over is far back
; --- goto_take_bc: BC names the target line; find it and arm the jump ---
; Forwards to goto_resolve (basic/interp.asm): find_line_bc, the undefined-line exit,
; the GOTOTGT/GOTOFLAG arm, `ret`.
;   in:  BC = the target line number, any pushed frame already made.
;   out: GOTOTGT/GOTOFLAG armed, returns to the statement driver. Does not return
;        when the line does not exist: ex_goto_undef owns that exit.
; Shared tail of ex_gosub, eon_goto and eon_gosub: a change sited here serves all
; three verbs. Anything that should apply to only one of them belongs at that site,
; above the jump.
goto_take_bc:
                jp      goto_resolve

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

; --- eon_seek_nth: find Nth $0E entry in an ON...GOTO/GOSUB target list ------
; in:  HL = first token after the GOTO/GOSUB token, DE = N (1-based index)
; out: CF set + BC = Nth line number, HL past the full target list
;      CF clear + HL past the full target list (N=0 or N > count)
; Token stream: [$20*] $0E lo hi [, [$20*] $0E lo hi ...]
; Clobbers A, BC, DE, HL.
eon_seek_nth:
                ld      a,d
                or      e
                jr      z,esn_scan          ; N=0: scan past list, return CF clear
; Phase 1: count down to the Nth entry.
esn_p1:
                call    skip_spaces
                call    is_lref             ; $0E / $0D expected
                jr      nz,esn_notlineno    ; esn_notlineno tells a list that ended
                                            ; before position N (legal) from a malformed
                                            ; Nth entry.
                call    lref_bc             ; BC = this entry's line number, HL past it
                dec     e                   ; D = 0 (get_byte_arg): E alone counts
                jr      z,esn_found         ; E == 0 -> this was the Nth entry
                ; still counting: expect a comma before the next entry
                call    skip_comma
                jr      nz,esn_nocf         ; no comma -> list shorter than N
                inc     hl                  ; past comma
                jr      esn_p1
; Phase 2: Nth entry found (BC = line number). Scan past any remaining entries.
esn_found:
                push    bc                  ; guard the found line number
esn_p2:
                call    skip_comma
                jr      nz,esn_ok           ; no more commas -> HL past the list
                rst    $10                ; past comma
                call    is_lref
                jr      nz,esn_ok           ; malformed: stop here
                inc     hl
                inc     hl
                inc     hl                  ; skip $0E,lo,hi
                jr      esn_p2
esn_ok:
                pop     bc                  ; BC = Nth line number
                scf
                ret
; N=0: scan past the entire list and return CF clear.
esn_scan:
                call    skip_spaces
                call    is_lref
                jr      nz,esn_nocf         ; no entries at all
                inc     hl
                inc     hl
                inc     hl                  ; skip first $0E,lo,hi
esn_scan_lp:
                call    skip_comma
                jr      nz,esn_nocf         ; no more commas -> done
                rst    $10                ; past comma
                call    is_lref
                jr      nz,esn_nocf
    IF BASICINT_PINS
; The word at $7D2F is read by an MSX1 disk ROM from main ROM (STARTUP_SCREEN,
; basic/sysvars.inc). It sits inside this loop, skipped by a 1-byte `ld de,nn` whose
; operand it is: DE is dead on both of eon_seek_nth's exits (see esn_notlineno).
                ds      $7D2E - $, $00
                db      $11                 ; ld de,STARTUP_SCREEN: steps over the pinned word
                dw      STARTUP_SCREEN      ; $7D2F
    ENDIF
                inc     hl
                inc     hl
                inc     hl                  ; skip $0E,lo,hi
                jr      esn_scan_lp
; --- the Nth position, and only it (docs/spec-basic-onlist.md) ---
; `ON 1 GOTO` is a Syntax error and `ON 5 GOTO` is silent (both references), and here those are the same
; instruction, esn_p1's lineno test on its first iteration. So the target list is not
; validated as a whole: a line number is demanded only at the position about to be
; used. Syntax error iff the Nth position is reached and what is there is not a
; lineno. N=0 never looks; a list that ends before position N never looks.
; `ON 2 GOTO 40,` is ERR 2 (the consumed comma commits to position 2); `ON 5 GOTO 40,`
; is silent. esn_scan's "no entries at all" and esn_ok's two "malformed: stop here"
; jumps are likewise silent (`ON 0 GOTO`, `ON 1 GOTO 40,`, `ON 1 GOTO 40,X`).
; DE has not yet been decremented for the entry esn_p1 was about to read, so DE==1 is
; exactly "this is the one being sought". DE is dead on both exits.
esn_notlineno:
                dec     e                   ; D = 0: E alone counts
                jr      nz,esn_nocf         ; still counting -> the list ends
                                            ; before position N: legal, the caller
                                            ; falls through silently
; esn_bad is a label, not a reusable raiser: entering esn_notlineno from another
; site would `dec de` on a DE already 0, wrap to $FFFF and land on the legal exit.
; The discriminator is coupled to esn_p1's state. Anything wanting this verdict from
; another site must jump here, past the test.
esn_bad:
                or      $FF                 ; sought position, no lineno -> CF
                ret                         ; clear + NZ = malformed (eon_notfound)
esn_nocf:
                xor     a                   ; CF clear + Z = a legal not-found.
                ret                         ; the Z flag carries the verdict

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
                call    find_line_bc        ; CF set + HL = link addr if found
                jp     nc,oe_undef
                ld      (ONELIN),hl         ; ONELIN := the handler line's LINK address
                                            ; (find_line_bc's return, as raise_error's
                                            ; trap / rp_goto expect)
                jp      pop_exec            ; pop hl = cursor again (ON ERROR GOTO does
                                            ; not redirect flow -- continue the same line)
; An alias of ers_undef (byte-identical, position-independent).
oe_undef        equ     ers_undef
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
                call    savtxt_of
                ; The MODE too, derived from the CURLINE res_ctx just restored: rerr_msg does not
                ; pass rp_exec, so without this the report would carry the re-raising statement's
                ; mode and the " in <line>" suffix would be wrong (see derive_directf's header).
                ; Clobbers A only.
                call    derive_directf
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
