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

; --- PDL(n) / PAD(n): analog input devices ------------------------------
; Evidence: docs/spec-basic-input-devices.md §9.
; Thin wrappers over C-BIOS's GTPDL ($00DE) / GTPAD ($00DB), which keep no register.
fn_pdl:                                     ; PDL(n): 0..255 paddle dial position
                ld      b,13                ; 1..12
                call    fn_max
                or      a
                jp      z,err_illegal
                call    GTPDL
                jp      ev_ret_e

; --- err_text: HL = the text of the error in ERRFLG, which ends in a 0 ---
; H.ERRP gets E = the code and HL = the 0 in front of the list. Its handler may change both: the text printed is
; then number E, from 1, behind the 0 it leaves HL at; a text in RAM is printed as it is. The list is packed (et_put), and the text
; comes back written out in the line buffer, where the disk ROM puts its own. Clobbers A, B, DE.
err_text:
                ld      a,(ERRFLG)
                ld      e,a
                ld      hl,err_texts
                call    H_ERRP
                ld      a,e
                cp      26
                jr      c,et_go
                cp      60
                jr      nc,et_none
                cp      50
                jr      nc,et_files
et_none:
    IF DEFINED MSX2_BASIC
                ld      ix,SUB_ERRTEXT      ; the RAM disk's texts are the sub-ROM's: CF = 1, HL = a copy of one in BUF
                call    $015F               ; EXTROM; else HL and E are kept
                ret     c
    ENDIF
                ld      a,23 + 24
et_files:
                sub     24                  ; 50 follows 25
et_go:
                call    et_find
                bit     7,h
                ret     nz                  ; a handler's own text, in RAM: as it is
                ld      de,BUF+$A6
                push    de
                call    et_put              ; A = 0
                ld      (de),a
                pop     hl
                ret

; --- dispatch_line: decide what to do with the freshly read LINEBUF ----------
; Called by the REPL after read_line. Leading digit -> store/replace/delete a
; numbered line; anything else -> direct execution.
; Tail-calls into a handler that returns to the REPL.
dispatch_line:
                ld      hl,LINEBUF
                call    skipsp_test
                ret     z                   ; blank line -> nothing to do, no prompt
                cp      '0'
                jr      c,dl_cmd
                cp      '9'+1
                jr      c,dl_store          ; leading digit -> numbered line
dl_cmd:
                ; direct mode: crunch the whole line and execute it now, RUN and NEW as any other
                ; docs/spec-basic-direct-ctrl.md §3: the typed line runs as a line of its own
                ; through the run loop, so GOTO, RETURN and NEXT work from it.
                call    dl_crunch           ; an error here ends the line before it starts
                xor     a
                ld      (AUTFLG),a          ; a command ends an AUTO, one that is refused does not
                ld      hl,KBFMIN           ; the `:` before the line
                push    hl
                call    H_DIRD              ; a typed line is about to run
                call    isflio              ; (no file is in use here)
                pop     hl
                ld      sp,(SAVSTK)         ; takes back room a CLEAR gave; unwinds to the REPL at end of line
                jp      es_typed
dl_store:
                call    parse_lineno        ; HL -> first digit; BC = number, HL at the
                                            ; body (parse_lineno eats the one separator
                                            ; blank itself, so no skip_spaces here)
                ; A typed line number past 65529 is refused (as both references): `Syntax error`,
                ; nothing stored, ERR reads 2. parse_lineno stops in front of the digit that would
                ; pass it, so a digit is left at HL then and only then.
                ld      a,(hl)
                sub     '0'
                cp      10
                jr      nc,dl_lnok
                call    curlin_direct
                jp      err_syntax
dl_file:                                    ; a line of a text file, HL on its number: what is left
                call    parse_lineno        ; of a number past 65529 begins the body
dl_lnok:
                push    de                  ; [the line's number]
                push    hl
                call    curlin_direct       ; an error in storing the line is a typed line's
                pop     hl
                call    tokenise            ; the rest of the line; DE = its last zero
                pop     bc
                push    de
                ld      hl,KBFMIN
                call    H_DIRD              ; the line is crunched, as for one that runs
                ; AUTLIN is the number of the next line, with or without an AUTO, as on the references. An AUTO
                ; ends where there is none, past LINENO_CEIL, and does not store a line without text.
                ; Evidence: evidence/autocells_probe.out.
                ld      hl,(AUTINC)
                add     hl,bc
                jr      c,dl_last
                ld      (AUTLIN),hl
                ld      de,-(LINENO_CEIL+1)
                add     hl,de               ; CF set = past it
dl_last:
                ld      hl,AUTFLG
                ld      a,(hl)
                jr      nc,dl_next
                ld      (hl),0
dl_next:
                pop     de
                or      a
                jr      z,dl_put            ; no AUTO: a number alone deletes the line
                ld      a,(TOKBUF)
                or      a
                ret     z
dl_put:
                jp      store_line          ; (basic/linestore.asm)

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
MCL_PART        defl    41
                include "basic/mcl.asm"
CIRCLE_PART     defl    3
                include "basic/circle.asm"
MCL_PART        defl    52
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    11
                include "basic/circle.asm"
MCL_PART        defl    21
                include "basic/mcl.asm"
MCL_PART        defl    47
                include "basic/mcl.asm"
    ENDIF
