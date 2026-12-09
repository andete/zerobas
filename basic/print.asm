; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; print.asm — the PRINT statement.
;
;   PRINT [<item>] [ <sep> <item> ]...        sep = ';' or ','
;
; An <item> is a string literal ("...") or a numeric expression. ';' joins items
; with no spacing; ',' advances to the next 14-column tab zone. A trailing
; separator suppresses the closing newline; otherwise PRINT ends the line with
; CR/LF. A bare PRINT prints an empty line. (The `?` abbreviation crunches to the
; PRINT token in the tokeniser.)
;
; Numbers print in the MSX number format: a leading space for non-negative
; values (the sign position) or '-' for negative, the decimal digits with no
; leading zeros, and a trailing space (public MSX-BASIC language reference).
; Integers are formatted here (pn_fmt, num_fmt_end); single and double values go
; through flt_fmt (basic/float.asm). String items may be literals, string variables
; or string expressions; temporaries are released after printing
; (print_strval_rel).
;
; The file also holds the output path: pchar (one character to the current sink:
; screen, printer, or a file channel), print_crlf, the tab and zone helpers (exp_tab,
; exp_spc, print_comma_zone), and ex_lprint (LPRINT).
;
; Clean-room: original code. PRINT *semantics* + number format from the public
; MSX-BASIC language reference; CHPUT/CSRX from C-BIOS. No disassembly.
;
; Entry: ex_print, HL -> the PRINT token.

; --- ex_lprint: LPRINT — PRINT with the sink re-pointed at LPT: ---------------
; docs/spec-basic-lptverb.md §3.1. The whole item loop is ex_print's; only the two
; sink cells differ, as LLIST shares ex_list.
;
; The sink is two cells: PRDEST=1 alone routes pchar to pch_file, whose PRDEV
; then selects disk, so PRDEV=1 is what names the printer.
;
; There is no sink restore: exec_stmt opens every statement with
; `xor a / ld (PRDEST),a`, so the next statement prints to the screen anyway.
;
; Unlike LLIST, LPRINT does not end the line: no ENDFLAG store here.
ex_lprint:
                inc     hl                  ; past the LPRINT token
                ld      a,1
                ld      (PRDEV),a           ; 1 = LPT: printer
                ld      (PRDEST),a          ; stream items to it
                call    skip_spaces
                cp      USING_TOKEN         ; LPRINT USING "fmt"; values
                jp      z,ex_print_using
                ; The '#' test must be explicit: falling into the item loop with
                ; '#' in A does not give a Syntax error, the expression parser
                ; accepts it and loops printing ` 0` values.
                cp      '#'
                jp      z,exp_pos_syn       ; ERR 2, and nothing printed
                jr      exp_loop

ex_print:
                inc     hl                  ; past the PRINT token
                ; PRINT #n, … (file form): redirect the item loop to the channel.
                call    skip_spaces
                cp      USING_TOKEN         ; PRINT USING "fmt"; values  (formatted)
                jp      z,ex_print_using
                cp      '#'
                jr      nz,exp_loop         ; no '#': ordinary screen PRINT
                inc     hl
                call    eval_chan           ; a channel-expression FP error (Division-by-
                                            ; zero / Overflow) aborts the run, as INPUT#
                call    fch_check           ; D!=0 -> ERR 5, 0 -> ERR 59, > MAXF -> ERR 52
                ; Classify the channel by its stored mode without selecting it: a
                ; device channel (LPT:/CRT:) owns no fat.asm context, so fch_select
                ; would LDIR a garbage buffer over the engine globals
                ; (docs/spec-basic-chan-notopen-err59.md).
                ; fch_mode_class keeps E (the `call fch_select_e` below needs it),
                ; fch_select keeps DE; both clobber only A/HL. One push spans both
                ; and every raise between: raise_error resets SP from SAVSTK on
                ; both the trap and the abort arm.
                ; The class comes from fch_mode_class's own CF (disk iff A <
                ; LPT_MODE); the device sink code is computed from the mode (adc
                ; below).
                push    hl                  ; the text cursor, popped at exp_dev_set
                call    fch_mode_class      ; A = FCH_MODES[ch]; ERR 59 if not open;
                                            ; CF iff a disk channel (A < LPT_MODE)
                jr      nc,exp_dev          ; 5..9: a device channel, owns no fat ctx
                ; --- disk file channel ---
                call    fch_select_e        ; make channel e live; A = its mode
                ; A trappable raise, as the CF-3300: PRINT# to a channel open FOR
                ; INPUT is 52, to a RANDOM one 61.
                ; Evidence: scratchpad/chdir_run.out.
                cp      4
                jp      z,sid_badmode       ; RANDOM: 61 (Bad file mode)
                sub     DOUT_MODE           ; must be open FOR OUTPUT / APPEND
                jp      nz,err_badfnum_raise ; INPUT: 52 (Bad file number)
                jr      exp_dev_set         ; A = 0 = the disk sink
