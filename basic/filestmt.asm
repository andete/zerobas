; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; filestmt.asm -- OPEN, CLOSE, MAXFILES, SAVE, LOAD, MERGE and RUN "file", and the one routine that opens a file of any kind.
;
; SAVE is an open, a LIST and a close. LOAD, MERGE and RUN of a text open file 0 and go to the prompt, which takes its lines from
; the file (basic/repl.asm). A program saved as numbers and tokens is the disk ROM's own (H.BINS, H.BINL).
;
; CLEAN-ROOM: own code. The hooks, their registers and their order were measured on the VG-8020 and the NMS 8250
; (evidence/fileflow_probe.py and .out).

; exec_stmt's: a STOP or CTRL-STOP was pressed
es_bl:
                call    skipsp_test         ; CONT goes on at the separator, past the blanks before it
                call    iscntc
                jp      es_next             ; no trap test at this boundary

; AND OR XOR EQV IMP MOD \, C = the id
cl_red_int:
                push    bc
                call    fac_to_int_strict ; DE = the right operand; FACTYP := 2
                pop     bc
                ld      a,c
                ld      b,0
                ld      hl,cl_leaf-16
                add     hl,bc
                add     hl,bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the leaf
                pop     hl                  ; HL = the left operand
                cp      MOD_TOKEN-GT_TOKEN
                jp      c,lg_apply
                push    bc
                ex      de,hl               ; DE = the dividend, HL = the divisor
                ret                         ; to signed_mod or signed_div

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

; fn_fpos -- FPOS(n), DE = n. Only a cartridge's file has an answer: a built-in device is Illegal function call, and
; a disk's file, a closed one and file 0 are Internal error, after the hook. Evidence: evidence/devcart_probe.py.
fn_fpos:
                add     a,a
                call    H_SAVD
                call    get_byte2
                ld      a,d
                or      e
                call    nz,fch_check        ; 5 / 52
                ld      a,e
                call    ms_blk              ; HL = the block, Z = closed
                jr      z,fps_hook
                ld      c,2                 ; ext_fn asks 18 - C
                call    ext_fn
fps_hook:
                ld      (DAC+2),de          ; the number in DAC, as LOF and LOC have it
                call    set_factyp2
                call    H_FPOS
                ld      a,51                ; Internal error
                jp      raise_error

; The empty program above BOTTOM, which a cartridge's INIT raises to keep RAM for itself. No H.STKE yet: it comes after the banner.
; Evidence: probes/basic/basic_probe_cartclaim.py.
boot_prog:
                ld      hl,(BOTTOM)
                ld      (hl),0              ; the 0 before the first line
                inc     hl
                ld      (TXTTAB),hl         ; new_prog_quiet keeps the base it finds
new_prog_quiet:
                xor     a
                ld      h,a                 ; A = 0
                ld      l,a
                ld      (OLDTXT),hl         ; NEW wipes the program -> no CONT resume
                ld      (TRACEFLAG),a       ; NEW is the only thing that clears TRON
                ld      (PTRFLG),a          ; no line addresses in an empty program
                ; The base is TXTTAB as it stands: a program may have moved it
                ; (`POKE &HF677,&HC0:POKE &HC000,0:NEW` puts the program at $C001).
                ; The cold start seeds $8001.
                ld      hl,(TXTTAB)
                ld      (hl),a              ; $0000 end marker at the base (A = 0)
                inc     hl
                ld      (hl),a
                inc     hl
                ld      (VARTAB),hl
                jp      vars_reset          ; rebase the scalar and array regions

; --- ev_f_play: the PLAY(n) FUNCTION ---------------------------------------
; `PLAY(n)` reports the background-queue state; a different surface from the PLAY
; statement. Measured on both references (docs/spec-basic-playfn.md):
;
;   PLAY(0)   -1 iff ANY of the three voices is still sounding, else 0
;   PLAY(1..3)  -1 iff THAT voice is, else 0
;   PLAY(4), PLAY(-1)               ERR 5
;   the argument truncates toward zero: PLAY(2.7) reads voice 2, PLAY(3.7) reads voice 3
;
; The state is already maintained: playsvc.asm's H.TIMI servicer clears each voice's
; MUSICF bit at OP_END, so MUSICF's bits 0/1/2 (voices A/B/C) are the answer.
; The mask is a table, not a shift loop, because n=0 means all three voices.
ev_f_play:
                rst     $10                 ; past the PLAY token
                call    g8_open_paren       ; DE = n, HL past ')'; ERR 13 on a string
                push    hl                  ; [the text]
                ld      a,$FC               ; 0..3: only the low two bits may be set
                call    gfx_chk_dom         ; A = E; ERR 5 (err_illegal = err_illegal) if not
                ld      hl,pl_fn_mask
                add     hl,de               ; D is 0, checked above
                ld      a,(hl)
                ld      hl,MUSICF
                and     (hl)                ; the voices asked about that are sounding
                add     a,255               ; CF iff any of them is
                sbc     a,a                 ; $FF (playing) / $00 (idle)
                ld      e,a
                ld      d,a                 ; DE = -1 / 0, set_factyp2's convention
                pop     hl
                jp      set_factyp2

                include "basic/numwrite.asm"
; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    49
                include "basic/mcl.asm"
MCL_PART        defl    5
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    51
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
