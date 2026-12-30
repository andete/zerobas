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

; --- brom_set: map the cartridge into page 2, and point at its program -------------
; Returns at once without one.
brom_set:
                call    brom_find
                ret     z
                ld      h,$80
                call    ENASLT              ; page 2 := the cartridge, for good
                ei
                ld      hl,($8008)          ; its TEXT word
                inc     hl
                ld      (TXTTAB),hl         ; the program starts at TEXT + 1
                ld      a,h
                ld      (BASROM),a          ; not 0: CTRL+STOP and STOP do nothing from here on, also after the program
                ld      hl,$C000            ; as on the references (measured)
                ld      (VARTAB),hl
                ret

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

; et_put: the packed text at HL, written out at DE. A byte below a space is a word of et_words, a keyword's token the keyword.
et_put:
                ld      a,(hl)
                inc     hl
                or      a
                ret     z
                jp      m,et_kw
                cp      ' '
                jr      c,et_word
                ld      (de),a
                inc     de
                jr      et_put
et_kw:
                call    kw_text
                jr      et_put
et_word:
                push    hl
                ld      hl,et_words
                call    et_find
                call    et_put
                pop     hl
                jr      et_put

; --- ex_restore: RESTORE [<line>] --------------------------------------------
; Set the DATA position to the program start, or to a given line. The optional
; line arrives as the $0E line-number reference (branch_lineno tokenises it).
ex_restore:
                jr      z,ers_bare
                cp      LINENO_TOKEN        ; not $0D: the VG-8020 raises 8 for a RESTORE pointer
                ld      bc,0                ; anything else (`RESTORE X`) is line 0, as on the references
                call    z,lref_bc           ; BC = the line
                push    hl                  ; keep the exec cursor
                call    goto_find
                jr      restore_done
ers_bare:
                push    hl
                ld      hl,(TXTTAB)          ; HL = the program start
restore_done:
                dec     hl                  ; the zero in front of the line: READ searches from there
                ld      (DATPTR),hl
                pop     hl
                ret

                include "basic/screen.asm"
repl_out:
                call    lpt_flush
                call    file_close0         ; an error in SAVE or LOAD has left its file open
                jp      scr_plain           ; the prompt and any output go to the screen

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    7
                include "basic/circle.asm"
MCL_PART        defl    36
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    5
                include "basic/circle.asm"
MCL_PART        defl    29
                include "basic/mcl.asm"
MCL_PART        defl    18
                include "basic/mcl.asm"
    ENDIF
