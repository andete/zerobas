; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; input.asm -- console INPUT / LINE INPUT, plus a few unrelated routines that live in
; this region: isc_slow, stop_pause and inp_break (the ISCNTC / CKCNTC slow path: a
; CTRL-STOP break, or the STOP pause), fat_io_eof / fat_io_seqbyte / din_call (the
; byte-source crossing into the disk ROM, also used by LOF / LOC), ary_new and ary_size
; (making an array), and mul16x16_32.
; The rest of this header describes the INPUT driver.
;
; The keyboard forms `INPUT ["prompt"{;|,}] var[,var...]` and
; `LINE INPUT ["prompt";] A$`. The FILE forms (`INPUT #n`, `LINE INPUT #n`) live in
; basic/files.asm, which reaches `input_console` from `input_common` through a gated
; `jp nz,input_console`. Spec: docs/spec-basic-input.md.
;
; Mostly composition of existing routines:
;   read_line (repl.asm)              keyboard -> LINEBUF, 0-terminated ASCII
;   read_into_strscr + ARL_GETBYTE    field/line splitter -> STRSCR (files.asm);
;     + FCH_RDMODE                      re-pointed here at `linebuf_getbyte`
;   tgt_parse / tgt_store_num /       lvalue TARGET parse + store (vars.asm),
;     tgt_store_str / var_str_type      shared with ex_read
;                                       (docs/spec-basic-arylv.md)
; New here: `linebuf_getbyte` (the LINEBUF byte source), the prompt/var-list driver,
; the strict numeric-field reader `inp_num` (integer, single or double), and the
; re-prompt loop (?Redo from start / ?Extra ignored).
;
; FCH_RDMODE distinguishes the two entries (set by files.asm before the hook):
;   0 = INPUT       -> "? " prompt, comma-separated field list, per-var parse
;   1 = LINE INPUT  -> no "? ", the whole line into one string var
;
; Clean-room: original code. INPUT *semantics* (the `;`/`,` prompt separators, the
; re-prompt on a bad/short line) are from the public
; MSX-BASIC language reference. No disassembly.

; --- input_console: the console INPUT / LINE INPUT driver -------------------
; in: HL -> first token after INPUT (a '"' prompt or the first variable);
;     FCH_RDMODE = 0 (INPUT) / 1 (LINE INPUT).
input_console:
                xor     a
                ld      (PRDEST),a          ; INPUT is a console statement -> screen
                ; --- optional prompt literal + separator ---
                call    skip_spaces
                cp      '"'
                jr      nz,inpc_noprompt
                inc     hl                  ; past the opening quote
                ; The separator is checked BEFORE the prompt is shown: a `,` after the
                ; literal is a Syntax error (INPUT and LINE INPUT alike), with nothing
                ; printed first.
                ; Evidence: evidence/inputcomma_measure.out.
                push    hl                  ; the literal's first char
inpc_pscan:
                ld      a,(hl)
                or      a
                jp      z,stmt_error        ; unterminated prompt literal
                inc     hl
                cp      '"'
                jr      nz,inpc_pscan
                call    skip_spaces
                cp      ';'
                jp      nz,stmt_error       ; a prompt must be followed by ';'
                inc     hl                  ; past the ';'
                ex      (sp),hl             ; HL = the literal, [past the ';']
inpc_plit:
                ld      a,(hl)
                inc     hl
                cp      '"'
                jr      z,inpc_pdone
                call    CHPUT               ; echo the prompt char to the screen
                jr      inpc_plit
inpc_pdone:
                pop     hl                  ; past the ';' -- then exactly the no-prompt path
inpc_noprompt:
                ; HL -> the first variable. LINE INPUT adds nothing; INPUT adds "? "
                ; (with or without a prompt) and reads a variable list.
                ld      a,(FCH_RDMODE)
                or      a
                jr      nz,inpc_line        ; LINE INPUT -> whole line into one $-var
                call    inpc_print_q        ; INPUT: "? "
                ; --- INPUT: comma-separated variable list ---
                push    hl                  ; [stack: varstart] -- survives every ?Redo
