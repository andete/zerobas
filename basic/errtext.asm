; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; errtext.asm -- the texts of the errors, one list, and the walk that finds one.
; The list, its order and the hook are as on the reference machines: a code past the list, 26 to 49 and 60 up, has
; the text of 23. The disk ROM's codes, 60 to 71, print through H.ERRP. Without a disk ROM the MSX2 has texts for six of them.
; CLEAN-ROOM: our own code. The texts were read off the reference's screen (`ERROR n`), the hook's registers
; measured at the hook. Evidence: evidence/errtext_probe.py, docs/msgexact-msx1-characterization.md.

; The words that come back in the texts, by their place in et_words.
EW_ERROR        equ     1
EW_OUTOF        equ     2
EW_WITHOUT      equ     3
EW_VERFLOW      equ     4
EW_ILE          equ     5
EW_TRING        equ     6
EW_UNDEFINED    equ     7
EW_FUNCTION     equ     8
EW_BADFILE      equ     9
EW_FILENOT      equ     10
EW_IRECT        equ     11
EW_UMBER        equ     12
EW_ER           equ     13
EW_T            equ     14
EW_IN           equ     15
EW_AL           equ     16
EW_LE           equ     17
EW_ILLEGAL      equ     18

; NLONLY is a published cell: bit 7 leaves all files open (LOAD and RUN with ,R), bit 0 file 0 (a load is going on).
; Evidence: evidence/nlonly_probe.out.
; fch_close_all -- close every open channel (flushing OUTPUT ones), unless NLONLY says not to; bare CLOSE enters at fch_close_any. Used by bare
; CLOSE and by MAXFILES (which reinitialises the channel table). Guard HL caller-
; side (CALSLT). Clobbers everything.
fch_close_all:
                ld      a,(NLONLY)
                rla
                ret     c
fch_close_any:
                ld      a,(MAXF)            ; from the last down to 1, as on the references: that is the order in which their last sectors
fcla_lp:                                    ; get a place on the disk. Evidence: evidence/closeorder_probe.out.
                or      a
                jr      nz,fcla_one
                ld      a,(NLONLY)
                rra
                ret     c                   ; file 0 is being loaded, and PTRFIL stays: a LOAD in ASCII stores a line and reads on
                xor     a
                jp      fch_do_close_ch
fcla_one:
                push    af
                call    fch_do_close_ch
                pop     af
                dec     a
                jp      p,fcla_lp
                ret

; --- KILL "name" -- delete a file -------------------------------------------
; The body is `hk_kill` in disk.rom, reached through H_KILL. The hook is called the
; way MS-BASIC does: HL = the text past the token, A = its first byte (CHRGTR's).
; The disk ROM does the rest: the names (FRMEVL / FRESTR), the errors (ERROR), the
; exit (NEWSTT). A claimed cell never returns here; an unclaimed one is a bare `ret`,
; so with no disk ROM the verb answers ERR 5 before any filename is evaluated.
; See basic/PROVENANCE.md §KILL.
; --- NAME "old" AS "new" -- rename a file -----------------------------------
; The body is `hk_name` in disk/kernel.asm, reached through H_NAME, with the same
; hook protocol as KILL. The disk ROM looks the OLD file up first, then evaluates
; the NEW name (`NAME"X.DAT"AS 5` is ERR 53 with the old file absent, ERR 13 with it
; present; docs/spec-basic-dkname.md). See basic/PROVENANCE.md §NAME.
; Evidence: evidence/nameexist_probe.py@75c35e018, evidence/sweep_tranche65.py@75c35e018.

; file_line -- a line of the text in file 0 into LINEBUF, and into the program. A line that is too long goes on as another one. At the end
; the file is closed, and FILNAM's first byte says whether the program runs.
file_line:
                call    H_DSKC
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
                jp      repl_quiet
fll_end:
                ld      a,l
                cp      low LINEBUF
                jr      z,fll_close
                call    fll_store           ; the last line has no Return
                call    H_MAIN
fll_close:
                xor     a
                call    fch_do_close_ch
                call    scr_plain           ; no file is in use any more
                ld      hl,NLONLY           ; ,R: the clearing before the run leaves the other files open
                res     0,(hl)
                ld      a,(FILNAM)
                or      a
                jp      nz,run_prog
                jp      repl

; math_const: HL := the address of number A; 0..2 are the passing doubles. Clobbers DE.
math_const:
                ld      l,a
                ld      h,0
                add     hl,hl
                add     hl,hl
                add     hl,hl
                ld      de,MATH_T
                cp      M_X+1
                jr      c,mc_add
                ld      de,MATH_K - 8*(M_X+1)
mc_add:
                add     hl,de
                ret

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

; HL = a descriptor: if its bytes lie between DE and BC it is the best so far. HL ends behind it.
sgc_see:
                ld      a,(hl)
                inc     hl
                or      a
                ld      a,(hl)
                inc     hl
                jr      z,sgcs_next          ; an empty one has no bytes
                push    hl
                ld      h,(hl)
                ld      l,a
                rst     $20
                jr      c,sgcs_no
                push    hl
                or      a
                sbc     hl,bc
                pop     hl
                jr      nc,sgcs_no
                ex      de,hl
                pop     ix
                push    ix
sgcs_no:
                pop     hl
sgcs_next:
                inc     hl
                ret

; out_of_memory: every Out of memory a statement or an expression runs into, as on the
; VG-8020: the stack of FOR, GOSUB and trap records is emptied, so a trapped one leaves the
; handler room to work in, and a RETURN there is `RETURN without GOSUB`. A typed ERROR 7 and
; Out of string space empty nothing. Evidence: probes/basic/basic_probe_memedge.py.
out_of_memory:
                call    ctl_reset
                ld      a,ERRNO_OOM
                jp      raise_error

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    39
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    51
                include "basic/mcl.asm"
    ENDIF
