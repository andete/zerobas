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
                cp      '#'
                jr      nz,exp_loop         ; no '#': ordinary screen PRINT
                inc     hl
                call    eval_byte_arg       ; a channel-expression FP error (Division-by-
                                            ; zero / Overflow) aborts the run, as INPUT#
                call    req_comma           ; `PRINT#1` alone, `PRINT#1;A` and `PRINT#1 A` are
                                            ; Syntax errors on the CF-3300, whatever the channel is. DE is kept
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
                ; Evidence: evidence/chdir_run.out.
                cp      4
                call    z,rnd_ext           ; RANDOM: 61 (Bad file mode), or A = 0
                jr      z,exp_dev_set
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
                ; fall through into the shared item loop
exp_loop:
                call    skipsp_test
                jp      z,print_crlf        ; end of line -> newline, done
                cp      COLON
                jr      z,exp_nl_stmt       ; ':' -> newline, then next statement
                cp      ';'
                jr      z,exp_semi
                cp      ','
                jp      z,exp_comma
                ; TAB( and SPC( are PRINT-item dispatch, not $FF factors: they appear
                ; here and nowhere in ev_f, so `X=TAB(5)` and `IF TAB(5)=0` are a
                ; Syntax error with no extra code (the token falls off the end of
                ; ev_f's chain, which raises it).
                ; USING "fmt"; values: first in the list or after other items, on the screen, the printer
                ; or a channel (PRDEST is set by now). It takes the rest of the statement.
                cp      USING_TOKEN
                jp      z,ex_print_using
                cp      TAB_TOKEN           ; $DB -> TAB(n): absolute column
                jp      z,exp_tab
                cp      SPC_TOKEN           ; $DF -> SPC(n): n spaces
                jp      z,exp_spc
                call    eval_any            ; the item, a number or a string
                call    factyp_is2
                push    hl                  ; the token cursor
                jr      z,exp_num_int
                cp      3
                jr      nz,exp_num_float
                call    print_strval_rel    ; print, then pop the item's temp
                pop     hl
                jr      exp_loop
exp_num_int:
                call    pn_fmt              ; HL = NUMBUF, the text
                jr      exp_num_put
exp_num_float:
                call    flt_fmt             ; HL = FOUTBUF (basic/float.asm)
exp_num_put:
                call    pnum_fit            ; a new line first if it does not fit
                call    print_string        ; the rest of this one
                pop     hl
                jr      exp_loop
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
exp_nl_stmt:
                call    print_crlf
                jp      exec_stmt           ; HL on ':' -> exec_stmt steps over it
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
; Evidence: evidence/tempst_probe.py.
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
                ; Evidence: evidence/strtemp_probe.py.
                ex      de,hl               ; HL = the entry
                ld      a,(hl)              ; A = len
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                dec     de                  ; DE = the byte below the body
                ld      hl,(FRETOP)
                sbc     hl,de               ; CF is clear: the pop's sbc gave Z
                jr      nz,srt_keep         ; not the edge: waits for a collection
                add     a,e
                ld      l,a
                adc     a,d
                sub     l
                ld      h,a                 ; HL = the body's last byte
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

; --- print_dbwin: drain DB_WIN (LIST, SAVE ,A, PRINT USING) to the PRDEST sink, a byte at a time ---
print_dbwin:
                ld      hl,DB_WIN
                jp      print_string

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
pch_ext:
                call    ext_call            ; the byte in C
                jp      pch_done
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
                ld      e,c                 ; the byte (ms_blk returns the mode in A)
                ld      a,(FCH_ACTIVE)
                call    ms_blk              ; HL = the file's block
                ld      a,6
                call    blk_ext
                jr      c,pch_ext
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
                jr      nz,pcz_file
                ld      a,(LPTPOS)          ; already 0-based
                ret
pcz_file:                                   ; a CRT / tape / disk channel keeps CSRX; a cartridge's file has its own column
                inc     a
                jr      nz,pcz_screen
                push    hl
                call    act_ext
                push    af
                ld      a,l
                add     a,8
                ld      l,a
                jr      nc,pcz_nc
                inc     h
pcz_nc:
                pop     af
                ld      a,(hl)
                pop     hl
                ret     c
pcz_screen:
                ld      a,(CSRX)
                dec     a                   ; 0-based column
                ret
