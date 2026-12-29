; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

; Placed here to fill the pad ahead of the $3297 pin: a self-contained wrapper
; entered only by `call`; basic/float-arith.asm has the other copy in its ELSE arm.
; Evidence: tools/pin_plan.py.
eval_addr:
                call    eval_any            ; a string is refused after H.FRQI, as on the references
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret

; --- inp_console: INPUT from the keyboard. HL -> a '"' prompt or the first variable --------
inp_console:
                push    hl
                call    txt_mode            ; INPUT leaves a graphics mode, LINE INPUT does not
                pop     hl
                call    inp_prompt
                push    hl
                call    inp_question
                ex      de,hl               ; DE = the comma in front of the line
                pop     hl
                jr      z,inp_blank
                xor     a
                jp      rdi_start
; inp_more -- the typed line is used up (data_item): `?? ` and another one.
inp_more:
                ld      a,'?'
                rst     $18
                call    inp_question
                jp      nz,di_item
                pop     hl                  ; data_item's return
                pop     hl                  ; the target
                pop     hl                  ; the text cursor
; Nothing but blanks typed: the statement ends, and the variables that are left keep their values.
inp_blank:
                ld      c,COLON
                jp      tok_skip_to

; inp_end -- every variable has its item (basic/read.asm). DE = the last one's end: a comma, or the line's end.
inp_end:
                call    isflio              ; its hook once more, as on the references
                push    hl
                ld      a,(de)
                or      a
                ld      hl,msg_extra        ; `?Extra ignored`
                call    nz,print_string
                pop     hl
                jp      H_FINP

                include "basic/numwrite.asm"
                include "basic/traps.asm"
; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    8
                include "basic/circle.asm"
    ELSE
CIRCLE_PART     defl    8
                include "basic/circle.asm"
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