inpc_reread:
                call    inp_readline        ; LINEBUF+1 <- typed line; cursor + source set
                pop     hl                  ; HL = varstart
                push    hl                  ; keep it for a possible ?Redo re-read
inpc_vloop:
                call    skip_spaces
                call    is_letter
                jp      nc,inpc_synpop      ; not a variable -> syntax error
                call    var_str_type        ; A = 1 if the name carries a '$'
                or      a
                jr      nz,inpc_vstr
                ; --- numeric variable ---
                call    tgt_parse      ; BC = key, HL past the reference, (TGT_ADDR) =
                                            ; element address or 0, (VARTYPE) = resolved
                                            ; type; A already holds the mode (0). A bad
                                            ; subscript raises the array engine's error;
                                            ; [varstart] left on the stack is fine, the
                                            ; error path reloads SP from SAVSTK.
                push    hl                  ; [stack: varstart, textcur]
                push    bc                  ; [stack: varstart, textcur, key]
                call    read_into_strscr    ; STRSCR <- the next field (mode 0)
                call    inp_num             ; STRSCR -> a number; CF = ?Redo
                jr      c,inpc_redo3        ; bad numeric field -> ?Redo
                pop     bc                  ; key; textcur stays guarded across the store
                call    inp_store           ; var[key] := the number (or the resolved
                                            ; element), coerced either way
                pop     hl
                jr      inpc_after
inpc_vstr:
                ; --- string variable ---
                call    tgt_parse      ; as the numeric arm; A already holds the mode (1)
                push    hl                  ; guard textcur across the read AND the store
                push    bc
                call    read_into_strscr    ; STRSCR <- the next field (mode 0)
                pop     bc
                call    tgt_store_str       ; var$[key] = the field bytes, or the resolved
                                            ; element (op=3 COPY_STR)
                pop     hl
inpc_after:
                call    skip_comma
                jr      z,inpc_morevars
                ; end of the variable list: any leftover input -> ?Extra ignored.
                push    hl                  ; guard textcur across inpc_more_input
                call    inpc_more_input     ; ZF=1 iff LINEBUF still has an unread field
                ld      hl,msg_extra        ; (ld touches no flag)
                call    z,print_msg         ; "?Extra ignored" -- warn, keep what matched
                pop     hl                  ; textcur
                pop     bc                  ; drop varstart
                jp      exec_stmt
inpc_morevars:
                inc     hl                  ; past the ',' in the program text
                push    hl                  ; guard textcur across inpc_more_input
                call    inpc_more_input     ; ZF=1 iff a field is available for the next var
                pop     hl
                jr      z,inpc_vloop        ; more input -> read the next variable
                ; The list wants another variable but the line ran out: `?? ` and the
                ; rest, not a ?Redo. Both bodies are in main page 1 (basic/files.asm,
                ; inpc_cont / inpc_redo_p1); this low region has no room for them.
                jp      inpc_cont
inpc_redo3:
                pop     bc                  ; drop key
                pop     hl                  ; drop textcur
                jp      inpc_redo_p1        ; ?Redo, then the WHOLE statement again
; An alias across the low <-> page-1 boundary: byte-identical to ex_let_err and
; position-independent (tools/dupspan_indep.py).
; (inpc_synpop = ex_let_err: its equ is in basic/aliases-early.inc)

