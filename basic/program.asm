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
;     (do_break) and the message printer (print_in_line);
;   * GOSUB / RETURN and the FOR / NEXT frames (ex_gosub, ex_return, ex_next);
;   * READ / RESTORE, ON ... GOTO / GOSUB, and ON ERROR GOTO;
;   * the statement heads for the disk, screen and file verbs (ex_save, ex_load,
;     ex_screen, ex_open, ex_close, ...), most of which only forward to code in
;     the disk ROM, and ex_ff_stmt, the dispatch for statements that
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

; --- run_prog: execute the stored program (RUN) ------------------------------
; RUN closes the files, clears the variables and the control stacks, then runs lines from the one in HL on.
;
; Where a run is, is two cells, as in MS-BASIC (evidence/runcells_probe.out): CURLIN, the number of the line,
; $FFFF for a typed one, and the place in the text. A place is always a separator: the `:` before a
; statement, or the end byte of the line before, behind which the next line's link and number follow.
; The loop goes from line to line by the text alone, not by the links, as MS-BASIC does.
;
; There is one place where a program goes on: go_line for GOTO, GOSUB, a trap and an error handler, go_stmt
; for RETURN, NEXT, RESUME and CONT. They jump to it from whatever depth they are at: the stack is taken
; back to SAVSTK, the newest FOR or GOSUB frame, as on the references. What ends a run (END, a Break,
; an error) goes to the prompt the same way (repl, basic/repl.asm).
run_prog:
                call    ms_runc             ; HL = the end byte before the first line; (RUN <lineno> does not call H.RUNC)
                inc     hl
; go_line: HL = the line to go on with (its link field).
go_line:
                dec     hl                  ; the end byte before it
; go_stmt: HL = the place to go on at, a `:` or a line's end byte; CURLIN = the line it is in. A statement that moved
; SAVSTK ends here too (FOR, the end of a NEXT loop).
go_stmt:
                ld      sp,(SAVSTK)
; STOP, CTRL-STOP and the traps are looked at by exec_stmt, on every separator.
                jp      exec_stmt
rp_break:
                ; Consume the interrupt's CTRL-STOP latch: the VG-8020's interpreter
                ; leaves INTFLG 0 once it has handled the key, so a later ISCNTC does
                ; not break on a press BASIC already handled.
                ; Evidence: evidence/intflg_left_run.out.
                ; The keyboard buffer goes too, the press's own ^C and what was typed before it.
                ; Evidence: evidence/breakbuf_probe.out.
                xor     a
                ld      (INTFLG),a
                push    hl
                call    KILBUF
                pop     hl
                call    is_direct           ; direct mode: no trap machinery (see es_trap)
                jr      z,rp_do_break       ; -> always the classic break, a bare "Break"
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
                ; evidence/trapref_probe.py@75c35e018 stop_stopped (STOP after ON latches).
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
                ; Ctrl-STOP pressed between statements: CONT goes on at the one about to run.
                call    skipsp_test         ; past the blanks before the separator; then do_break

; --- do_break: record a CONT resume point and report "Break in <line>" -------
; in: HL = where CONT goes on, a `:` or a line's end byte; CURLIN = the line.
; Prints the break message and ends the run, from any depth.
do_break:
                ld      sp,(SAVSTK)
                call    cont_record         ; the shared record (below); a DIRECT-mode
                                            ; break records and invalidates nothing
                call    txt_mode            ; `Break in 10` on the TEXT screen (as the VG-8020),
                                            ; as ra_abort does for an error, not into the bitmap
                call    scr_plain
                call    ms_crdonz
                ld      hl,brk_msg
                ld      de,(CURLIN)
                jp      say_in_line

; --- cont_record: record a CONT resume point ---------------------------------
; in: HL = where CONT goes on, a `:` or a line's end byte; CURLIN = the line. Clobbers A, DE.
; OLDTXT and OLDLIN are the published cells for it, used as MS-BASIC uses them: OLDTXT = 0 is "Can't
; CONTINUE" (evidence/runcells_probe.out). Every run stop records: STOP and CTRL-STOP, END, an error (the
; failing statement), the program's end. A typed line records nothing and leaves an older point alone; CONT
; does not use it up. RUN, NEW, CLEAR, MAXFILES and a program edit clear it.
                                            ; (cont_record lives in basic/fat.asm in
                                            ; the shipping build)

; --- print_in_line: " in <HL>", or nothing if HL is $FFFF, a typed line; the prompt opens the new line ---
; in: HL = CURLIN (a break) or ERRLIN (an error). Clobbers A, BC, DE, HL.
print_in_line:
                ld      a,h
                and     l
                inc     a
                ret     z
pil_say:
                push    hl
                ld      hl,in_msg
                call    print_string        ; " in "
                pop     hl
                jp      ln_div_entry
print_in_hl:                                ; " in <HL>" + CRLF: RENUM's report
                call    pil_say
                jp      print_crlf

; skipsp_test -- skip spaces at (HL); A = the first non-space char, Z iff it is the terminator.
skipsp_test:
                dec     hl
                rst     $10
                or      a
                ret

