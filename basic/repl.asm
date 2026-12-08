; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; repl.asm -- the prompt loop, the keyboard line reader, and print_string.
;
; `repl` prints the prompt, then `read_line` reads a line from the keyboard into
; LINEBUF: it gets each key from the BIOS and passes it to the sub-ROM's key-handling
; and line-editing tenants (the screen editor), and returns when Enter, Ctrl-C or
; Ctrl-STOP ends the line. On Enter the line goes to `dispatch_line` (store a
; numbered line, RUN, NEW, or tokenise and execute a direct line), and the loop
; repeats. repl_abort handles an abandoned line. txt_mode is the prompt's
; text-screen setup.
;
; The prompt is deliberately "ZB", not the original interpreter's "Ok": zerobas
; should never be mistaken for stock MSX-BASIC.
;
; The prompt always starts on a fresh line: the reference opens a line before its
; prompt whenever the cursor is not at column 0, so `PRINT "A";` reads `A` then
; `Ok` on two rows (docs/spec-basic-missing-class.md).
;
; The newline is conditional. Emitting CRLF every time would put a blank row
; between ordinary output and the prompt, which the reference does not do; being
; at column 0 already is being on a fresh line.
;
; Clean-room: this is an original line editor using only documented BIOS entry
; points (CHGET, CHPUT). No disassembly.

repl:
                ; --- base the machine stack in the pool ---
                ; docs/spec-basic-spmerge.md §3/§9.4. SP is rebased to the pool
                ; frontier on every pass, so a deeply nested parenthesised
                ; expression has room (the references answer to depth 32).
                ;
                ; Sited here only: `repl` is entered by `jp` only (basic/interp.asm
                ; and the `jr repl` below) and never returns, so discarding the stack
                ; here discards nothing live. Every other candidate has a return
                ; address in flight (spec §3 lists them).
                ; Re-read on every pass, never cached: `CLEAR n,addr` moves `CTLTOP`
                ; and so moves `CSP`, and rereading it makes the stack follow
                ; `CLEAR`/`RUN`/`NEW` (spec §17).
                ; Frames may be live here -- a `Break` leaves the GOSUB/FOR frames
                ; standing so `CONT` can resume -- so the stack is based at the
                ; frontier, below them, not at `CTLTOP`.
                ; There is no cold-boot zero guard: on a cold boot ctl_reset has run
                ; before the first `repl` entry (CSP is already set), and every
                ; other entry is a `jp` from a running machine.
                ; --- flush a partial PRINTER line ---
                ; `LPRINT"A";` leaves a trailing CR/LF in the printer log, while
                ; `LPRINT"ABC";:PRINT LPOS(0)` reads 3, and LPOS from a separate
                ; command reads 0 (measured on the VG-8020). So the flush happens
                ; on the return to command level, not at the end of the statement,
                ; and this is the only place that is.
                ;
                ; The body is `lpt_flush` in the low region (basic/str-engine.asm);
                ; page 1 and the low region are co-mapped, so this is an in-slot call.
                ;
                ; The order against the prompt is not measured (the printer log and
                ; the screen are captured separately); flushing first is a choice.
                call    lpt_flush
                xor     a                   ; the prompt + any output go to the
                ld      (PRDEST),a          ; screen (defensive after a PRINT#)
                ld      (RL_AUTO),a         ; ...and the line editor blocks again
                ld      (USRC_KEY+1),a      ; AUTO / RENUM leave a line number in this
                                            ; cell; a stale key must never match a
                                            ; cursor
                                            ; (defensive after an AUTO session: a
                                            ; typed line that ERRORS out of one
                                            ; unwinds straight to here, so clearing
                                            ; the flag only in AUTO's own exit
                                            ; (exa_stop, basic/program.asm) would
                                            ; leave the prompt polling and a
                                            ; Ctrl-STOP there dispatching a stale
                                            ; buffer)
                ld      a,(TTYPOS)          ; BASIC's print column decides, not the
                or      a                   ; cursor: after `PRINT "X";` then
                call    nz,print_crlf       ; SCREEN 0 the VG-8020 opens a line first
                                            ; (the prompt on row 2, row 1 blank)
                call    txt_mode            ; the prompt after a graphics program is
                                            ; read in a text mode on both references
                call    curlin_direct       ; back at the prompt is direct mode,
                                            ; CURLIN = $FFFF, as the reference shows
                                            ; (body: str-engine.asm)
                ld      hl,prompt_text
                call    print_string
                call    H_READ              ; the prompt is up (the reference: every
                                            ; prompt, R then M)
repl_read:
                call    H_MAIN              ; a line is about to be read -- also
                                            ; after a stored line, which has no
                                            ; prompt (M alone)
                call    read_line           ; LINEBUF <- typed line (ASCII, 0-term)
                jr      c,repl_abort        ; CF set = aborted (Ctrl-C, Ctrl-STOP):
                                            ; discarded
                ; The prompt follows only a direct command or an error -- the
                ; protocol is at PRMWANT (basic/sysvars.inc). A = 2 here by
                ; read_line's contract (its Enter exit is RL_STAT's 1 through `rla`
                ; with CF clear; the CF exits left above) -- the protocol's "bit 1
                ; alone" is that value.
                ld      (PRMWANT),a
                call    dispatch_line       ; store / RUN / NEW / direct-execute
                ld      a,(PRMWANT)
                or      a
                jr      z,repl_read         ; a silent line: no prompt
                jr      repl

