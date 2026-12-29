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

; --- relop_bit: A = token -> CF set & B = relation bit, else CF clear -------
; '<' -> 1 (less), '=' -> 2 (equal), '>' -> 4 (greater). --- relop_id: A = the token - GT_TOKEN, one of the three.
relop_bit:
                sub     GT_TOKEN
                cp      3
                ret     nc
relop_id:
                ld      b,a
                inc     b
                ld      a,8
rb_down:
                rrca
                djnz    rb_down
                ld      b,a
                scf
                ret

; --- cmp16_bits: signed compare HL(lhs) vs DE(rhs) -> A = 1/2/4 -------------
; 1 = lhs<rhs, 2 = equal, 4 = lhs>rhs. Clobbers A, HL, flags (DE preserved).
;
; Lives in basic/float-arith.asm (page-0 low region), so the page-0 float core can reach it
; while main-ROM page 1 is switched out; callers here resolve to it by label.

; --- for_push: the value in hand onto the stack in the loop's type, 2 or 8 bytes. Out: A = its sign in bit 7, Z = it is 0,
; HL = the text behind it. Clobbers BC, DE.
for_push:
                call    for_type
                cp      2
                jr      z,fpu_int
                call    vsf_float_coerce    ; a single variable's loop: the limit and the step are rounded to a single too
                call    dac_dbl
                pop     bc
                ld      hl,DAC+7
                ld      a,4
fpu_lp:
                ld      d,(hl)
                dec     hl
                ld      e,(hl)
                dec     hl
                push    de
                dec     a
                jr      nz,fpu_lp
                or      e                   ; the lead byte: 0, or the sign in bit 7
                jr      fpu_end
fpu_int:
                call    fac_to_int_strict
                pop     bc
                push    de
                ld      a,d
                or      e
                ld      a,d
fpu_end:
                push    bc
                ld      hl,(TEMP2)
                ret

; list_all: the whole program, for SAVE ,A.
list_all:
                ld      hl,(TXTTAB)         ; the program's start (a cartridge's is TEXT+1)
                ld      bc,$FFFF
; --- list_walk: the lines from HL on up to number BC, each as its number, a blank, its text and CR LF, through pchar: on the screen for
; LIST, on the printer for LLIST (PRTFLG), into file 0 for SAVE ,A (PTRFIL).
list_walk:
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      a,d
                or      e
                ret     z                   ; the program's end
                call    isflio              ; its hook, as on the references
                push    de                  ; [the next line]
                push    bc                  ; [the last number]
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      a,c
                sub     e
                ld      a,b
                sbc     a,d
                jr      c,lst_stop          ; the lines stand in order
                push    hl                  ; [its text]
                ; `.` is the last line listed, by LIST and by SAVE ,A (docs/spec-basic-dotline.md, 2; measured on the CF-3300).
                ld      (DOT),de
                call    list_num
                ld      a,' '
                rst     $18
                pop     hl
                call    list_body
                call    text_line           ; the text is no string for the hooks, only the number is
                pop     bc
                pop     hl
                jr      list_walk
lst_stop:
                pop     bc
                pop     de
                ret

din_len:
                ld      bc,din_out
                push    bc                  ; where the handler returns
                cp      6
                jr      z,din_lof
                jr      nc,din_loc
                call    H_EOF
                ret                         ; unclaimed: to din_out
din_lof:
                call    H_LOF
                ret
din_loc:
                call    H_LOC
                ret

; --- ex_next: NEXT [<variable>[,<variable>]...] ----------------------------------
; A loop is found by the address of its variable, so an array element matches none, though
; its subscript is worked out: `NEXT A(99)` is Subscript out of range. A variable that does
; not exist is made, as any other target. The search goes up from SAVSTK, the newest frame,
; as long as the frames are FORs: the innermost GOSUB ends it. The loops inside the one found are closed; if none is, all stay.
; `NEXT B,A` is `NEXT B : NEXT A`; the comma is read only when B's loop has ended.
ex_next:
                jr      nz,nx_item
                call    nx_first            ; no variable: the newest loop
                jr      nx_have
nx_comma:
                dec     hl
                rst     $10
                ld      de,0                ; `NEXT B,`: matches none
                jr      z,nx_find
nx_item:
                call    ptr_named           ; DE = the variable's value
nx_find:                                    ; DE = the variable's value, HL = the cursor
                call    nx_first
nx_scan:
                push    hl
                call    pu_deref_body       ; the address of its variable's value
                rst     $20
                pop     hl
                jr      z,nx_found
                ld      bc,FOR_FRAME
                add     hl,bc
                call    nx_more
                jr      nx_scan