; --- LINE INPUT: the whole typed line into one string variable -------------
; Evidence: evidence/crossreg_probe.py.
inpc_line:
                call    req_letter          ; an INPUT target must be a name
                call    str_target_parse    ; string-var target: type-check, parse, raise;
                                            ; BC = key, HL past the reference, (TGT_ADDR) =
                                            ; element address or 0; A already holds the
                                            ; mode (1). LINE INPUT re-parses its own target
                                            ; rather than sharing the list driver above;
                                            ; [varstart] is pushed only on the INPUT path,
                                            ; after the branch to here.
                push    hl                  ; guard the text cursor across the read
                push    bc                  ; save the key
                call    inp_readline        ; LINEBUF+1 <- typed line; cursor + source set
                call    read_into_strscr    ; STRSCR <- the whole line (mode 1)
                pop     bc                  ; key
                call    tgt_store_str       ; var$[key] = the line, or the resolved element
                                            ; (op=3 COPY_STR)
                pop     hl                  ; text cursor after the variable
                jp      exec_stmt

; --- inpc_print_q: emit the "? " input prompt to the screen ----------------
inpc_print_q:
                ld      a,'?'
                call    CHPUT
                ld      a,' '
                jp      CHPUT

; --- inp_readline: read the console answer ONE BYTE UP in LINEBUF ----------
; STRSCR is the same buffer the answer is typed into. read_line fills
; LINEBUF..LINEBUF+255 (255 chars and the 0); the LDDR moves it to LINEBUF+1.. (the
; buffer is 258 B, so LINEBUF+256 is still inside it). That leaves byte 0 for the
; splitter's [len] / quote-state byte and puts every byte the splitter keeps at or
; behind the one it just read, so the field is parsed in place. (With the line at
; offset 0 the writer would overtake the reader by one byte on the first character,
; and the [len] byte is written before anything is read.)
inp_readline:
                call    read_line           ; LINEBUF <- typed line (clobbers HL,A,B)
                jr      c,inp_break         ; Ctrl-C / Ctrl-STOP
                ld      hl,LINEBUF+255
                ld      de,LINEBUF+256
                ld      bc,256
                lddr                        ; -> LINEBUF+1 .. LINEBUF+256
                ld      hl,LINEBUF+1
                ld      (INP_CURSOR),hl     ; the read cursor (16-bit)
                ld      de,linebuf_getbyte
                ld      (ARL_GETBYTE),de    ; the field splitter reads from LINEBUF
                ret

; --- inp_break: Ctrl-C or Ctrl-STOP while INPUT waits ------------------------
; Answers `Break in <line>` as the VG-8020 does, and CONT asks the question again.
; The break is taken at the INPUT statement's own start (SAVTXT), and from any depth
; the way the error funnel leaves: SP back to the run loop's anchor (SAVSTK, set in
; program and direct mode), do_break's record and message, then the anchor's `ret`.
; isc_slow -- ISCNTC / CKCNTC with INTFLG != 0 (the page-0 front is iscntc,
; basic/biosfnk.asm). 3 -> the break, through inp_break below (`Break in <line>` with
; SAVTXT, as the VG-8020 does at the USR line). 4 -> STOP's pause: first wait for the
; key UP (NEWKEY row 7, STOP = bit 4; INTFLG re-latches every frame it is down, and
; the VG-8020 does not return from one long press), then INTFLG is cleared and
; waited on: STOP again -> return A = 4 with INTFLG 0, CTRL-STOP -> the break. Any
; other value is returned as read. Interrupts are left ENABLED: the wait needs the
; keyboard interrupt.
; Evidence: evidence/stopinput_a.out.
isc_slow:
                cp      3
                jr      z,isc_brk
                cp      4
                ret     nz
                call    stop_pause          ; A = 4 (resumed, INTFLG 0) or 3 (CTRL-STOP)
                cp      3
                ret     nz                  ; A = 4
                jr      isc_brk
; stop_pause -- STOP's pause, shared by ISCNTC (above) and the run loop (rp_exec):
; INTFLG cleared, then waited on. The pause ends on the NEXT latch, a press OR the
; keyboard's auto-repeat with the key still down; the release is not one (measured
; on the VG-8020: it resumes 36 frames into a held STOP; the interrupt here latches
; the first repeat 36 frames after the press and then every 3).
; Out: A = 4 -> resumed by STOP, INTFLG 0; A = 3 -> CTRL-STOP, INTFLG left 3 for the
; caller's break. Interrupts left ENABLED (the wait needs the keyboard interrupt).
; Evidence: evidence/framelog_key.out.
stop_pause:
                ei
                xor     a
                ld      (INTFLG),a
