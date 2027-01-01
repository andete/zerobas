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

; --- fn_int: INT(x) -> the largest whole number not above x, of x's own type; a negative single that lost a fraction
; becomes a double, as on the references ---
fn_int:
                call    num_only
                ret     m                   ; an integer is whole already
                jp      ms_int

; --- cxt: CHRGTR for code outside BASIC, docs/bios/CHRGTR.md. A number in the text is read as a whole, as on the originals: CONSAV := the
; token, CONTYP := the type, CONLO := the value, CONTXT := the text behind it, A = the token and HL = $46E6. The ROM holds two marks there:
; CON_TOKEN gives CONSAV again, and CONX_TOKEN behind it goes on at CONTXT. BASIC's own RST $10 leaves HL on the token in the text.
cxt:
                rst     $10
                push    af
                cp      CON_TOKEN
                jr      z,cxt_con
                cp      CONX_TOKEN
                jr      z,cxt_on
                sub     OCT_TOKEN
                cp      ' '-OCT_TOKEN
                jr      c,cxt_num
                pop     af
                ret
cxt_on:
                pop     af
                ld      hl,(CONTXT)
                dec     hl
                jr      cxt
cxt_num:
                push    de
                push    bc
                ld      a,(hl)
                ld      (CONSAV),a
                push    hl
                inc     hl
                call    tsk_low
                ld      (CONTXT),hl
                pop     de
                or      a
                sbc     hl,de
                dec     hl                  ; the value's bytes: 0 for a digit, else 1, 2, 4 or 8
                ld      b,h
                ld      c,l
                ex      de,hl
                inc     hl
                ld      a,(CONSAV)
                sub     INT_DIGIT_BASE      ; a digit's value; the others write over it
                ld      de,CONLO
                ld      (de),a
                ld      a,c
                or      a
                jr      z,cxt_int
                ldir
                cp      2
                jr      nc,cxt_type
cxt_int:
                xor     a
                ld      (CONLO+1),a
                ld      a,2
cxt_type:
                ld      (CONTYP),a
                pop     bc
                pop     de
                ld      hl,con_marks
cxt_con:
                pop     af
                ld      a,(CONSAV)
                or      a
                ret

; =============================================================================
; + - * / ^ and the comparisons
; =============================================================================
; --- op_int: HL = the left operand, DE = the right one, both integers; FACTYP 2. C = the operator's id (3..7 + - * / ^,
; or $10 | the relation bits asked for). Out: the result in DE under FACTYP 2, or in DAC under 4 or 8.
; Clobbers A, B, C, DE, HL.
; Evidence: evidence/loopprof_host.out, evidence/loopprof_host.py@75c35e018.
op_int:
                ld      a,c
                sub     PLUS_TOKEN-GT_TOKEN
                jr      nz,opi_sub
                adc     hl,de               ; CF = 0
                jp      pe,opi_undo
opi_ok:
                ex      de,hl
                ret
opi_undo:                                   ; past the integers: HL = the left operand again
                or      a
                sbc     hl,de
                jp      opi_dbl
opi_sub:
                dec     a
                jr      nz,opi_mul
                sbc     hl,de               ; CF = 0
                jp      po,opi_ok
                ; -32768 on the right: the reference's result wraps (`0-cint(-32768)` is -32768,
                ; `32767-cint(-32768)` is -1), and is a double. With `+` it does not wrap.
                ; Evidence: docs/fixpoint8000-msx1-sweep.md §5.4.
                ld      a,d
                xor     $80
                or      e
                ex      de,hl
                jp      z,fac_to_dbl
                ex      de,hl
                add     hl,de               ; the left operand again
                jp      opi_dbl
opi_mul:
                dec     a
                jp      z,opi_times         ; (page 0, for IMULT)
                bit     4,c
                jp      z,opi_dbl           ; `/` and `^` work on doubles
                jp      cmp16_bits

repl_out:
                call    lpt_flush
                call    file_close0         ; an error in SAVE or LOAD has left its file open
                jp      scr_plain           ; the prompt and any output go to the screen

rp_end:
                call    H_PRGE
                call    txt_mode            ; before H.READ, as on the references; after an error or a Break it is the other way round
                call    ms_crdonz
                call    is_direct
                jp      z,repl
                ld      a,(ONEFLG)
                or      a
                ld      a,21                ; No RESUME
                jp      nz,raise_error
                ld      hl,(SAVTXT)
                call    cont_record
                jp      repl

; --- end_line_end: the run or the typed line is over ------------------------
; From any depth: to the prompt, which takes the stack back.
; Shared by END, LIST/LLIST, DELETE, RENUM and AUTO's stop.
; --- ex_new: NEW as a STATEMENT, not just a direct-mode command --------------
; NEW erases the program AND stops (as the VG-8020): `10 PRINT"[A]":NEW` / `20 LIST`
; prints `[A]` then `Ok` with no listing. Otherwise `exec` would walk a
; program that no longer exists. Sited immediately above `end_line_end` so the stop
; is a fall-through.
; Evidence: evidence/kwdrain_newdefect.py@75c35e018.
                                            ; (ex_new and the end_line_end it falls
                                            ; into live in basic/files.asm in the
                                            ; shipping build)

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    7
                include "basic/circle.asm"
CIRCLE_PART     defl    3
                include "basic/circle.asm"
    ELSE
CIRCLE_PART     defl    7
                include "basic/circle.asm"
MCL_PART        defl    21
                include "basic/mcl.asm"
    ENDIF
