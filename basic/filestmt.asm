; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

; ext_ask -- each ROM with a DEVICE word, in slot order: is the name in PROCNM yours? CF = 1: A = the block's value.
ext_ask:
                ld      hl,SLTATR
exk_lp:
                bit     6,(hl)
                jr      z,exk_next
                push    hl
                ld      a,6
                call    slt_word
                ld      a,$FF
                call    CALSLT
                ei
                pop     hl
                jr      c,exk_next
                and     3
                ld      (DEVICE),a
                ld      e,a
                ld      a,l
                sub     low SLTATR
                add     a,a
                add     a,a
                add     a,e
                scf
                ret
exk_next:
                inc     hl
                ld      a,l
                cp      low (SLTATR + 64)
                jr      nz,exk_lp
                ret                         ; CF = 0

; isc_slow -- ISCNTC and CKCNTC, and the run loop between two statements, with INTFLG not 0 (iscntc, basic/biosfnk.asm, is the
; front). 3 is CTRL-STOP: the break below. Anything else is STOP: the pause, which another STOP ends, and then A = 4 and INTFLG 0, or
; CTRL-STOP, and then the break. BC, DE, HL kept; interrupts on.
; Evidence: evidence/stopinput_a.out, evidence/brkcont_probe.out.
isc_slow:
                cp      3
                call    nz,stop_pause       ; A = 4 (resumed, INTFLG 0) or 3 (CTRL-STOP)
                cp      3
                ret     nz
                jp      rp_break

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

; sav_tokens -- SAVE to a disk: file 0 opened with mode $80, then H.BINS writes and closes it (it drops its return word and returns to
; the one under it). D = the device, HL = the text, which H.BINS gets as well.
sav_tokens:
                ld      e,$80
                call    file_open0
                push    hl
                ld      bc,stk_back
                push    bc
                call    H_BINS
                pop     bc                  ; unclaimed: the continuation is still stacked
stk_back:
                ei
                pop     hl
                ret
; (sav_tokens belongs with basic/filestmt.asm; it sits here for room.)

                include "basic/numwrite.asm"
; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    22
                include "basic/mcl.asm"
MCL_PART        defl    50
                include "basic/mcl.asm"
MCL_PART        defl    3
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    14
                include "basic/mcl.asm"
MCL_PART        defl    2
                include "basic/mcl.asm"
MCL_PART        defl    43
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
                call    H_LIST
                call    list_all
                xor     a
                call    fch_do_close_ch     ; the prompt's own close of file 0 would drop the last record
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