sp_dn:
                halt
                ld      a,(INTFLG)
                or      a
                jr      z,sp_dn
                cp      3
                ret     z                   ; CTRL-STOP: the caller breaks
                xor     a
                ld      (INTFLG),a
                ld      a,4
                ret
isc_brk:
                xor     a
                ld      (INTFLG),a          ; consumed, as the VG-8020's interpreter does
inp_break:
                ld      sp,(SAVSTK)
                call    stmt_start          ; CONT re-runs this INPUT
                call    do_break            ; record, `Break in <line>`, ENDFLAG
                ret

; --- inpc_more_input: is there another field to read from LINEBUF? ----------
; The only delimiters in LINEBUF are ',' and the 0 terminator (read_line stores
; no CR). `linebuf_getbyte` consumes a ',' and advances the cursor past it, but
; leaves the cursor ON the 0 at end-of-line. So a field was comma-terminated (=>
; more input follows) iff the byte just before the cursor is a ',' -- and nothing
; consumed at all (cursor == LINEBUF+1) means an empty line.
; out: ZF = 1 iff more input remains (the last field ended on a ','). Clobbers A,HL.
; The cursor is a 16-bit pointer and the buffer crosses a 256-byte boundary; "at the
; start" is its low byte equal to LINEBUF+1's (unique within the buffer's 255 B).
inpc_more_input:
                ld      hl,(INP_CURSOR)
                ld      a,l
                cp      low (LINEBUF+1)     ; the line starts one byte up
                jr      z,inpc_nomore       ; at the start -> nothing consumed -> no more
                dec     hl
                ld      a,(hl)
                cp      ','                 ; ZF = 1 iff the last delimiter was ','
                ret
inpc_nomore:
                or      1                   ; A nonzero -> ZF = 0 (no more input)
                ret

; --- arl_set_src: point ARL_GETBYTE at the right FILE byte source ----------
; Shared by INPUT#/LINE INPUT# (input_common, basic/files.asm) and INPUT$(n,#f)
; (str_eval_inputd, basic/strvar.asm), which both choose between the disk source and
; the tape source before reading.
;   in:  A = the channel's FCH_MODES value (1 = disk open FOR INPUT,
;        CAS_IN_MODE = OPEN"CAS:" FOR INPUT). A SURVIVES (`cp` does not write it).
;   out: ARL_GETBYTE set. CLOBBERS HL -- input_common holds the BASIC text cursor
;        there and guards it; INPUT$ has already pushed its own.
arl_set_src:
                ld      hl,fat_io_seqbyte   ; the text rules
                cp      CAS_IN_MODE
                jr      nz,ass_store
                ld      hl,cas_in_getbyte
ass_store:
                ld      (ARL_GETBYTE),hl
                ret

    IF !BASICINT_PINS
; Without the pins the input hooks' code sits here; with them, in field.asm's pads.
                include "basic/mschan-in.inc"
                include "basic/mschan-len.inc"
    ENDIF
    IF BASICINT_PINS
; Placed here to fill the pad ahead of the $3297 pin: a self-contained wrapper
; entered only by `call`; basic/float-arith.asm has the other copy in its ELSE arm.
; Evidence: tools/pin_plan.py.
eval_addr:
                call    eval
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret
    ENDIF