; --- repl_abort: a typed line abandoned with Ctrl-C / Ctrl-STOP ------------
; No prompt: the VG-8020 opens a fresh line and prints nothing. The newline is
; unconditional -- on an empty prompt line it still moves down one row.
; Evidence: scratchpad/stopinput_a.out.
repl_abort:
                call    print_crlf
                jr      repl_read

; --- print_string: CHPUT a 0-terminated string at (HL) --------------------
; (print_dbwin, which drains DB_WIN, lives beside pchar in print.asm.)
print_string:
                ld      a,(hl)
                or      a
                ret     z
                rst     $18                 ; screen or file (PRDEST); preserves HL
                inc     hl
                jr      print_string

; --- read_line: edit a line into LINEBUF, echoing as we go -----------------
; Returns with LINEBUF holding the typed ASCII line, 0-terminated. Handles
; Backspace ($08), DEL ($7F), and Enter ($0D); other control characters are
; ignored. (openMSX maps the Mac Backspace key to the MSX DEL key, so C-BIOS's
; CHGET delivers $7F rather than $08 -- both are treated as erase-left here.)
; HL is the write cursor; it is guarded across every BIOS call (CHGET/CHPUT
; make no register guarantees).
; Two entry points: `read_line` starts a fresh line at LINEBUF; `rl_loop` is
; entered with HL already set, which is how AUTO prepends its line number -- the
; digits are written at LINEBUF and the user's body accumulates after them, so
; the buffer dispatch_line sees is an ordinary `<number> <body>`. rl_bs's floor
; is still LINEBUF, so backspacing can erase the number itself (not measured).
;
; CF on return: clear = the line was ended with Enter; set = the poll below saw
; Ctrl-STOP.
; read_line_col1 -- PINLIN's entry: the line is read from column 1, as the
; VG-8020's PINLIN does (docs/bios/PINLIN.md R-L-PIN). Carry rides the stack to
; the column choice below: set here, clear from read_line / rl_loop.
read_line:
                ld      hl,LINEBUF
rl_loop:
                or      a                   ; not PINLIN (carry clear)
rl_entry:
                push    af                  ; [the PINLIN flag]
                ; A Ctrl-STOP still held when the read begins is the previous
                ; press -- typically the one that just broke the program. The
                ; reference reacts to a press (its interrupt queues one ^C per
                ; press), so wait for the key to be up before a press can count.
                ld      (RL_HL),hl          ; (stored first: rl_release_kil's KILBUF
                                            ; loads HL)
                call    rl_release_kil      ; and empty its ^C
                ; The line reader is the readline tenant (sub/readline.asm, page 1;
                ; docs/spec-basic-screditor.md) -- cursor keys reach CHPUT, Enter
                ; reads the logical line under the cursor out of VRAM.
                ; The wait stays here, in main, inside CHGET with interrupts live:
                ; a page-1 tenant blocking in CHGET would starve PLAY and the traps
                ; (htimi_guard skips their seam while page 1 is not main-ROM), so
                ; the tenant is handed one key per call in RL_KEY and never waits.
                ; HL rides in through RL_HL; CF (set = Ctrl-STOP / Ctrl-C) rides
                ; back through RL_STAT, since a carry cannot cross subrom_call.
                call    txt_mode            ; INPUT inside SCREEN 2 reads its line in a text mode too
                ld      a,(CSRY)
                ld      (RL_ROW0),a         ; where input begins
                pop     af                  ; PINLIN (carry): column 1 always
                ld      a,1
                jr      c,rl_col0
                ld      a,(AUTFLG)          ; with AUTFLG set the VG-8020's INLIN reads
                or      a                   ; the line from column 1, not from where
                ld      a,(CSRX)            ; input began (docs/bios/PINLIN.md
                jr      z,rl_col0           ; R-L-AUTFLG); zerobas's BASIC never sets it
                ld      a,1
rl_col0:
                ld      (RL_COL0),a
                ; The bottom row's two LINTTB entries are left as they are, as the
                ; VG-8020 does (docs/bios/PINLIN.md R-L-INSLT); the repack's scroll
                ; moves the whole table and marks its new row $AF.
                ; Evidence: scratchpad/XLIN5_run3.out.
rl_wait:
                ; The block cursor is up while the editor waits for a key and down
                ; while the tenant edits (sub/cursor.asm).
                ld      e,1
                call    rl_cursor
                ; Every line read polls Ctrl-STOP, not only AUTO's. On the VG-8020
                ; Ctrl-STOP during INPUT is `Break in <line>` and at the prompt it
                ; abandons the line; blocking in CHGET would never see the key. (The
                ; reference's keyboard interrupt also queues a ^C, which its line
                ; editor reads as the same abort; polling reaches that abort without
                ; the BIOS change.)
