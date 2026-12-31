; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

; get_byte2 -- get_byte_arg, and the value in hand is an integer.
get_byte2:
                call    get_byte_arg
                jp      set_factyp2

; OPEN name [FOR INPUT|OUTPUT|APPEND] AS [#]n. The whole statement is read before anything is opened.
ex_open:
                call    file_name
                ld      a,(hl)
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
                rst     $10                 ; blanks may stand inside every word here, as on the VG-8020
                jr      opn_char
opn_out:                                    ; OUTPUT is OUT and PUT
                rst     $10
                cp      PUT_TOKEN
                jr      nz,opn_wrong
opn_mode:
                inc     hl
opn_as:
                push    de                  ; [D = the device, E = the mode]
                dec     hl
                rst     $10
                call    upcase
                cp      'A'
                jr      nz,opn_wrong
                rst     $10
                call    upcase
                cp      'S'
opn_wrong:
                jp      nz,err_syntax
                rst     $10
                call    file_num
                jp      z,err_badfnum_raise ; file 0 is BASIC's own
                pop     bc                  ; C = the mode
                push    de
                push    bc                  ; the first word a disk ROM finds: it takes LEN= only when the device there is a drive
                call    H_NOFO
                ei
                call    stmt_must_end
                pop     de                  ; D = the device, E = the mode
                pop     bc                  ; C = the file number
                ld      a,c
                call    file_open
                jp      exp_done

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
                call    lod_name
lod_opt:
                call    skip_comma
                jr      z,lod_run
                call    stmt_must_end
                ld      a,1                 ; NLONLY's: file 0 stays open while it is read
                jr      lod_open
lod_run:
                pop     af
                push    af
                jp      z,err_syntax        ; MERGE has no `,R`
                ld      a,'R'
                call    opt_letter
                ld      e,$FF
                ld      a,$81               ; and with ,R the other files too
lod_open:
                ld      (NLONLY),a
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
                call    H_BINL              ; without a disk ROM it is read like any other: a cartridge's device that sets the bit counts on it
                jr      lod_lines
lod_badmode:
                xor     a
                call    fch_do_close_ch
                jp      gp_bfm              ; Bad file mode
lod_lines:
                pop     af
                call    nz,new_prog
                ld      e,0
                call    fch_use
                call    curlin_direct
repl_file:
                jp      repl_quiet          ; the prompt reads the lines

; --- ex_on: ON <expr> GOTO/GOSUB <line>[,<line>...] -------------------------
; Evaluates expr (1-based index N). Finds the Nth branch target in the
; comma-separated $0E list and branches (GOTO) or calls (GOSUB) to it.
; N=0 or N > count of targets falls through to the next statement.
; Source: public MSX-BASIC language reference (ON...GOTO/GOSUB semantics).
ex_on:
                cp      ERROR_TOKEN         ; ON ERROR GOTO / GOTO 0
                jp      z,ex_on_error       ; (not an <expr> ON...GOTO/GOSUB list)
                call    ms_ongotp
                jp      c,ex_on_expr
                ld      a,b                 ; B = how many lines its list may have, C = where in TRPTBL the first goes
                add     a,a
                add     a,b
                add     a,low (ZTRAP+1)
                ld      b,c
                ld      c,a
; ON KEY / STRIG / STOP / SPRITE / INTERVAL GOSUB: each line goes into its event's entry of TRPTBL, and an empty place
; in the list clears one.
; Evidence: docs/spec-traps-t3-key.md, docs/spec-traps-t2-strig.md.
                rst     $10
                rst     $08
                db      GOSUB_TOKEN
one_lp:
                dec     hl
                rst     $10
                push    bc
                ld      de,0
                call    is_lref
                jr      nz,one_put
                call    lref_bc
                push    hl
                call    goto_find
                ex      de,hl
                pop     hl
one_put:
                pop     bc
                push    hl
                ld      h,high ZTRAP
                ld      l,c
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                inc     hl
                ld      c,l
                pop     hl
                call    list_next
                ret     nz
                djnz    one_lp
                jp      err_syntax          ; one line too many

; --- str_gc: FRETOP as high as it can be. Clobbers everything but IY. Runs with interrupts on, in page 0.
; BC = the lowest string that has been moved, where it was; DE = the highest one found below that, IX = its descriptor's end.
str_gc:
                ld      hl,(MEMSIZ)
                ld      (FRETOP),hl
                inc     hl
sgc_next:
                ld      b,h
                ld      c,l
                ld      hl,(TEMPPT)
                ld      (ARYTA2),hl
                ld      hl,TEMPPOOL
                ld      de,(STKTOP)
                call    sgc_run
                ld      hl,(ARYTAB)
                ld      (ARYTA2),hl
                ld      hl,(VARTAB)
                call    sgc_vars
                ; the arguments of the FN calls that run
                ld      hl,PRMSTK
sgc_fn:                                     ; HL = a call's block: [the next one:2][its length:2][the formals]
                ld      (TEMP9),hl
                inc     hl
                inc     hl
                ld      a,(hl)
                inc     hl
                inc     hl
                push    hl
                add     a,l
                ld      l,a
                jr      nc,sgc_fnend
                inc     h
sgc_fnend:
                ld      (ARYTA2),hl
                pop     hl
                call    sgc_vars
                ld      hl,(TEMP9)
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                or      h
                jr      nz,sgc_fn
                ld      hl,(ARYTAB)
sgc_array:
                push    de
                ld      de,(STREND)
                rst     $20
                jr      nc,sgc_move
                ld      a,(hl)
                inc     hl
                inc     hl
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                push    hl
                add     hl,de
                ld      (ARYTA2),hl          ; the next array
                pop     hl
                ld      e,(hl)              ; the number of dimensions, 2 bytes each
                ld      d,0
                inc     hl
                add     hl,de
                add     hl,de
                pop     de
                cp      3
                call    z,sgc_run
                ld      hl,(ARYTA2)
                jr      sgc_array
sgc_move:
                pop     de
                ld      hl,(STKTOP)
                rst     $20
                ret     z                   ; none was found: done
                push    de                  ; [the string]
                ld      c,(ix-2)
                ld      b,0
                ex      de,hl
                add     hl,bc
                dec     hl
                ld      de,(FRETOP)
                lddr
                ld      (FRETOP),de
                inc     de
                ld      (ix-1),e
                ld      (ix+0),d
                pop     hl
                jp      sgc_next

; --- str_temp_alloc: A = a length -> HL = a new temporary, DE = its bytes, to fill.
; --- str_push: A = a length, DE = its bytes -> HL = a new temporary for them.
; It is the value in hand (STRPTR). Both keep A and DE; clobber BC. No free one is String formula too complex.
str_temp_alloc:
                call    str_room
str_push:
                ld      hl,(TEMPPT)
                ld      bc,-(TEMPBASE-2)
                add     hl,bc
                ld      hl,(TEMPPT)
                jp      c,err_formula
                push    hl
                call    sst_put
                ld      (TEMPPT),hl
                pop     hl
                ld      (STRPTR),hl
                ret

; --- op_rel2: FACTYP := 2; DE := -1 when the relation A (1 <, 2 =, 4 >) is one of those asked for in C, else 0.
; Clobbers A, B. A comparison's op_int, op_dbl or str_cmp_bits returns here.
op_rel2:
                ld      b,a
                call    set_factyp2
                ld      a,b
                ld      de,0
                and     c
                ret     z
                dec     de
                ret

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