; --- linebuf_getbyte: ARL_GETBYTE source for the console line --------------
; The byte-source vector read_into_strscr calls (via arl_getbyte) while parsing a
; console INPUT line. Returns the next LINEBUF byte and advances INP_CURSOR; the 0
; terminator reports EOF (CF set) WITHOUT advancing, the same end contract
; fat_io_getbyte / cas_in_getbyte present for the file sources. The cursor is a
; 16-bit pointer (the buffer crosses a page).
; out: A = byte, CF clear on success; CF set at end-of-line. Clobbers A (HL preserved).
linebuf_getbyte:
                push    hl
                ld      hl,(INP_CURSOR)
                ld      a,(hl)
                or      a
                jr      z,lgb_eof           ; 0 terminator -> EOF, leave the cursor on it
                inc     hl
                ld      (INP_CURSOR),hl     ; advance the cursor past this byte
                pop     hl
                or      a                   ; CF clear -> success
                ret
lgb_eof:
                pop     hl
                scf
                ret

; --- inp_num: the STRSCR field -> a NUMBER, strictly ---
; Runs VAL's parse (sub-ROM op 10, over tk_float) on STRSCR's field; SH_SRC says
; where the number ended. Only blanks may follow it (measured on the VG-8020): `1-2`
; and `&H1G` are ?Redo, while an empty field, `+`, `-` and `.` are 0 and `1 2` is 12.
; out: CF clear = a number: SH_LEN = 0 and DE = the int16, or SH_LEN = FACTYP
;      (4/8) with the value in FAC. CF set = ?Redo. Clobbers A,BC,DE,HL,IX.
; Evidence: evidence/inpnum_run.out, evidence/inpnum_run2.out.
inp_num:
                ld      a,SHOP_VALSCR
inp_num_op:                                 ; A = the op: READ's own finds the field itself
                call    sh_go               ; A = ERR, HL = the end, DE = the int,
                scf                         ; C = the type (0 = the int; 4/8 = FAC)
                ret     nz                  ; a refused literal (`&`, `1E99`) -> ?Redo,
                                            ; A = VAL's code (READ's exr_nan reads it)
                push    de                  ; [the int]
                ld      de,(TKVALEND)       ; one past the field's last byte
inm_lp:
                push    hl
                or      a
                sbc     hl,de
                pop     hl
                jr      z,inm_ok            ; only blanks followed (Z, CF clear)
                ld      a,(hl)
                inc     hl
                cp      ' '
                jr      z,inm_lp
                cp      9                   ; a TAB or an LF is a blank too
                jr      z,inm_lp
                cp      10
                jr      z,inm_lp
                pop     de                  ; drop [the int]
                xor     a                   ; A = 0: not one of VAL's codes
                scf                         ; anything else after the number
                ret
inm_ok:
                pop     de                  ; DE = the int16
                ld      a,c                 ; A = the type, for inp_store (NC kept)
                ret

; inp_val: VAL's parse over the STRSCR field (sub op 10). Shared by console
; INPUT (inp_num, strict) and INPUT # (inp_numitem, lenient: the CF-3300 reads
; `12X` in a file as 12).
inp_val:
                ld      a,SHOP_VALSCR
                jp      sh_go