exp_dev:
                cp      CAS_IN_MODE         ; CF iff LPT / CRT / CAS-out (5..7)
                ; A cassette input channel raises 52, trappably, as the VG-8020.
                ; Evidence: probes/basic/basic_probe_casprdir.py.
                jp      z,err_badfnum_raise ; (never fch_select it: no fat ctx exists)
                adc     a,-5                ; the sink: LPT 5 / CRT 6 / CAS-out 7 (CF)
                                            ; -> 1 / 2 / 3, GRP 9 (NC) -> 4
    IF LPT_MODE != 5 || CRT_MODE != 6 || CAS_OUT_MODE != 7 || CAS_IN_MODE != 8 || GRP_MODE != 9
                db      EXP_DEV_ADC_ASSUMES_MODES_5_6_7_8_9
    ENDIF
exp_dev_set:
                pop     hl                  ; the text cursor
                ld      (PRDEV),a           ; 0 disk / 1 LPT / 2 CRT / 3 cassette / 4 GRP
                ld      a,1
                ld      (PRDEST),a          ; items now stream to the channel
                call    skip_comma          ; consume the separator after #n (','/';')
                jr      z,exp_hash_sep
                cp      ';'
                jr      nz,exp_hash_go      ; PRINT#1  (no items) -> just the CRLF
exp_hash_sep:
                rst     $10                 ; CHRGTR: past it, skip spaces, A = byte
exp_hash_go:
                ; PRINT #n[,] USING "fmt"; … — PRDEST is already 1, so the USING
                ; formatter (which emits through pchar / print_crlf) writes to the
                ; channel. USING may follow #n with or without the comma.
                ; A is the byte at HL already (skip_comma / CHRGTR left it there).
                cp      USING_TOKEN
                jp      z,ex_print_using
                ; fall through into the shared item loop
