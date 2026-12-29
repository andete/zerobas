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
; Their text is num_text's (basic/numtext.asm), for all three types. String items may be literals, string variables
; or string expressions; temporaries are released after printing
; (print_strval).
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
                ; The '#' test must be explicit: falling into the item loop with
                ; '#' in A does not give a Syntax error, the expression parser
                ; accepts it and loops printing ` 0` values.
ex_lprint:
                ld      a,1
                ld      (PRTFLG),a
                ld      a,(hl)
                cp      '#'
                jp      z,err_syntax        ; ERR 2, and nothing printed
                jr      exp_loop

                ; PRINT #n, … (file form): redirect the item loop to the channel.
                                            ; zero / Overflow) aborts the run, as INPUT#
                                            ; Syntax errors on the CF-3300, whatever the channel is. DE is kept
ex_print:
                cp      '#'
                jr      nz,exp_loop
                call    chan_use
                ; A trappable raise, as the CF-3300: PRINT# to a file open FOR INPUT is 52, a tape's too, to a
                ; RANDOM one 61.
                ; Evidence: evidence/chdir_run.out, probes/basic/basic_probe_casprdir.py.
                dec     a
                jp      z,err_badfnum_raise
                ; fall through into the shared item loop
exp_loop:
                dec     hl
                rst     $10
                jr      z,exp_nl_stmt
                cp      ';'
                jr      z,exp_semi
                cp      ','
                jr      z,exp_comma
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
                push    hl                  ; the token cursor
                rst     $28
                jr      nz,exp_num
                call    print_strval
                pop     hl
                jr      exp_loop
exp_num:
                call    num_text
                call    H_PRTF
                call    pnum_fit            ; a new line first if it does not fit
                call    print_string
                ld      a,' '
                rst     $18
                pop     hl
                jr      exp_loop
                ; The item-list terminator both PRINT arms share: end of statement,
                ; `:` or another item.
exp_semi:
                inc     hl
exp_stmt_end:
                dec     hl
                rst     $10
                jr      z,exp_done          ; a trailing ';' -> no newline
                jr      exp_loop
exp_nl_stmt:
                call    print_crlf
exp_done:                                   ; HL on the ':' or the line's end
                jp      out_scr
exp_comma:
                push    hl
                call    H_COMP
                call    print_comma_zone    ; pad to the next 14-column zone
                pop     hl
                inc     hl
                jr      exp_stmt_end

pch_ext:
                call    ext_call            ; GRP:, CRT:, LPT: or a cartridge's; the byte in C
                jr      pch_done
pch_disk:
                ; An output file's byte goes through H.FILO as MS-BASIC sends it: HL =
                ; the block, and BASIC's HL, DE, BC and AF (the byte in A) pushed before
                ; the call. The handler writes the byte (66 itself on a full disk), drops
                ; its return word and the four words, and returns to the word under them:
                ; pch_filo's caller.
                ld      a,6
                call    blk_ext
                jr      c,pch_ext
                ld      a,c
                call    pch_filo
                ei                          ; a CALLF returns DI
pch_done:
                pop     af
                pop     bc
                pop     de
                pop     hl
                ret
; --- ev_f_arr: array-element rvalue  A(i[,j...])  --------------------------
; BC=key, (FACTYP)=type, HL=cursor at '(' on entry (reached from ev_f_name,
; expr.asm, right after var_name_key; ev_f reaches that only for a plain
; letter, never a function token, so a '(' after a plain name is a subscript).
; Resolves via ary_op0_vt (op=RESOLVE, auto-dim on read), then loads
; FACTYP and FAC or DE like var_load_fac's value-field read.
; An error in a subscript or in the resolve raises and does not return here.
ev_f_arr:
                call    ary_op0_vt     ; HL=cursor, DE=elem_addr
                push    hl
                ex      de,hl               ; HL = elem addr = the value field (DE dead)
                ld      a,(FACTYP)
                call    vlf_value           ; var_load_fac's value-field read:
                pop     hl                  ; FACTYP, then DE = int16 or FAC
                ret

; =============================================================================
; String arrays (docs/spec-basic-arrays-slice3-strings.md).
; A string element is a 3-byte descriptor, stored like a string variable's. What is
; here is the glue at the two dispatch sites, reached from page-1 call sites through a
; `$`-name-followed-by-`(` peek (interp.asm's ex_let_str, basic/strvar.asm's
; ev_f_svar), both built on ary_op0_vt.
; =============================================================================

; --- ev_f_point: POINT(x,y) function -> the pixel's colour ------------------
; Reached from expr.asm's function dispatch (HL on the word). No SCREEN-mode precheck
; (works in any mode). Off-screen -> -1. POINT is read-only: it resolves STEP
; against the last point but does not move it. Returns DE = value with FACTYP int.
ev_f_point:
                inc     hl                  ; past the POINT token
                push    af                  ; five words as the references hold: FRE(0) in a coordinate counts the stack
                push    af
                push    af
                push    af
                push    af
                call    coord_read          ; BC = x, DE = y (int16, STEP resolved); HL past ')'
                pop     af
                pop     af
                pop     af
                pop     af
                pop     af
                push    hl                  ; save the advanced cursor across the call
                call    $010E               ; SCALXY: C-flag set iff it is on the screen. The BIOS's pixel calls
                jr      nc,pt_offscreen     ; leave GXPOS / GYPOS and GRPAC alone, as both references do
                call    $0111               ; MAPXYC
                call    $011D               ; READC
                ld      e,a
                ld      d,0
                jr      pt_return
pt_offscreen:
                ld      de,$FFFF            ; off-screen POINT -> -1 (signed int16)
pt_return:
                ld      a,2
                ld      (FACTYP),a          ; result is an int16
                pop     hl                  ; HL = advanced cursor
                ret

; cas_say -- "Found:" or "Skip :", the text at HL, and the name of the file found on the tape, for a typed line only.
cas_say:
                ld      a,(CURLIN+1)
                inc     a
                ret     nz
                call    print_string
                ld      hl,FILNM2
                call    print_string
; --- print_crlf: CR + LF ---------------------------------------------------
print_crlf:
                call    H_CRDO
                ld      a,13
                rst     $18
                ld      a,10
                rst     $18
                jp      isflio              ; its hook, as on the references

; pchar -- OUTDO's byte in A, for the file whose block PTRFIL names. Every register is kept.
pchar:
                push    hl
                push    de
                push    bc
                push    af
                ld      c,a
                ld      hl,(PTRFIL)
                jr      pch_disk
                include "basic/pubent-coord.inc"
                include "basic/drawentry.asm"