;   inp_numitem: INPUT #'s NUMERIC target. Reached by `jp` from files.asm's
; inp_readvar with HL on the variable name and FCH_RDMODE as INPUT # or LINE INPUT #
; set it. The item is read by read_into_strscr's numeric mode (a blank ends it),
; parsed LENIENTLY (`12X` in a file reads 12 on the CF-3300 -- the console's
; strictness is not the file's), stored as LET stores, and the statement goes on at
; inp_tail exactly as a string item does.
inp_numitem:
                ld      a,(FCH_RDMODE)
                or      a
                jp      nz,inp_str          ; LINE INPUT #: a string target only --
                                            ; str_target_parse raises its mismatch
                call    tgt_parse       ; A = 0 (numeric): BC = key, HL past it
                push    hl                  ; the text cursor
                push    bc                  ; the key
                call    ni_numitem          ; STRSCR <- the item; CF = the end (any device)
                call    c,seq_end           ; a failed read / nothing read / the item
inu_got:
                call    inp_val             ; lenient: ERR is not a refusal here
                ld      a,c                 ; A = the type, across the key's pop
                pop     bc
                call    inp_store
                pop     hl
                jp      inp_tail

; A numeric INPUT # item is ni_numitem (basic/vars.asm) for every device, with the
; peek done per device (files.asm ni_peek); a blank ends a number on tape too, as on
; the VG-8020.
; inp_strread: one STRING INPUT # field -> STRSCR; CF = the end of the file. A field
; is ni_stritem (basic/files.asm) for every device.
; Evidence: evidence/AE_casnum.out.
inp_strread:
                ld      a,(FCH_RDMODE)
                or      a
                jp      nz,read_into_strscr ; LINE INPUT #: a whole line
                jp      ni_stritem          ; a field: one parser, every device

; inp_store: the parsed number -> the resolved target (console INPUT and INPUT #).
; in: BC = key, (TGT_ADDR) per tgt_parse, A (the type) / DE / FAC as inp_num leaves them.
inp_store:                                  ; A = the type (inp_num / inu_got)
                or      a
                jp      z,tgt_store_num     ; an int16 in DE
                jp      tgt_store_fac       ; a float in FAC, FACTYP already its type

msg_extra:      db      "?Extra ignored",0

; ary_new: ary_apply's array does not exist (basic/files.asm). Its size first, in 16 bits or Subscript
; out of range; then the room; then the header. DIM is done; any other use goes on to the element.
ary_new:
                push    bc                  ; [the name]
                ld      ix,2
                add     ix,sp               ; IX = the last subscript
                push    ix
                ld      a,(ARY_NIDX)
                ld      b,a
                ld      a,(ARY_TYPE)
                ld      l,a
                ld      h,0
aryn_mul:
                call    ary_size
                call    mul16x16_32
                ld      a,d
                or      e
                jp      nz,ary_oor
                djnz    aryn_mul
                ld      a,(ARY_NIDX)
                add     a,a
                add     a,6                 ; the header
                ld      c,a                 ; (B = 0)
                add     hl,bc
                jp      c,out_of_memory
                ld      b,h
                ld      c,l
                ld      hl,(STREND)
                call    var_room
                pop     ix
                ex      (sp),hl             ; [the array]
                push    bc
                ld      b,h
                ld      c,l                 ; BC = the name
                pop     de                  ; DE = the whole length
                pop     hl
                push    hl
                call    var_head
                inc     hl
                inc     hl
                inc     hl
                ex      de,hl
                ld      bc,-5
                add     hl,bc
                ex      de,hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                ld      a,(ARY_NIDX)
                ld      (hl),a
                ld      b,a
aryn_dim:
                call    ary_size
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
                djnz    aryn_dim
                pop     hl
                ld      a,(ARY_OP)
                or      a
                jp      z,ary_elem
                ld      a,(ARY_NIDX)        ; DIM: drop the subscripts, the name and the type
                ld      l,a
                ld      h,0
                inc     hl
                inc     hl
                add     hl,hl
                add     hl,sp
                ; the subscripts and the two words under them released
                ; z80flow: ld-sp 0
                ld      sp,hl
                jp      ary_done

; ary_size: IX = a subscript on the stack -> DE = the size to make that dimension, IX on the next one.
ary_size:
                ld      de,11
                ld      a,(ARY_OP)
                or      a
                ret     z
                ld      e,(ix+0)
                ld      d,(ix+1)
                inc     de
                inc     ix
                inc     ix
                ret

    IF BASICINT_PINS
                ds      $6627 - $, $00
ms_strini_ent:                              ; $6627: STRINI
                jp      ms_strini
    ENDIF

; --- pop_lhs_and_probe: shared preamble for combine_add/sub/mul/cmp -------
; (below): pops the lhs frame push_lhs_frame wrote (basic/float-arith.asm): its
; [FACTYP] into LHS_FACTYP, then -- by that type, as push_lhs_frame sized it --
; the lhs DE into FP_LHSVAL (2), FAC+0..3 into LHS_FAC (< 5: a single), or
; FAC+0..7 (> 5: a double).
; TWO return addresses sit on top of that frame when this runs: this routine's own
; and its direct caller's (combine_* is reached by a plain "call" after
; push_lhs_frame ran). Ours is stashed in RAM (PLF_RA; DE and BC must stay live) and
; the caller's is CARRIED down the frame in HL: each `ex (sp),hl` takes one frame
; word out and leaves the return address in its slot, so it ends in the frame's last
; slot, where combine_* expects its own return address. Then jump to PLF_RA (a
; "jp (hl)" is equivalent to a "ret" here but doesn't need the target on the
; stack first). LD/PUSH/JP(HL) never touch flags, so the ZF the final "cp 2" sets
; for our caller survives the restore.
; out: ZF set iff both LHS_FACTYP and the current (rhs) FACTYP are int (==2); ZF
; clear otherwise (no caller reads A after a NZ: each branches to its float path).
; Clobbers A, HL (DE, BC preserved).
; The NZ of any other pair is `cp 3`'s, which also refuses a string on the right:
; Type mismatch. A string on the left never gets a frame (cl_lhs_str, basic/expr.asm).
; takes push_lhs_frame's typed frame (4 / 6 / 10 B) off the stack
; z80flow: stack-effect var
pop_lhs_and_probe:
                pop     hl                  ; HL = our own return address
                ld      (PLF_RA),hl
                pop     hl                  ; HL = our direct caller's (combine_*'s own)
                                            ; return address, carried DOWN the frame by
                                            ; `ex (sp),hl`
                pop     af
                ld      (LHS_FACTYP),a
                cp      2
                jr      z,plap_int          ; an int16 lhs: only its DE is there
                ex      (sp),hl
                ld      (LHS_FAC+0),hl
                pop     hl
                ex      (sp),hl
                ld      (LHS_FAC+2),hl
                cp      5
                jr      c,plap_rhs          ; a single: done
                pop     hl
                ex      (sp),hl
                ld      (LHS_FAC+4),hl
                pop     hl
                ex      (sp),hl
                ld      (LHS_FAC+6),hl      ; a double