exp_loop:
                call    skipsp_test
                jp      z,exp_nl_ret        ; end of line -> newline, done
                cp      COLON
                jp      z,exp_nl_stmt       ; ':' -> newline, then next statement
                cp      ';'
                jr      z,exp_semi
                cp      ','
                jp      z,exp_comma
                cp      '"'
                jp      z,exp_str
                ; TAB( and SPC( are PRINT-item dispatch, not $FF factors: they appear
                ; here and nowhere in ev_f, so `X=TAB(5)` and `IF TAB(5)=0` are a
                ; Syntax error with no extra code (the token falls off the end of
                ; ev_f's chain into ev_f_err).
                cp      TAB_TOKEN           ; $DB -> TAB(n): absolute column
                jp      z,exp_tab
                cp      SPC_TOKEN           ; $DF -> SPC(n): n spaces
                jp      z,exp_spc
                ; Every other item tries the string path first; str_eval_one
                ; (basic/strvar.asm) does the classifying. It declines a non-string
                ; with HL untouched and CF clear, and exps_fallback goes on to
                ; exp_num with the same cursor. `(A$)` vs `(A+1)`, `FNA$` vs `FNA`
                ; and `+A$` vs `+1` are decided by trying, because a peek cannot
                ; tell them apart.
                ; Evidence: scratchpad/prstrfn_measure.out, scratchpad/prstrfn_op_measure.out.
                jr      exp_strvar
exp_num:
                call    eval                ; numeric expression -> DE = value
exp_num_got:
                call    check_expr_errors   ; abort the whole line before the
                                            ; newline/next item
                call    factyp_is2          ; dispatch on FACTYP after eval
                push    hl                  ; the formatters clobber the token cursor
                jr      nz,exp_num_float
                call    pn_fmt              ; HL = NUMBUF, the text
                jr      exp_num_put
exp_num_float:
                call    flt_fmt             ; HL = FOUTBUF (basic/float.asm)
exp_num_put:
                call    pnum_fit            ; a new line first if it does not fit
                call    print_string        ; the rest of this one
                pop     hl
                jr      exp_loop
; exp_num_slhs: an item that started as a string and has a relational operator after
; it. eval_slhs carries on from the string in hand, so the string is not evaluated
; a second time (`LPRINT INKEY$="C"` reads one key). Stack: [the item's START].
; It sits behind an unconditional jump: placed where the numeric-variable test falls
; through to exp_num, every `PRINT T` would be Type mismatch.
; Evidence: scratchpad/inkeycmp_measure.out.
exp_num_slhs:
                pop     de                  ; drop the item's START
                call    eval_slhs           ; the comparison and anything after it
                jr      exp_num_got
exp_strvar:
                ; (docs/spec-basic-print-unparen-compare.md §3) Remember the operand
                ; START before str_eval consumes it: if a
                ; relational operator follows the string value, this item is the LHS
                ; of an unparenthesized comparison (`PRINT A$="YES"`) and is
                ; re-parsed from here rather than printed.
                push    hl                  ; operand START (peek may reparse via eval)
                call    str_eval            ; STRPTR -> the var's value, HL advanced
                jp     nc,exps_fallback     ; defensive: not a string after all
                call    skip_spaces
                call    relop_peek          ; ZF=1 iff (HL) is a relop token
                jr      nz,exps_notrel      ; no relop -> maybe an operator (below)
                jr      exp_num_slhs        ; relop follows: compare with the
                                            ; string already read
; --- an operator after a string value is a Type mismatch ---------------------
; Measured (docs/logicops-vg8020-characterization.md §6): the reference rejects
; every operator here (`"A" AND 1`, and equally
; `- * / ^ \ MOD` and the rest), raising the error before emitting the item.
; Relationals ($EE/$EF/$F0) never arrive here: relop_peek above sent them back
; through eval/ev_rel as comparisons. An operator at the start of an item is still
; fine (`PRINT -1`).
exps_notrel:
                ld      a,(hl)              ; relop_peek clobbers A -- re-read
                call    op_after_str_q      ; ZF=1 iff an operator token follows
                jr      nz,exps_print
                pop     de                  ; balance the operand-START push before the
                                            ; abort: check_expr_errors pops only its own
                                            ; resume address, so the guard would be left
                                            ; stranded on the stack
                call    type_mismatch_set   ; deferred mark (ERRMARK + TMISMATCH)
                ; the error was set on the line before: check_expr_errors aborts
                ; z80flow: call-never-returns
                call    check_expr_errors   ; ... surfaced HERE; never returns
; An alias across the low <-> page-1 boundary: byte-identical to ems_print and
; position-independent. Entered by fallthrough, so it cannot become an `equ`.
; Evidence: scratchpad/crossreg_probe.py, tools/dupspan_indep.py.
exps_print:
                jp      ems_print
; An alias across the low <-> page-1 boundary, byte-identical to ems_fallback.
exps_fallback   equ     ems_fallback
exp_semi:
                inc     hl                  ; ';' = no spacing
                ; The item-list terminator both PRINT arms share: end of statement,
                ; `:` or another item.
exp_stmt_end:
                call    skipsp_test
                ret     z                   ; trailing ';' at EOL -> no newline
                cp      COLON
                jp      z,exec_stmt         ; trailing ';' before ':' -> no newline
                jp      exp_loop
exp_nl_ret:
                jp      print_crlf
exp_nl_stmt:
                call    print_crlf
                jp      exec_stmt           ; HL on ':' -> exec_stmt steps over it
exp_str:
                ; A literal followed by '+' is a string concat (`"a"+"b"`), and one
                ; followed by a relop is the LHS of an unparenthesized comparison
                ; (`PRINT "YES"=A$`). Both go through the concat-aware str_eval
                ; (exp_strvar's body, which owns the relop_peek gate). A plain
                ; literal keeps the fast char-by-char path below, so a literal longer
                ; than STRMAX still prints in full.
                call    str_lit_concat_q    ; ZF=1 if '+' or a relop follows the literal
                jr      z,exp_strvar        ; HL still @ opening quote -> str_eval
                inc     hl                  ; past the opening quote
exp_str_lp:
                ld      a,(hl)
                or      a
                jp      z,exp_loop          ; unterminated -> stop (back to loop -> EOL)
                cp      '"'
                jr      z,exp_str_close
                rst     $18                 ; emit to screen or file (PRDEST)
                inc     hl
                jr      exp_str_lp
exp_str_close:
                inc     hl                  ; past the closing quote
                jp      exp_loop
; --- str_lit_concat_q: does '+' or a relop follow this string literal? --------
; HL -> the opening '"' of a literal PRINT item. Scans past the closing quote and
; the intervening spaces (as str_concat_tail does). HL is preserved.
; out: ZF=1 iff an operator token ($F1..$FC) or a relop token ($EE/$EF/$F0) follows.
str_lit_concat_q:
                push    hl
                inc     hl                  ; past the opening quote
slcq_lp:
                ld      a,(hl)
                or      a
                jr      z,slcq_no           ; unterminated (EOL) -> not a concat/compare
                inc     hl
                cp      '"'
                jr      nz,slcq_lp          ; scan to the closing quote
                call    skip_spaces         ; HL -> next non-space token
                call    op_after_str_q      ; an OPERATOR ($F1..$FC) follows? ZF=1 if so.
                jr      z,slcq_yes          ; (every operator after a literal must leave
                ld      a,(hl)              ;  the fast path, so exps_notrel can reject
                call    relop_peek          ;  it before the literal is emitted)
slcq_yes:
                pop     hl
                ret
slcq_no:
                pop     hl
                or      1                   ; A nonzero -> ZF=0 (not concat/compare)
                ret

; --- op_after_str_q: is A one of the contiguous operator tokens? -------------
; $F1 '+' .. $FC '\' -- '+' '-' '*' '/' '^' AND OR XOR EQV IMP MOD '\'. Same
; contract as relop_peek: A is the peeked token byte, ZF=1 iff it is in range, only
; A and flags are touched. Relationals sit just below this range and are excluded:
; they are a comparison to re-parse, not a type error.
op_after_str_q:
                sub     PLUS_TOKEN                  ; A -= $F1
                cp      IDIV_TOKEN - PLUS_TOKEN + 1 ; in the 12-token block?
                jr      c,oas_yes
                or      1                   ; out of range -> A nonzero -> ZF=0
                ret
oas_yes:
                cp      a                   ; in range -> force ZF=1
                ret
exp_comma:
                inc     hl
                call    print_comma_zone    ; pad to the next 14-column zone
                jr      exp_stmt_end

; --- pn_fmt: DE = signed-16 value -> NUMBUF ------------------------------------
; DE = signed-16 value -> NUMBUF's text (sign/space, digits, trailing space, 0),
; HL = NUMBUF. Touches no BIOS and prints nothing: the caller asks pnum_fit first.
pn_fmt:
                ld      a,d
                add     a,a                 ; CF = sign bit (bit 7 of D)
                jr      c,pn_neg
                ld      a,' '               ; non-negative: sign-position space
                ld      (NUMBUF),a
                ex      de,hl               ; HL = magnitude (the value)
                jr      pn_conv
pn_neg:
                ld      a,'-'
                ld      (NUMBUF),a
                call    neg_de_hl           ; HL = -value = magnitude
pn_conv:
                call    dgt_push            ; the shared digit loop
                ld      de,NUMBUF+1         ; write digits after the sign char
pn_wr:
                pop     af
                cp      $FF                 ; sentinel -> digits done
                jr      z,pn_tail
                add     a,'0'
                ld      (de),a
                inc     de
                jr      pn_wr
pn_tail:
                ; the digits dgt_push left are popped up to its $FF sentinel
                ; z80flow: depth 0
                ld      a,' '               ; trailing space (MSX number format)
                ld      (de),a
                inc     de
                ; falls into num_fmt_end.
num_fmt_end:
                xor     a
                ld      (de),a              ; 0-terminate
                ld      hl,NUMBUF
                ret
                ; The "0-terminate NUMBUF and print it" tail; reached from
                ; basic/list.asm's line-number emitter. It does not take pnum_fit's
                ; new line.
num_publish:
                call    num_fmt_end
                jp      print_string        ; guards HL across CHPUT

; --- pnum_fit: wrap a number item that does not fit the screen line ------------
; A PRINT number item that does not fit the rest of the screen line goes to the
; next one whole (measured on the VG-8020 and CF-3300). Only the trailing space may
; wrap alone. The test: sign space + digits (the text less its trailing space) past
; LINLEN from the cursor column -> CR LF first. Never at column 1 (a number longer
; than the line just wraps), and the screen only (PRDEST = 0).
; in: HL = the number's text (0-terminated, ending in its trailing space). Kept.
pnum_fit:
                ld      a,(PRDEST)
                or      a
                ret     nz                  ; a file or device: not here
                push    hl
                ld      b,-1                ; the length less the trailing space
pnf_len:
                ld      a,(hl)
                inc     hl
                inc     b
                or      a
                jr      nz,pnf_len
                pop     hl
                dec     b                   ; B = the text's length; less its trailing space
                ld      a,(CSRX)
                dec     a                   ; columns already used
                ret     z                   ; column 1: never a new line
                add     a,b
                ld      c,a
                ld      a,(LINLEN)
                cp      c
                ret     nc                  ; it fits
                ld      a,13
                rst     $18
                ld      a,10
                rst     $18
                ret

; --- dgt_push: HL -> decimal digits on the STACK, LSB first, under a sentinel -
; Shared by pn_conv here, ln_div_entry (basic/list.asm) and pfi_pos
; (basic/printusing.asm).
;
; It cannot be a plain subroutine: the loop pushes its results, so a `call` would
; bury the return address underneath them and `ret` would pop a digit. The return
; address is lifted into DE on entry and pushed back on top before the `ret`, which
; is legal only because div10 clobbers A, B, HL and leaves DE alone
; (basic/float-arith.asm). DE is therefore not available to callers across this
; call; all three sites reload DE (or HL) straight afterwards.
;
;   in:  HL = magnitude (unsigned)
;   out: digits on the stack, least-significant first, with $FF beneath them;
;        HL = 0, A/B clobbered, DE clobbered.
; leaves the $FF sentinel and 1..5 digit words pushed for its caller
; z80flow: stack-effect var
; Evidence: tools/clone_scout.py.
dgt_push:
                pop     de                  ; the return address, out of the way
                ld      a,$FF               ; stack sentinel (not a digit)
                push    af
dgp_lp:
                call    div10               ; HL /= 10, A = remainder 0..9
                push    af                  ; push digit (least-significant first)
                ld      a,h
                or      l
                jr      nz,dgp_lp
                push    de                  ; return address back on top
                ret

; div10 (HL = HL/10, A = remainder 0..9; clobbers A, B, HL) lives in the page-0 low
; region (basic/float-arith.asm), so the page-0 float core can reach it while page 1
; is switched out. All callers here resolve to it by label.

; --- str_release_top: release a consumed temporary ---------------------------
; If STRPTR is the newest temp-stack entry, pop it, as the reference frees a
; temporary its consumer has used up. The descriptor's bytes are untouched (its GC-
; root status ends, and a body at the heap's edge moves FRETOP past it, but no byte
; is written), so a caller that reads STRPTR right after (LEN's length, ASC's first
; byte) still reads the right value as long as nothing allocates in between.
; Preserves HL, DE, BC, IX. Clobbers A, F.
; Evidence: scratchpad/tempst_probe.py.
str_release_top:
                push    hl
                push    de
                ld      hl,(STRPTR)
                ld      de,(TEMPPT)
                dec     de
                dec     de
                dec     de                  ; DE = the newest entry (TEMPPT-3)
                or      a
                sbc     hl,de
                jr      nz,srt_keep         ; not the newest -> keep it
                ld      (TEMPPT),de         ; pop
                ; A body at the heap's edge is given back at once, as the
                ; reference's FRETOP does. A temp's body is uniquely owned
                ; (sh_src_is_temp's invariant).
                ; Evidence: scratchpad/strtemp_probe.py.
                ex      de,hl               ; HL = the entry
                ld      a,(hl)              ; A = len
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = body
                ld      hl,(FRETOP)
                sbc     hl,de               ; CF is clear: the pop's sbc gave Z
                jr      nz,srt_keep         ; not the edge: waits for a collection
                add     a,e
                ld      l,a
                adc     a,d
                sub     l
                ld      h,a                 ; HL = body + len
                ld      (FRETOP),hl
srt_keep:
                pop     de
                pop     hl
                ret
; LEN/ASC/VAL's shared exit (ev_str_arg): release, then the int-result tail
esa_release_int:
                call    str_release_top
                jp      flt_int_result
; a PRINT item (ems_print): print it, then release it
print_strval_rel:
                call    print_strval
                jr      str_release_top

; --- print_dbwin: drain DB_WIN (LIST, SAVE ,A, PRINT USING) -------------------
; When the sink is SAVE ,A's listing -- PRDEST 1, PRDEV 0 (disk), no channel live
; (FCH_ACTIVE 0) -- the whole window crosses into disk.rom once: pchar with A = 0
; and HL = DB_WIN, which pch_disk hands to H.FILO unchanged. disk.rom's hco_asav
; reads A = 0 as "a 0-terminated buffer at HL". Safe only there: a listing never
; carries a $00 and the window is 0-terminated, while a channel's $00 is a real
; PRINT# byte, which is why FCH_ACTIVE is in the test.
print_dbwin:
                ld      a,(PRDEST)
                dec     a                   ; 1 -> 0
                ld      hl,FCH_ACTIVE
                or      (hl)
                ld      hl,PRDEV
                or      (hl)                ; 0 only for SAVE ,A's sink
                ld      hl,DB_WIN
                jr      z,pchar             ; A = 0: the window, one crossing
                jp      print_string        ; any other sink: a byte at a time

; --- print_crlf: CR + LF ---------------------------------------------------
print_crlf:
                ld      a,13
                rst     $18
                ld      a,10
                ; ...and falls through into pchar

; pchar — emit the byte in A to the current PRINT destination: the screen via
; CHPUT when PRDEST=0, or the open file channel via H.FILO when PRDEST=1.
; Preserves every register, making it a drop-in for `call CHPUT` at every PRINT emit
; site. A disk-full CY from the file path is best-effort-ignored here.
pchar:
                push    hl
                push    de
                push    bc
                push    af
                ld      c,a                 ; C = byte to emit (survives the PRDEV load)
                ld      a,(PRDEST)
                or      a
                ld      a,c
                jr      nz,pch_file
                call    CHPUT
                jr      pch_done
pch_file:
                ; PRDEST=1: PRDEV selects the sink. 0=disk file, 1=LPT printer,
                ; 2=CRT screen (a device channel from OPEN"LPT:"/"CRT:"), 3=cassette
                ; (SAVE"CAS:",A's block-framed tape sink), 4=GRP. C=byte.
                ld      a,(PRDEV)
                or      a
                jr      z,pch_disk          ; 0 -> disk file
                dec     a
                jr      z,pch_lpt           ; 1 -> LPT: printer
                dec     a
                jr      z,pch_crt           ; 2 -> CRT: screen
                dec     a
                jp      nz,pch_grp          ; 4 -> GRP: graphics screen
                ld      a,c                 ; 3 -> cassette ASCII data block
                call    cas_wbyte
                jr      pch_done
pch_crt:
                ld      a,c
                call    CHPUT
                jr      pch_done
pch_lpt:
                ld      a,c
                call    LPTOUT
                ; CTRL-STOP while the printer is not ready -> Device I/O error.
                ; raise_error resets SP, so pchar's saved registers need no unwinding.
                ld      a,19                ; Device I/O error (flags kept; the char is
                jp      c,raise_error       ; reloaded from C just below)
                ; --- maintain the printer column (LPOS's source) -----
                ; LPOS counts the bytes actually sent, so the counter lives here
                ; and not in ex_lprint: TAB/SPC padding reaches the printer through
                ; this sink and never passes through the statement head.
                ;
                ; A CR returns the head to column 0. LF is not counted as an
                ; advance (see LPTPOS in basic/sysvars.inc).
                ld      a,c
                cp      13                  ; CR -> column 0
                jr      z,pch_lpt_home
                cp      10                  ; LF -> no advance, no reset
                jr      z,pch_done
                ld      a,(LPTPOS)
                inc     a
                jr      z,pch_done          ; 255 saturates rather than wrapping to
                                            ; 0, which would read as "line start"
                                            ; and suppress the flush
                ld      (LPTPOS),a
                jr      pch_done
pch_lpt_home:
                xor     a
                ld      (LPTPOS),a
                jr      pch_done
pch_disk:
                ; An output file's byte goes through H.FILO as MS-BASIC sends it: HL =
                ; the block, and BASIC's HL, DE, BC and AF (the byte in A) pushed before
                ; the call. The handler writes the byte (66 itself on a full disk), drops
                ; its return word and the four words, and returns to the word under them:
                ; pch_filo's caller. IX is guarded: a hook call is a CALLF.
                ld      e,c                 ; the byte (ms_blk clobbers BC)
                ld      a,(FCH_ACTIVE)
                call    ms_blk              ; HL = the file's block
                ld      a,e
                push    ix
                call    pch_filo
                ei                          ; a CALLF returns DI
                pop     ix
pch_done:
                pop     af
                pop     bc
                pop     de
                pop     hl
                ret
pch_filo:
                push    hl
                push    de
                push    bc
                push    af                  ; the byte, in the high half
                call    H_FILO
                pop     af                  ; unclaimed (no disk ROM, so no disk file is open):
                pop     bc                  ; the four words are still stacked
                pop     de
                pop     hl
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
                call    get_byte_arg        ; A = n, or abort (ERR 6 / ERR 5)
                push    af
                call    close_paren         ; skip, `)` or ERR 2, past it
                pop     af
                ret
; exp_pos_syn is an alias of pl_syntax (`ld a,2 / jp raise_error`); its equ is in
; basic/aliases-early.inc.

; --- print_comma_zone: pad with spaces to the next 14-column tab zone -------
; MSX PRINT comma zones are 14 characters (public language reference). Reads the
; current column from the active sink (sink_col). Clobbers A, B, C.
; Measured on the VG-8020 (docs/cursor-vg8020-characterization.md §5): it wraps to a
; new line rather than advancing when the next zone would not fit entirely -- the
; rule is `next_zone + 14 <= width`, not `next_zone < width`. Confirmed at WIDTH 28
; (advances) vs 27 (wraps). A three-item row cannot tell the candidate rules apart
; (zone 3 starts at 28 and 28+14 exceeds every legal SCREEN 0 width); the two-item
; row settles it.
print_comma_zone:
                call    sink_col            ; A = the active sink's 0-based column
                ld      c,a                 ; C = current column (for the fit test
pcz_mod:
                cp      14
                jr      c,pcz_have
                sub     14
                jr      pcz_mod
pcz_have:
                ld      b,a                 ; column within the zone (0..13)
                ld      a,14
                sub     b                   ; spaces to the next zone (1..14)
                ld      b,a
                add     a,c                 ; A = the NEXT zone's absolute column
                add     a,14                ; ... and the column just past that zone
                ld      c,a
                ld      a,(LINLEN)
                cp      c                   ; width < zone end -> the zone does not fit
                jp      c,print_crlf        ; -> newline instead of padding
pcz_pad:
                ld      a,' '
                rst     $18                 ; screen or file (PRDEST); preserves BC
                djnz    pcz_pad
                ret

; --- sink_col: A = the 0-based column of the sink PRINT is writing to --------
; Shared by the comma zones and TAB. Clobbers A and F only.
sink_col:
                ; The column is the active sink's, not the screen cursor's: printing
                ; to the printer moves neither CSRX nor LINLEN, and `LPRINT"A","B"`
                ; pads 13 spaces on both references (the printer head is at 1).
                ld      a,(PRDEST)
                or      a
                jr      z,pcz_screen        ; screen sink -> CSRX
                ld      a,(PRDEV)
                ; On a GRP: channel the column never advances (`PRINT #1,"AB","C";`
                ; moves the cursor 17 glyphs on the VG-8020), so the zone is counted
                ; from column 0.
                sub     4                   ; PRDEV 4 = GRP: -> A = 0 = the column
                ret     z
                add     a,3                 ; back to PRDEV - 1
                jr      nz,pcz_screen       ; a FILE/CRT/tape channel keeps CSRX
                ld      a,(LPTPOS)          ; already 0-based
                ret
pcz_screen:
                ld      a,(CSRX)
                dec     a                   ; 0-based column
                ret
