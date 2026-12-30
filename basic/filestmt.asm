; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

; blk_ext -- HL = a block: CF = 1 when ext_call has to do with its file: a cartridge's, or one on GRP:, CRT:, LPT: or CAS:. All
; registers are kept.
blk_ext:
                push    bc
                ld      b,a
                call    blk_dev
                jr      c,bex_yes
                cp      (16 + 1) * 4 + 4    ; page 1 of slot 1
                ccf
bex_yes:
                ld      a,b
                pop     bc
                ret

; inp_prompt -- the optional prompt literal and its `;`. Out: HL behind them.
; The separator is checked BEFORE the prompt is shown: a `,` after the literal is a Syntax error, with nothing
; printed first.
; Evidence: evidence/inputcomma_measure.out.
inp_prompt:
                dec     hl
                rst     $10
                cp      '"'
                ret     nz
                call    str_eval_lit
                dec     hl
                rst     $10
                rst     $08
                db      ';'                 ; an unterminated literal has none either
                push    hl
                call    print_strval
                pop     hl
                ret

                include "basic/numwrite.asm"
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

rp_break:
                ; CTRL-STOP. In: HL = where CONT goes on, 0 for nowhere (CKCNTC). The press is used up: INTFLG 0, and the keyboard buffer empty,
                ; the press's own ^C and what was typed before it. With a STOP trap the program goes on: the trap's event is noted, for
                ; the next look at the traps, HL is kept and A = 1. Otherwise the break, which does not return.
                ; A press under STOP STOP, or in the trap's handler, cannot fire then; the next STOP ON, or RETURN, raises TRAPPEND again.
                ; Evidence: evidence/intflg_left_run.out, evidence/breakbuf_probe.out, evidence/ctrlstop_probe.py, evidence/brkcont_probe.out.
                push    hl
                xor     a
                ld      (INTFLG),a
                call    KILBUF
                call    stop_trap
                jr      z,rp_real_break
                set     2,(hl)              ; the entry's PENDING (ZTS_PENDING)
                call    trap_pend           ; wake the run loop's look at the traps; A = 1
                pop     hl
                or      a
                ret
rp_real_break:
                pop     hl

; --- do_break: record a CONT resume point and report "Break in <line>" -------
; in: HL = where CONT goes on, a `:` or a line's end byte; CURLIN = the line.
; Prints the break message and ends the run, from any depth.
do_break:
                ld      sp,(SAVSTK)
                call    cont_record         ; the shared record (below); a DIRECT-mode
                                            ; break records and invalidates nothing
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

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    10
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    32
                include "basic/mcl.asm"
    ENDIF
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