plap_rhs:
                ld      a,(FACTYP)
plap_rtyp:
                cp      3                   ; NZ, unless the rhs is a string
                jp      z,type_mismatch_set
plap_ret:
                ld      hl,(PLF_RA)         ; does not affect flags
                ; the return address went through PLF_RA: a return to RA+0
                ; z80flow: return
                jp      (hl)                ; jump to OUR return address directly (cheaper
                                            ; than push+ret); flags reach our caller intact
plap_int:
                ex      (sp),hl
                ld      (FP_LHSVAL),hl
                call    factyp_is2          ; ZF set iff the rhs is int16 too
                jr      z,plap_ret
                jr      plap_rtyp

; --- mul16x16_32: HL(multiplicand, unsigned) * DE(multiplier, unsigned) ----
; -> 32-bit unsigned product in DE:HL (high:low). Classic shift-double-and-add
; over 16 iterations, MSB-first on the multiplier; extends expr.asm's mul16 (which
; keeps only the low 16 bits) to the full width, needed to detect MSX-signed 16-bit
; multiply overflow exactly rather than by wraparound. The accumulator lives in
; DE:HL, the multiplier shifting out of DE's top as the product shifts in.
; Keeps BC; A = 0 on return.
mul16x16_32:
                push    bc                  ; C = the caller's sign: kept
                ld      b,h
                ld      c,l                 ; BC = multiplicand
                ld      hl,0                ; DE:HL = accumulator; DE = multiplier
                ld      a,16
m32_lp:
                add     hl,hl
                rl      e
                rl      d                   ; CF = the next multiplier bit
                jr      nc,m32_skip
                add     hl,bc
                jr      nc,m32_skip
                inc     de                  ; carry into the high word
m32_skip:
                dec     a
                jr      nz,m32_lp
                pop     bc
                ret
