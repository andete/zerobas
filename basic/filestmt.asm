; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

; prg_next: a comma, then as prg_num.
prg_next:
                cp      ','
                ret     nz
                rst     $10
; prg_num: A = the character at HL. A line number, or `.` for the last line listed, stored or refused: CF set, DE = it, HL and A
; behind it. Else CF clear and nothing changed.
prg_num:
                cp      '.'
                jr      nz,prn_token
                ld      de,(DOT)
                jr      prn_yes
prn_token:
                cp      LINENO_TOKEN
                jr      z,prn_num
                or      a
                ret
prn_num:
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
prn_yes:
                rst     $10
                scf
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

ex_print_using:
                inc     hl                      ; past USING
                call    req_operand
                call    str_eval
                rst     $08
                db      ';'
                push    hl
                ld      hl,(STRPTR)
                ex      (sp),hl                 ; [the format]
                xor     a
                push    af                      ; [the format][state]
pu_again:
                push    hl                      ; [the format][state][cursor]
                ld      b,0
pu_resume:                                      ; B = what is left of the format, 0 for all of it
                ld      hl,4
                add     hl,sp
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ld      a,b
                or      a
                ld      a,(hl)                  ; its length
                jr      nz,pu_from
                ld      b,a
pu_from:
                sub     b
                call    pu_deref_body
                add     a,l
                ld      l,a
                jr      nc,pu_scan
                inc     h
pu_scan:
                ld      a,b
                or      a
                jp      z,pu_end
                push    hl
                push    bc
; A number's field? D = num_fmt's format, E and C = its columns and places, B = what is left.
                ld      de,$8000
                ld      c,e
                ld      a,(hl)
                cp      '+'
                jr      nz,pu_first
                ld      de,$8801
                call    pu_next
pu_first:
                cp      '#'
                jr      z,pu_digits
                cp      '.'
                jr      nz,pu_twice
                call    pu_next                 ; .#
                cp      '#'
                jr      nz,pu_nonumber
                inc     c
                jr      pu_places
pu_twice:                                       ; ** $$ **$
                cp      '*'
                jr      z,pu_star
                cp      PU_CURRENCY
                jr      nz,pu_nonumber
                call    pu_next
                cp      PU_CURRENCY
                jr      nz,pu_nonumber
                inc     e
                jr      pu_dollar
pu_star:
                call    pu_next
                cp      '*'
                jr      nz,pu_nonumber
                set     5,d
                inc     e
                inc     e
                call    pu_next
                cp      PU_CURRENCY
                jr      nz,pu_columns
pu_dollar:
                set     4,d
                jr      pu_digits
pu_comma:
                set     6,d
pu_digits:
                inc     e
                call    pu_next
pu_columns:
                cp      '#'
                jr      z,pu_digits
                cp      ','
                jr      z,pu_comma
                cp      '.'
                jr      nz,pu_carets
pu_places:
                inc     c
                call    pu_next
                cp      '#'
                jr      z,pu_places
pu_carets:                                      ; ^^^^
                push    hl
                push    bc
                ld      c,4
pu_caretlp:
                cp      '^'
                jr      nz,pu_nocarets
                call    pu_next
                dec     c
                jr      nz,pu_caretlp
                ex      (sp),hl
                ld      c,l                     ; the places again
                pop     hl
                pop     af
                inc     d
                jr      pu_sign
pu_nocarets:
                pop     bc
                pop     hl
pu_sign:                                        ; a sign behind, if there is none in front
                bit     3,d
                jr      nz,pu_width
                call    pu_char
                cp      '-'
                jr      z,pu_behind
                cp      '+'
                jr      nz,pu_width
                set     3,d
pu_behind:
                set     2,d
                dec     b
                jr      pu_width
pu_nonumber:
                pop     bc
                pop     hl
                push    hl
                push    bc
                ld      a,(hl)
                ld      de,1                    ; D = 0: a string, E = its columns
                cp      '!'
                jr      z,pu_string
                dec     e                       ; 0: as long as it is
                cp      PU_WHOLE
                jr      z,pu_string
                cp      PU_FIELD
                jr      nz,pu_literal
pu_blanks:
                inc     e
                call    pu_next
                cp      ' '
                jr      z,pu_blanks
                inc     e
                cp      PU_FIELD
                jr      z,pu_string
pu_literal:
                pop     bc
                pop     hl
                ld      a,(hl)
                rst     $18
                inc     hl
                dec     b
                jp      pu_scan
pu_string:
                dec     b
pu_width:
                jp      pu_field