; nx_first: the cursor HL waits in TEMP, as on the references; HL = the newest frame, checked as nx_more does. Keeps BC, DE.
; nx_more: back if a FOR frame is at HL, else NEXT without FOR. Keeps BC, DE, HL.
nx_first:
                ld      (TEMP),hl
                ld      hl,(SAVSTK)
nx_more:
                ld      a,(hl)
                cp      FOR_TOKEN
                ret     z
                ld      a,1
                jp      raise_error

; HL = the frame. Its fields are read in their order.
nx_found:
                ld      (SAVSTK),hl
nx_have:
                ld      (hl),0              ; while the variable is counted on, the frame is no loop: after an Overflow the originals find
                inc     hl                  ; neither it nor what is under it, though it keeps its space
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the variable's value
                inc     hl
                ld      b,(hl)              ; B = what ends the loop
                inc     hl
                ld      a,(hl)              ; A = the type
                inc     hl
                push    bc                  ; [what ends it]
                cp      2
                jr      nz,nx_real
                ld      bc,FOR_INT
                add     hl,bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the step
                inc     hl
                push    hl                  ; [the limit]
                ex      de,hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ex      de,hl
                or      a
                adc     hl,bc
                jp      pe,err_overflow     ; past the integers: nothing is stored
                ex      de,hl
                ld      (hl),d
                dec     hl
                ld      (hl),e
                pop     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the limit
                inc     hl
                push    hl                  ; [the line]
                ex      de,hl
                ld      d,b
                ld      e,c
                call    cmp16_bits
                jr      nx_test
nx_real:
                push    af
                push    de
                call    ld_arg              ; ARG := the step
                pop     de
                pop     af
                push    hl                  ; [the limit]
                push    af
                push    de
                ex      de,hl
                ld      bc,DAC
                call    opd_dbl             ; DAC := the variable
                call    fp_add
                pop     de
                pop     af
                push    af
                push    de
                cp      8
                jr      z,nx_put
                ld      hl,DAC              ; a single: the digits past the sixth are cut off, not rounded, as on the originals
                call    dbl_tail
nx_put:
                pop     de
                pop     bc
                ld      c,b                 ; 4 or 8, its size too
                ld      b,0
                ld      hl,DAC
                ldir
                pop     hl
                call    ld_arg              ; ARG := the limit
                push    hl                  ; [the line]
                call    fp_cmp
nx_test:                                    ; A = 1 / 2 / 4: the variable <, =, > the limit
                pop     hl
                pop     bc
                cp      b
                jr      z,nx_end
                ex      de,hl
                ld      hl,(SAVSTK)
                ld      (hl),FOR_TOKEN
                ex      de,hl
                ld      e,(hl)              ; on with the body
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      (CURLIN),de
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                jp      go_stmt
nx_end:
                ld      de,4                ; the loop is over: its frame goes
                add     hl,de
                ld      (SAVSTK),hl
                ld      hl,(TEMP)
                call    skip_comma
                jp      z,nx_comma
                jp      go_stmt

; runc_reset: H.RUNC first.
runc_reset:
                call    hrunc
; run_reset: what RUN does before the first line, and before RUN <lineno> looks for its line.
run_reset:
                ; RUN closes every open file first, as CLEAR, NEW, LOAD, DELETE, END and a typed line do;
                ; RENUM does not (evidence/devcart_probe.py). clear_vars closes them.
                call    clear_vars
oneflg_0:
                xor     a
                ld      (ONEFLG),a          ; not inside a handler
                ret

; --- skip_stmt_tail: advance HL to this statement's ':' or EOL --------------
; `GOSUB <line> ZZ` is accepted and the tail is never executed; the resume point is
; after the statement (not after the line): `GOSUB 100 ZZ:A=A+10` still runs the
; `:` statement.
; It preserves BC because BC is the branch target (req_lineno returns
; the target line there), and tok_skip_to takes its terminator in C.
;   in:  HL -> the rest of the statement.   out: HL on ':' or the 0 terminator.
;   clobbers A (tok_skip's own; HL is the point).
; Evidence: `GOSUB <line> ZZ` is accepted on both references.
skip_stmt_tail:
                push    bc
                ld      c,COLON
                call    tok_skip_to
                pop     bc
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    2
                include "basic/circle.asm"
    ELSE
MCL_PART        defl    50
                include "basic/mcl.asm"
MCL_PART        defl    52
                include "basic/mcl.asm"
MCL_PART        defl    23
                include "basic/mcl.asm"
MCL_PART        defl    36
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