; --- ex_stop: STOP statement — break and record a CONT resume point ----------
; STOP halts the program and records where to continue, so a following CONT
; resumes at the statement after STOP. The run loop records a resume point at every
; run stop (STOP, Ctrl-STOP, END, an untrapped abort, running off the end) in RUN
; mode; in DIRECT mode it records nothing and invalidates nothing
; (docs/spec-basic-cont-record.md §1). Only the position each stop hands to
; cont_record differs.
; `STOP ON|OFF|STOP` arms the STOP interrupt trap's
; tri-state (spec-traps-t1-stop-reslice.md §5.2); a bare STOP (EOL / ':' / anything
; else) still halts.
; Evidence: tests/test_msgenc.py.
ex_stop:
                jr      z,do_break          ; bare STOP -> record + "Break in <line>"
                call    tt_onoff            ; `STOP 1` is a Syntax error, not a Break (as the VG-8020)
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
; trap_state_done: HL = a trap's entry, A = its new state, DE = the cursor; the line goes on. The other trap statements end here too.
trap_state_done:
                push    de
                call    set_state
tsd_next:                                   ; [the cursor][the statement's return]: the line goes on, without H.NEWS, as on the references
                pop     hl
                pop     bc
                jp      es_typed
; --- find_line_bc: locate a stored line by number ----------------------------
; in: BC = line number. out: CF set + HL = the line's link-field address if
; found; CF clear otherwise. Clobbers A, DE, HL. A line with a higher number ends the search, as on the VG-8020.
find_line_bc:
                ld      hl,(TXTTAB)  ; the program start (a cartridge program sits at TEXT+1)
flb_lp:
                push    hl
                ld      e,(hl)              ; DE = link
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      a,d
                or      e                   ; CF clear
                jr      z,flb_no            ; $0000 -> not found
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                sbc     hl,bc
                pop     hl
                jr      c,flb_next          ; a lower number
                ret     nz                  ; a higher one: not there
                scf
                ret
flb_next:
                ex      de,hl
                jr      flb_lp
flb_no:
                pop     hl
                ret

; AUTO is a state of the prompt, AUTFLG, as on the references: a line is typed, stored or refused with an error as any other.

; --- gosub_push: a GOSUB frame, for GOSUB and for a trap -----------------------
; As on the references (docs/control-stack.md): [GOSUB token][trap entry:2][CURLIN:2][where to go on:2], 7 bytes right
; under the frame before it, on the machine stack.
;   IN:  HL = where to go on, a `:` or an end byte; CURLIN = the line; DE = the entry of the trap, 0 for GOSUB.
;   OUT: CF set = no room, nothing done. CF clear = pushed, and the stack starts anew under the frame.
;        BC kept. Clobbers A, DE, HL, IX.
gosub_push:
                push    hl
                push    de
                ld      de,GOSUB_ROOM
                call    frame_room
                pop     de
                pop     hl
                ret     c
                pop     ix                  ; the way back
                ld      sp,(SAVSTK)
                push    hl
                ld      hl,(CURLIN)
                push    hl
                push    de
                ld      a,GOSUB_TOKEN
                push    af
                inc     sp
                ld      (SAVSTK),sp         ; (CF is still clear)
                jp      (ix)
; --- ex_gosub: GOSUB <line> --------------------------------------------------
ex_gosub:                                   ; ON ... GOSUB comes here too: HL on the line
                ; The line is looked for first: a GOSUB to a line that is not there leaves no frame.
                push    hl
                call    jump_line
                ex      (sp),hl
                ; The resume point is the end of the statement, not the byte after
                ; the line number: `GOSUB 100 ZZ` is accepted on both references
                ; and the ZZ never runs.
                inc     hl
                inc     hl
                inc     hl                  ; past the operand
                pop     bc                  ; BC = the line
                call    skip_stmt_tail      ; HL -> ':' or EOL; BC kept
                ld      de,0
                call    gosub_push          ; push frame; BC kept; CF set = full
                jp      c,out_of_memory
                dec     bc                  ; the end byte before the line
                ld      h,b
                ld      l,c
                jp      exec_stmt           ; the stack is new already

; --- var_store_val: the number in hand into the value field at HL, in type A (2, 4 or 8) ---
; The number: FACTYP, with DE for an integer, else FAC. An integer target cuts toward zero, a single rounds to 6
; digits; a number whose exponent byte is 0 keeps its digit bytes (vsf_float_coerce). Overflow is raised with nothing
; written. Clobbers everything.
var_store_val:
                push    hl                  ; [value] across the coercion
                cp      2
                jr      z,vsa_int
                push    af
                call    vsf_float_coerce    ; (basic/pubent-ptrget.inc)
                pop     af                  ; A = 4 / 8: the byte count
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

; --- ex_restore: RESTORE [<line>] --------------------------------------------
; Set the DATA position to the program start, or to a given line. The optional
; line arrives as the $0E line-number reference (branch_lineno tokenises it).
ex_restore:
                jr      z,ers_bare
                cp      LINENO_TOKEN        ; not $0D: the VG-8020 raises 8 for a RESTORE pointer
                ld      bc,0                ; anything else (`RESTORE X`) is line 0, as on the references
                call    z,lref_bc           ; BC = the line
                push    hl                  ; keep the exec cursor
                call    goto_find
                jr      restore_done
ers_bare:
                push    hl
                ld      hl,(TXTTAB)          ; HL = the program start
restore_done:
                dec     hl                  ; the zero in front of the line: READ searches from there
                ld      (DATPTR),hl
                pop     hl
                ret

; ms_bload_end -- MS-BASIC's $6EF4, where a disk ROM goes on after a BLOAD in any form: A = 0, the text on the stack,
; RUNBNF and SAVENT set. File 0 is closed; `,R` calls the loaded code; the rest of the line runs.
ms_bload_end:
                call    ms_close_a
                jp      load_handoff        ; basic/tape.asm

fat_io_eof:                                 ; EOF of the disk file whose block is at HL (basic/mschan-len.inc)
                ld      a,4
                jp      din_len
                include "basic/filestmt.asm"
                include "basic/tokenise.asm"

                include "basic/auto.asm"

; ===========================================================================
; INTERVAL (docs/spec-traps-t5-interval.md).
;
; INTERVAL is not a keyword. It is a reserved-word compound: `INT` + the literal bytes
; "ER" + `VAL`, i.e. FF 85 45 52 FF 94 (the same shape as MAXFILES = MAX+FILES in
; kwtable.inc; byte-identical to the VG-8020's crunch). The crunch finds INT first and the statement layer
; matches the
; resulting byte sequence, so both entry points need more than a `cp`.

; --- iv_match: is this INTERVAL? --------------------------------------------
;   IN:  A = the byte behind the $FF prefix, HL behind that.
;   OUT: Z: yes, HL is past it and past blanks, A = the byte there. NZ: no, HL as it was.
; `INT` with an `E` behind it can be nothing else, so anything wrong after that is a Syntax error.
iv_match:
                cp      INT_TOKEN
                ret     nz
                ld      a,(hl)
                cp      'E'
                ret     nz
                rst     $08
                db      'E'
                rst     $08
                db      'R'
                rst     $08
                db      PEEK_PREFIX
                rst     $08
                db      VAL_TOKEN
                cp      a
                ret

; --- the event-trap statements, in main's low region --------------------------
; INTERVAL ON|OFF|STOP, STRIG(n) ON|OFF|STOP and KEY(n) ON|OFF|STOP live in basic/trapstmt.asm. The trap
; machinery (check_traps, set_state, the ISR side) is elsewhere.
; --- ex_motor: MOTOR | MOTOR ON | MOTOR OFF ---------------------------------
; Exactly three forms; everything else is a Syntax error (measured, spec §3.5):
; MOTOR 1, MOTOR 0, MOTOR "ON", MOTOR A, MOTOR ON,OFF, MOTOR ON, -- and, unlike
; every other ON/OFF statement, MOTOR STOP. So tt_onoff returns which
; sub-keyword it saw, and the 2-way policy is this caller's single `cp ZTS_STOP`.
;
; The body is the BIOS STMOTR ($00F3) with the MSX convention: A=0 stop, A=$FF
; toggle, otherwise start. ZTS_OFF/ZTS_ON are 0/1 (sysvars.inc), so tt_onoff's
; answer is the STMOTR argument as it stands.
ex_motor:
                ld      a,$FF               ; STMOTR: toggle
                jr      z,mot_go            ; MOTOR alone
                ld      a,(hl)
                call    tt_onoff            ; `MOTOR 1` and `MOTOR A` are Syntax errors
                cp      ZTS_STOP
                jp      z,err_syntax       ; so is MOTOR STOP; SPRITE, KEY and STRIG take it
                ex      de,hl
mot_go:
                push    hl                  ; guard the cursor across the BIOS call
                call    STMOTR
                pop     hl
                ret                         ; continue the line (a bare `ret` would swallow
                                            ; the rest of it)

                include "basic/line.asm"

; MS-BASIC's two boot locations an MSX1 disk ROM's H.RUNC handler uses (docs/archive/disk/disk-basic-hooks.md):
; the word at $7D2F, the start-up screen's routine (STARTUP_SCREEN, basic/sysvars.inc), and $7D31, the version line.
ext_eof2:                                   ; its next byte is read and given back, whatever the file was opened for
                call    cas_get
                call    nc,cas_hold
                sbc     a,a
                ld      d,a
                ld      e,a
                jp      zf_int              ; DAC = 0 or -1
                ds      $7D2F - $, $00
    IF DEFINED MSX2_BASIC
                dw      startup_screen      ; $7D2F
    ELSE
                dw      STARTUP_SCREEN      ; $7D2F
    ENDIF
                jp      init_ceil           ; $7D31 (basic/interp.asm)
; (err_syntax, the trappable ERR 2 of the trap statements, is an alias of err_syntax
; in basic/aliases-early.inc: its users sit above this file, and pasmo 0.5.3 reads such
; an alias as 0 there.)



