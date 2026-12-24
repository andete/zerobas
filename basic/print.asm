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
; PRTFLG sends the output to the printer, PTRFIL to the file whose block it names: MS-BASIC's own two cells, as the
; references set them. The end of the statement (exp_done) or an error (raise_error) clears both.
; Evidence: evidence/filecells_probe.out.
;
; Unlike LLIST, LPRINT does not end the line: the run goes on.
ex_lprint:
                inc     hl                  ; past the LPRINT token
                ld      a,1
                ld      (PRTFLG),a          ; to the printer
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
                push    hl                  ; the text cursor
                call    fch_use             ; PTRFIL = the block; A = the mode; ERR 59 if not open
                ; A trappable raise, as the CF-3300: PRINT# to a file open FOR INPUT is 52, a tape's too, to a
                ; RANDOM one 61.
                ; Evidence: evidence/chdir_run.out, probes/basic/basic_probe_casprdir.py.
                cp      4
                call    z,rnd_ext           ; 61, or A = 0
                dec     a
                jp      z,err_badfnum_raise
                pop     hl
                ; fall through into the shared item loop
exp_loop:
                call    skipsp_test
                jr      z,exp_nl_stmt       ; the end of the line or a ':' -> newline, done
                cp      COLON
                jr      z,exp_nl_stmt
                cp      ';'
                jr      z,exp_semi
                cp      ','
                jp      z,exp_comma
                ; TAB( and SPC( are PRINT-item dispatch, not $FF factors: they appear
                ; here and nowhere in ev_f, so `X=TAB(5)` and `IF TAB(5)=0` are a
                ; Syntax error with no extra code (the token falls off the end of
                ; ev_f's chain, which raises it).
                ; USING "fmt"; values: first in the list or after other items, on the screen, the printer
                ; or a file (PTRFIL is set by now). It takes the rest of the statement.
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
                jr      z,exp_done          ; a trailing ';' -> no newline
                cp      COLON
                jr      z,exp_done
                jp      exp_loop
exp_nl_stmt:
                call    print_crlf
exp_done:                                   ; HL on the ':' or the line's end
                call    out_scr
                jp      exec_stmt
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
; than the line just wraps), and the screen only (no printer, no file).
; in: HL = the number's text (0-terminated, ending in its trailing space). Kept.
pnum_fit:
                push    hl
                ld      hl,(PTRFIL)
                ld      a,(PRTFLG)
                or      h
                or      l
                pop     hl
                ret     nz                  ; a file or the printer: not here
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

                include "basic/pubent-coord.inc"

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

; pchar -- emit the byte in A: to the printer when PRTFLG is set, to the file whose block PTRFIL names, else to
; the screen. Every register is kept, so it stands in for `call CHPUT`.
pchar:
                push    hl
                push    de
                push    bc
                push    af
                ld      c,a
                ld      a,(PRTFLG)
                or      a
                ld      a,c
                jr      nz,pch_out
                ld      hl,(PTRFIL)
                ld      a,h
                or      l
                jr      z,pch_scr
                call    blk_dev             ; A = 0 GRP:, 1 CRT:, 2 LPT:, 3 CAS:, CF; else a disk or a cartridge
                jr      nc,pch_disk
                or      a
                jp      z,pch_grp           ; the graphics screen, the byte in C
                dec     a
                jr      z,pch_scr
                dec     a
                ld      a,c
                jr      z,pch_out
                call    cas_wbyte
                jr      pch_done
pch_scr:
                ld      a,c
                call    CHPUT
                jr      pch_done
pch_out:
                call    bios_outdlp         ; the printer: a TAB as spaces, LPTPOS counted, a failure raised
                jr      pch_done
pch_ext:
                call    ext_call            ; the byte in C
                jr      pch_done
pch_disk:
                ; An output file's byte goes through H.FILO as MS-BASIC sends it: HL =
                ; the block, and BASIC's HL, DE, BC and AF (the byte in A) pushed before
                ; the call. The handler writes the byte (66 itself on a full disk), drops
                ; its return word and the four words, and returns to the word under them:
                ; pch_filo's caller. IX is guarded: a hook call is a CALLF.
                ld      a,6
                call    blk_ext
                jr      c,pch_ext
                ld      a,c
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
                rst     $18                 ; screen, printer or file; preserves BC
                djnz    pcz_pad
                ret

; --- sink_col: A = the 0-based column of the sink PRINT is writing to --------
; Shared by the comma zones and TAB. Clobbers A and F only.
sink_col:
                ; The column is the active sink's, not the screen cursor's: printing
                ; to the printer moves neither CSRX nor LINLEN, and `LPRINT"A","B"`
                ; pads 13 spaces on both references (the printer head is at 1).
                ld      a,(PRTFLG)
                or      a
                jr      nz,pcz_lpt
                push    hl
                ld      hl,(PTRFIL)
                ld      a,h
                or      l
                jr      z,pcz_pop
                call    blk_dev
                jr      nc,pcz_file
                ; On a GRP: file the column never advances (`PRINT #1,"AB","C";`
                ; moves the cursor 17 glyphs on the VG-8020), so the zone is counted
                ; from column 0.
                or      a                   ; 0 = GRP: = the column
                jr      z,pcz_ret
                cp      2
                jr      nz,pcz_pop          ; CRT:, CAS:
                pop     hl
pcz_lpt:
                ld      a,(LPTPOS)          ; already 0-based
                ret
pcz_file:                                   ; a disk's file keeps CSRX; a cartridge's has its own column, +8
                cp      (16 + 1) * 4 + 4
                jr      c,pcz_pop
                ld      a,8
                add     a,l
                ld      l,a
                jr      nc,pcz_nc
                inc     h
pcz_nc:
                ld      a,(hl)
pcz_ret:
                pop     hl
                ret
pcz_pop:
                pop     hl
                ld      a,(CSRX)
                dec     a                   ; 0-based column
                ret