; A field takes the next value. [the format][state][cursor][2 words]
pu_field:
                pop     af
                pop     af
                pop     hl
                dec     hl
                rst     $10                 ; Z: the statement ends here
                jr      z,pu_last
                ld      a,d
                or      a
                jr      z,pu_narrow             ; a string field: any width
                ld      a,e
                add     a,c
                cp      25
                jp      nc,err_illegal
pu_narrow:
                pop     af
                ld      a,c
                ld      c,d
                ld      d,e
                ld      e,a
                push    bc                      ; [the format][what is left, num_fmt's format]
                push    de
                call    eval_any                ; (an integer is in DE)
                pop     bc                      ; the columns and the places
                ex      (sp),hl
                push    hl                      ; [the format][cursor][what is left, num_fmt's format]
                ld      a,l
                or      a
                jr      z,pu_strval
                call    num_fmt
                call    print_string
                jr      pu_sep
pu_strval:
                call    str_only
                ld      e,b
                ld      hl,(STRPTR)
                ld      b,(hl)
                call    pu_deref_body
                ld      a,e
                or      a
                jr      nz,pu_strlp
                ld      e,b
                or      b
                jr      z,pu_strend
pu_strlp:                                       ; E columns, B characters
                ld      a,b
                or      a
                ld      a,' '
                jr      z,pu_strput
                ld      a,(hl)
                inc     hl
                dec     b
pu_strput:
                rst     $18
                dec     e
                jr      nz,pu_strlp
pu_strend:
                call    str_release_top
pu_sep:
                pop     bc
                pop     hl
                dec     hl
                rst     $10                 ; Z: the statement ends here
                ld      c,1
                jr      z,pu_state
                inc     c
                cp      ';'
                jr      z,pu_sepok
                cp      ','
                jp      nz,err_syntax
pu_sepok:
                inc     hl
pu_state:
                ld      a,c
                push    af
                push    hl                      ; [the format][state][cursor]
                ld      a,b
                or      a
                jp      nz,pu_resume
pu_end:                                         ; the format's end
                pop     hl
                pop     af
                or      a
                jp      z,err_illegal
                push    af
                dec     hl
                rst     $10                 ; Z: the statement ends here
                jp      nz,pu_again
pu_last:                                        ; no value left: [the format][state]
                pop     af
                or      a
                jp      z,req_operand           ; there was none at all
                dec     a
                call    z,print_crlf
                ex      (sp),hl
                call    str_drop                ; the format's temporary goes
                pop     hl
                jp      exp_done

; Z: the statement ends at HL.

pu_next:
                inc     hl
                dec     b
; A = the character at HL, 0 when the format is at its end (B = 0).
pu_char:
                ld      a,b
                or      a
                ret     z
                ld      a,(hl)
                ret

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

opn_app:        db      "APP",END_TOKEN,0

; file_num -- [#]n at HL. Out: A = E = the number, D = 0, Z when it is 0; HL behind it.
file_num:
                cp      '#'
                jr      nz,fnu_num
                inc     hl
fnu_num:
                call    eval_byte_arg
                or      a
                ret

; SAVE name [,A]. Without `,A` a disk gets the program as it is in memory; everything else gets the text.
ex_save:
                call    file_name
                call    H_SAVE
                push    de
                call    skip_comma
                jr      z,sav_text
                call    stmt_must_end
                pop     de
                ld      a,d
                cp      EXT_DRV
                jr      nc,sav_list
                call    lines_to_numbers    ; the numbers behind GOTO are numbers again, not addresses
                jp      sav_tokens
sav_text:
                ld      a,'A'
                call    opt_letter
                pop     de
sav_list:
                ld      e,2
                call    file_open0
                call    curlin_direct
                call    H_LIST
                call    list_all
                xor     a
                call    fch_do_close_ch
                jp      repl

; BSAVE: the rest is at a fixed place (basic/files.asm).
                ex_bsave        equ     bsv_name

; opt_letter -- the letter in A behind a comma, and the end of the statement; anything else is a Syntax error. DE kept.
opt_letter:
                ld      b,a
                dec     hl
                rst     $10
                cp      b
                jp      nz,err_syntax
                inc     hl
                jp      stmt_must_end

lod_name:
                call    file_name
                jp      H_MERG

fll_store:                                  ; the text up to HL: an empty line is nothing, a line without a number is an error
                ld      (hl),0
                ld      hl,LINEBUF
                call    skipsp_test
                ret     z
                cp      '0'
                jr      c,fll_direct
                cp      '9'+1
                jp      c,dl_file
fll_direct:
                call    dl_crunch
                ld      hl,TOKBUF-1
                ld      (SAVTXT),hl
                call    H_DIRD
                call    isflio
                ld      a,57                ; Direct statement in file. The prompt closes the file
                jp      raise_error
