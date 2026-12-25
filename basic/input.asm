; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; input.asm -- console INPUT / LINE INPUT, plus a few unrelated routines that live in
; this region: isc_slow, isc_brk and stop_pause (the ISCNTC / CKCNTC slow path: a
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
;   QINLIN / INLIN (the BIOS)         keyboard -> LINEBUF (BUF), 0-terminated ASCII
;   read_into_strscr + FCH_RDMODE     field/line splitter -> STRSCR (files.asm), which
;                                       reads `linebuf_getbyte` while no file is in use
;   tgt_parse / inp_store /           the target and its store (vars.asm), shared
;     tgt_store_str                     with ex_read (docs/spec-basic-arylv.md)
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
                ld      a,(FCH_RDMODE)
                or      a
                push    hl
                call    z,txt_mode          ; INPUT leaves a graphics mode, LINE INPUT does not
                pop     hl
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
                rst     $08
                db      ';'
                ex      (sp),hl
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
                ; --- INPUT: comma-separated variable list ---
                push    hl                  ; [stack: varstart] -- survives every ?Redo
inpc_reread:
                call    inp_question        ; LINEBUF+1 <- typed line; cursor + source set
                pop     hl                  ; HL = varstart
                push    hl                  ; keep it for a possible ?Redo re-read
inpc_vloop:
                call    req_letter
                call    tgt_parse           ; a bad subscript is raised here, before the field is read
                push    hl                  ; [varstart][cursor]
                call    read_into_strscr    ; STRSCR <- the next field (mode 0)
                ld      a,(VARTYPE)
                cp      DEFTBL_STR
                jr      z,inpc_vstr
                call    inp_num             ; STRSCR -> a number; CF = ?Redo
                jr      c,inpc_redo3
                call    inp_store
                jr      inpc_vnext
inpc_vstr:
                call    tgt_store_str
inpc_vnext:
                pop     hl
                call    skip_comma
                jr      z,inpc_morevars
                ; end of the variable list: any leftover input -> ?Extra ignored.
                push    hl                  ; guard textcur across inpc_more_input
                call    inpc_more_input     ; ZF=1 iff LINEBUF still has an unread field
                ld      hl,msg_extra        ; (ld touches no flag)
                call    z,print_msg         ; "?Extra ignored" -- warn, keep what matched
                pop     hl                  ; textcur
                pop     bc                  ; drop varstart
                ret
inpc_morevars:
                push    hl
                call    inpc_more_input     ; ZF=1 iff a field is available for the next var
                pop     hl
                jr      z,inpc_vloop        ; more input -> read the next variable
                ; The list wants another variable but the line ran out: `?? ` and the
                ; rest, not a ?Redo. Both bodies are in main page 1 (basic/files.asm,
                ; inpc_cont / inpc_redo_p1); this low region has no room for them.
                jp      inpc_cont
inpc_redo3:
                pop     hl                  ; drop textcur
                jp      inpc_redo_p1        ; ?Redo, then the WHOLE statement again

; --- LINE INPUT: the whole typed line into one string variable -------------
; Evidence: evidence/crossreg_probe.py.
inpc_line:
                call    req_letter          ; an INPUT target must be a name
                call    str_target_parse
                push    hl                  ; guard the text cursor across the read
                call    inp_readline        ; LINEBUF+1 <- typed line; cursor + source set
                call    read_into_strscr    ; STRSCR <- the whole line (mode 1)
                call    tgt_store_str
                pop     hl                  ; text cursor after the variable
                ret

; --- inp_readline: read the console answer ONE BYTE UP in LINEBUF ----------
; STRSCR is the same buffer the answer is typed into. The BIOS fills
; LINEBUF..LINEBUF+255 (255 chars and the 0); the LDDR moves it to LINEBUF+1.. (the
; buffer is 258 B, so LINEBUF+256 is still inside it). That leaves byte 0 for the
; splitter's [len] / quote-state byte and puts every byte the splitter keeps at or
; behind the one it just read, so the field is parsed in place. (With the line at
; offset 0 the writer would overtake the reader by one byte on the first character,
; and the [len] byte is written before anything is read.)
inp_question:                               ; INPUT: `? ` and the line
                call    QINLIN
                jr      inp_typed
inp_readline:                               ; LINE INPUT: the line alone
                call    INLIN
inp_typed:
                jr      c,isc_brk           ; Ctrl-C / Ctrl-STOP
                ld      hl,LINEBUF+255
                ld      de,LINEBUF+256
                ld      bc,256
                lddr                        ; -> LINEBUF+1 .. LINEBUF+256
                ld      hl,LINEBUF+1
                ld      (INP_CURSOR),hl     ; the read cursor (16-bit)
                ret

; --- isc_brk: Ctrl-C or Ctrl-STOP while INPUT waits ------------------------
; Answers `Break in <line>` as the VG-8020 does, and CONT asks the question again.
; The break is taken at the INPUT statement's own start (SAVTXT), and from any depth
; the way the error funnel leaves: SP back to the run loop's anchor (SAVSTK, set in
; program and direct mode), do_break's record and message, then the anchor's `ret`.
; isc_slow -- ISCNTC / CKCNTC with INTFLG != 0 (the page-0 front is iscntc,
; basic/biosfnk.asm). 3 -> the break, through isc_brk below (`Break in <line>` with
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
; stop_pause -- STOP's pause, shared by ISCNTC (above) and the run loop (exec_stmt):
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
                call    KILBUF
                ld      hl,(SAVTXT)         ; CONT re-runs this INPUT
                jp      do_break            ; record, `Break in <line>`, the run over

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

    IF !BASICINT_PINS
; Without the pins the input hooks' code sits here; with them, in field.asm's pads.
                include "basic/mschan-in.inc"
                include "basic/mschan-len.inc"
                include "basic/tapewbyte.asm"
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

; --- linebuf_getbyte: arl_getbyte's source without a file, the console line ----
; read_into_strscr parses a console INPUT line through it. Returns the next LINEBUF byte and advances INP_CURSOR; the 0
; terminator reports EOF (CF set) WITHOUT advancing, the same end contract
; fat_io_seqbyte / cas_get present for the file sources. The cursor is a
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

; --- inp_num: the STRSCR field -> a number, strictly: only blanks may follow it (measured on the VG-8020). `1-2` and `&H1G`
; are ?Redo, while an empty field, `+`, `-` and `.` are 0 and `1 2` is 12.
; out: CF clear = a number, as val_read gives it; CF set = ?Redo. Clobbers A, BC, HL.
; Evidence: evidence/inpnum_run.out, evidence/inpnum_run2.out.
inp_num:
                call    inp_val
                ret     c                   ; a refused one (`&`, `1E99`) is ?Redo too
                ret     z
                scf                         ; anything else after the number
                ret

; inp_val: the number at the start of the STRSCR field (str_val). INPUT is strict about what follows it (inp_num), INPUT # is
; not: the CF-3300 reads `12X` in a file as 12.
inp_val:
                ld      hl,STRSCR
                ld      e,(hl)              ; the field's length
                ld      d,0
                inc     hl
                jp      str_val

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

msg_extra:      db      "?Extra ignored",0

; ary_new: ary_apply's array does not exist (basic/files.asm). Its size first, in 16 bits or Subscript
; out of range; then the room; then the header. DIM is done; any other use goes on to the element.
ary_new:
                push    bc                  ; [the name]
                ld      ix,2
                add     ix,sp               ; IX = the last subscript
                push    ix
                ex      af,af'
                ld      b,a
                ex      af,af'
                ld      a,(VARTYPE)
                ld      l,a
                ld      h,0
aryn_mul:
                call    ary_size
                call    mul16x16_32
                ld      a,d
                or      e
                jp      nz,ary_oor
                djnz    aryn_mul
                ex      af,af'
                ld      c,a
                ex      af,af'
                ld      a,c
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
                ex      af,af'
                ld      (hl),a
                ld      b,a
                ex      af,af'
aryn_dim:
                call    ary_size
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
                djnz    aryn_dim
                pop     hl
                ld      a,(DIMFLG)
                or      a
                jp      z,ary_elem
                ex      af,af'              ; DIM: drop the subscripts
                ld      l,a
                ld      h,0
                add     hl,hl
                add     hl,sp
                ; the subscripts released
                ; z80flow: ld-sp 0
                ld      sp,hl
                jp      ary_done

; ary_size: IX = a subscript on the stack -> DE = the size to make that dimension, IX on the next one.
ary_size:
                ld      de,11
                ld      a,(DIMFLG)
                or      a
                ret     z
                ld      e,(ix+0)
                ld      d,(ix+1)
                inc     de
                inc     ix
                inc     ix
                ret

; --- TAB( / SPC( : the two PRINT-positioning items ---------------------------
; Measured on the VG-8020 at a pinned WIDTH 40 (docs/cursor-vg8020-characterization.md §4):
;   TAB(n)  absolute 0-based column. If the cursor is already at or past n, do
;           nothing -- no move and no newline.
;   SPC(n)  relative -- emit n spaces.
; Both wrap by ordinary line wrap once the padding runs past the width (TAB(45) ->
; column 5 of the next row); that is pchar's doing, not a special case here.
exp_tab:
                call    exp_pos_arg         ; A = n (0..255); HL past the ')'
                ld      c,a
                call    sink_col            ; A = the active sink's 0-based column
                                            ; (not CSRX: on the printer both
                                            ; references pad from the printer column)
                ld      b,a
                ld      a,c
                sub     b                   ; n - column
                jp      z,exp_loop          ; already exactly AT n -> nothing
                jp      c,exp_loop          ; already PAST n -> nothing, no newline
                jr      exp_pad
exp_spc:
                call    exp_pos_arg
                or      a
                jp      z,exp_loop          ; SPC(0) -> nothing
exp_pad:
                ld      b,a
                call    pcz_pad             ; emit B spaces (shared with comma zones)
                jp      exp_loop

; exp_pos_arg: parse the "(n)" of a TAB(/SPC( item -> A = n, HL past the ')'.
; The token includes the '(', so the argument starts immediately after it.
; get_byte_arg truncates toward zero, ERR 6 (Overflow) outside int16 and ERR 5
; (Illegal function call) in-int16 but negative or >255. Both abort; neither returns.
exp_pos_arg:
                call    inc_eval            ; DE = argument, HL advanced
                call    get_byte_arg        ; E = n, or abort (ERR 6 / ERR 5)
                rst     $08
                db      ')'
                ld      a,e
                ret
; exp_pos_syn is an alias of pl_syntax (`ld a,2 / jp raise_error`); its equ is in
; basic/aliases-early.inc.

; inpc_redo_p1: ?Redo from start, then the WHOLE statement again, its prompt
; included (the VG-8020 shows `P1? ` after the ?Redo). SAVTXT is this statement's
; untouched start (exec_stmt captures it on entry), so re-executing it prints the
; prompt as the first time. A bad field on a `??` line comes here too, and starts
; over from the first variable. Stack: [varstart] over the return-free jp.
inpc_redo_p1:
                ld      hl,msg_redo
                call    print_msg           ; "?Redo from start" (CRLF emitted)
                ld      hl,(SAVTXT)
                jp      go_stmt
                include "basic/renum.asm"
                include "basic/locate.asm"
    IF BASICINT_PINS
                ds      $6627 - $, $00
ms_strini_ent:                              ; $6627: STRINI
                jp      ms_strini
    ENDIF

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