rl_poll:                                    ; an AUTO session may not block
                call    BREAKX              ; CF set = Ctrl-STOP is down
                jr      c,rl_break
                call    zb_chsns            ; ZF set = nothing waiting yet (CHSNS, the
                                            ; key line following SHIFT)
                jr      z,rl_poll
rl_get:
                call    zb_chget            ; the wait is here, in main, inside CHGET
                                            ; (zb_chget, islands.asm)
                push    af
                ld      e,0
                call    rl_cursor           ; cursor down before the tenant edits
                pop     af
                ld      (RL_KEY),a          ; interrupts live (PLAY, the traps), and the
                                            ; harness's injector latch (latch-check)
                                            ; sees the same wait
                ; CTRL-B/E/F/N/U go to the sub-ROM page-1 edctrl_tenant
                ; (sub/edctrl.asm). All five are below 22, so every other key --
                ; every printable one -- skips the crossing.
                cp      22
                jr      nc,rl_tenant
                ld      ix,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_EDCTRL
                call    subrom_call         ; A = 0: handled (its `or a` sets Z)
                jr      c,rl_tenant         ; no sub-ROM: the key is not handled here
                jr      z,rl_wait           ; Z = handled
rl_tenant:
                ld      a,(RL_KEY)
                call    sr_inl1             ; one key
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_READLINE)
                jp      c,subrom_absent_error
                ld      a,(RL_STAT)
                ld      hl,(RL_HL)          ; HL = the end of the text (AUTO's empty test)
                or      a
                jr      z,rl_wait           ; 0: more keys
                rla                         ; 1 -> CF clear (Enter); $FF -> CF set (break)
                ret
rl_break:                                   ; Ctrl-STOP while a line is read:
                ld      a,3                 ; INTFLG 3, as the VG-8020's interrupt
                ld      (INTFLG),a          ; leaves it (our poll can see the press first)
                call    rl_release          ; the press is consumed first
                call    KILBUF              ; and its ^C with it
                ld      e,0                 ; then the cursor comes down, CF rides through
                call    rl_cursor           ; (subrom_call returns CF clear, so
                scf                         ; set it again)
                ret
; rl_release: return once Ctrl-STOP is up, confirmed by a second read: C-BIOS's
; BREAKX selects the row and reads it with interrupts on, so an ISR in between
; reads a held key as up (on the disk target a longer ISR made one 0.2 s press
; abort two or three prompt lines). Clobbers AF.
; rl_release_kil: when Ctrl-STOP is still held as a line read begins (the press
; that just broke the program), wait it out and empty the keyboard buffer: the
; press queued ^C (cbios-repack patch 15), and the VG-8020 leaves the buffer empty
; after a break. Not held: return at once, keeping any typeahead. (Our break is
; seen in the matrix before the keyboard scan queues the ^C, so the break itself
; cannot empty it.)
; Evidence: scratchpad/stopempty_a.out, scratchpad/stopkey_run.out.
rl_release_kil:
                xor     a                   ; a press at the prompt is the prompt's
                ld      (INTFLG),a          ; -- it must not break the next RUN
                call    BREAKX              ; held? -- asked twice when the first says up:
                call    nc,BREAKX           ; one BREAKX can tear, and a missed press
                ret     nc                  ; left its ^C to wreck the next line
                call    rl_release
                jp      KILBUF              ; (loads HL: rl_loop stores RL_HL before the call)
rl_release:
                call    BREAKX
                jr      c,rl_release
                call    BREAKX
                jr      c,rl_release
                ret
; rl_cursor: E = 1 show / 0 remove the line editor's block cursor.
rl_cursor:
                call    sr_inl1
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_CURSOR)
                ret

; --- txt_mode: back to the last text mode if a graphics mode is up ------------
; Measured on both references (docs/spec-basic-screditor.md §7): the prompt after
; a graphics program and an INPUT inside one read their line in a text mode;
; staying in SCREEN 2, where C-BIOS's rows are 32 wide, garbles a wrapping line
; read back.
; The mode is the last text mode, not SCREEN 0: the VG-8020 keeps SCREEN 1 at the
; prompt, and after `SCREEN 1` then a SCREEN 2 program it comes back to SCREEN 1.
; The rule is the published TOTEXT's ($00D2): nothing in SCREEN 0/1, else the
; mode OLDSCR names -- which C-BIOS's INITXT/INIT32 maintain.
; The mode switch clears the screen, and the VG-8020 comes back with its
; function-key line, so the switch is followed by key_repaint -- only when there
; was a switch: in SCREEN 0/1 nothing is touched.
; Evidence: scratchpad/scr1prompt_probe.py.
txt_mode:
                ld      a,(SCRMOD)
                cp      2
                ret     c                   ; a text mode already: leave it alone
                call    TOTEXT
                jp      key_repaint

; The prompt text stays `ZB` (the identity marker); the layout is the
; reference's -- `Ok` sits alone on its row and the typed line starts at column 0
; of the next, so a typed line wraps at the same column as on the reference.
; prompt_text is pure data in basic/islands.asm, read only by absolute `ld`.
