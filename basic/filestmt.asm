; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

; OPEN name [FOR INPUT|OUTPUT|APPEND] AS [#]n. The whole statement is read before anything is opened.
ex_open:
                inc     hl
                call    file_name
                call    skip_spaces
                ld      e,4                 ; D stays the device
                cp      FOR_TOKEN
                jr      nz,opn_as
                rst     $10
                ld      e,1
                cp      INPUT_TOKEN
                jr      z,opn_mode
                inc     e
                cp      OUT_TOKEN
                jr      z,opn_out
                ld      e,8
                ld      bc,opn_app
opn_char:
                ld      a,(bc)
                or      a
                jr      z,opn_as
                cp      (hl)
                jr      nz,opn_wrong
                inc     bc
                inc     hl
                jr      opn_char
opn_out:                                    ; OUTPUT is OUT and PUT
                inc     hl
                ld      a,(hl)
                cp      PUT_TOKEN
                jr      nz,opn_wrong
opn_mode:
                inc     hl
opn_as:
                push    de                  ; [D = the device, E = the mode]
                call    skip_spaces
                call    upcase
                cp      'A'
                jr      nz,opn_wrong
                inc     hl
                ld      a,(hl)
                call    upcase
                cp      'S'
opn_wrong:
                jp      nz,stmt_error
                rst     $10
                call    file_num
                jp      z,err_badfnum_raise ; file 0 is BASIC's own
                pop     bc                  ; C = the mode
                push    de
                push    bc                  ; the first word a disk ROM finds: it takes LEN= only when the device there is a drive
                call    H_NOFO
                ei
                call    mxf_require_end
                pop     de                  ; D = the device, E = the mode
                pop     bc                  ; C = the file number
                ld      a,c
                call    file_open
                jp      exp_done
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

; CLOSE [[#]n [,[#]n ...]]
ex_close:
                call    stmt_bare_end
                jr      z,cls_all
cls_next:
                call    skip_spaces
                call    file_num
                push    hl
                jr      z,cls_done          ; CLOSE #0 does nothing
                call    fch_check_nz
                call    ms_blk
                ld      a,b
                call    nz,fch_do_close_ch
cls_done:
                pop     hl
                call    skip_comma
                jp      nz,exec_stmt
                inc     hl
                jr      cls_next
cls_all:
                push    hl
                call    fch_close_all
                pop     hl
                jp      exec_stmt

; MAXFILES = n
ex_maxfiles:
                inc     hl
                ld      a,(hl)
                cp      FILES_TOKEN
                jr      nz,opn_wrong
                rst     $10
                cp      EQ_TOKEN
                jr      nz,opn_wrong
                inc     hl
                call    eval_byte_arg
                cp      FCH_CEIL+1
                jp      nc,gb_illegal
                call    mxf_require_end
                push    de
                push    hl
                call    fch_close_all
                pop     hl
                pop     de
                ld      a,e
                call    maxf_set
                jp      clr_wipe

; SAVE name [,A]. Without `,A` a disk gets the program as it is in memory; everything else gets the text.
ex_save:
                inc     hl
                call    file_name
                call    H_SAVE
                push    de
                call    skip_comma
                jr      z,sav_text
                dec     hl
                call    stmt_bare_end
                jp      nz,opn_wrong
                pop     de
                ld      a,d
                cp      EXT_DRV
                jr      nc,sav_list
                push    de
                ld      a,LE_OP_LINES       ; the numbers behind GOTO are numbers again, not addresses
                call    le_call_op
                pop     de
                jp      sav_tokens
sav_text:
                ld      a,'A'
                call    opt_letter
                pop     de
sav_list:
                ld      e,2
                call    file_open0
                call    curlin_direct
                call    list_all
                xor     a
                call    fch_do_close_ch
                jp      end_line_end

; BSAVE: the rest is at a fixed place (basic/files.asm).
ex_bsave:
                inc     hl
                ld      bc,exec_stmt
                push    bc
                jp      bsv_name

; opt_letter -- the letter in A behind the comma at HL, and the end of the statement; anything else is a Syntax error. DE kept.
opt_letter:
                ld      b,a
                rst     $10
                call    upcase
                cp      b
                jr      nz,opt_wrong
                call    stmt_bare_end
                ret     z
opt_wrong:
                jp      stmt_error

; RUN name, LOAD name [,R] and MERGE name.
ex_run_file:                                ; HL = the name
                or      1
                push    af
                call    lod_name
                dec     e                   ; $FF: run it
                jr      lod_opt
ex_merge:
                xor     a                   ; Z = MERGE, NZ = LOAD and RUN
ex_load:
                or      a
                push    af                  ; a disk ROM's loader looks at this word
                inc     hl
                call    lod_name
lod_opt:
                call    skip_comma
                jr      z,lod_run
                dec     hl
                call    stmt_bare_end
                jr      nz,opt_wrong
                jr      lod_open
lod_run:
                pop     af
                push    af
                jr      z,opt_wrong         ; MERGE has no `,R`
                ld      a,'R'
                call    opt_letter
                ld      e,$FF
lod_open:
                push    de
                ld      e,1
                call    file_open0
                pop     de
                ld      a,e
                ld      (FILNAM),a          ; the mark the end of the file looks at
                ld      hl,(PTRFIL)
                ld      de,7
                add     hl,de
                bit     7,(hl)
                jr      z,lod_lines
                pop     af                  ; a program in tokens: the disk ROM's, which doesn't come back for LOAD and RUN
                jr      z,lod_badmode
                push    af
                call    H_BINL
                jp      pdf_badname
lod_badmode:
                xor     a
                call    fch_do_close_ch
                ld      a,61                ; Bad file mode
                jp      raise_error
lod_lines:
                pop     af
                call    nz,new_prog
                call    curlin_direct
                jp      repl_file           ; the prompt reads the lines
lod_name:
                call    file_name
                jp      H_MERG

; file_close0 -- the prompt closes file 0 when it is still open, as the references do after the error's text. A file that was
; being written is closed as a random one (mode 4): what is in its record goes to the disk, no Ctrl-Z behind it. When that is an
; error too (a full disk), the second time only marks it closed.
; Evidence: evidence/saveerr_probe.out.
file_close0:
                xor     a
                call    ms_blk
                ret     z
                cp      4
                jr      z,fc0_mark
                cp      2
                jr      nz,fc0_close        ; one that is read
                ld      (hl),4
fc0_close:
                xor     a
                jp      fch_do_close_ch
fc0_mark:
                ld      (hl),0
                ret

; file_line -- a line of the text in file 0 into LINEBUF, and into the program. A line that is too long goes on as another one. At the end
; the file is closed, and FILNAM's first byte says whether the program runs.
file_line:
                ld      hl,LINEBUF
fll_byte:
                push    hl
                call    arl_getbyte
                pop     hl
                jr      c,fll_end
                cp      $0A
                jr      z,fll_byte
                cp      $0D
                jr      z,fll_line
                ld      c,a
                ld      a,l
                cp      low (LINEBUF+LINEMAX)
                jr      nz,fll_put
                push    bc
                call    fll_store
                pop     bc
                ld      hl,LINEBUF
fll_put:
                ld      (hl),c
                inc     hl
                jr      fll_byte
fll_line:
                call    fll_store
repl_file:
                ld      sp,(SAVSTK)
                jp      repl_read
fll_end:
                ld      a,l
                cp      low LINEBUF
                jr      z,fll_close
                call    fll_store           ; the last line has no Return
                call    H_MAIN
fll_close:
                xor     a
                call    fch_do_close_ch
                call    out_scr             ; no file is in use any more
                ld      a,(FILNAM)
                or      a
                jp      nz,run_prog
                jp      repl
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
                xor     a
                call    fch_do_close_ch
                ld      a,57                ; Direct statement in file
                jp      raise_error
