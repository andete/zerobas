; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; basicrom.asm -- a BASIC program cartridge runs at boot.
; The published MSX cartridge header is `AB` at the ROM's start, then the INIT,
; STATEMENT, DEVICE and TEXT words; a non-zero TEXT is a tokenised BASIC program
; that BASIC runs at boot. Measured on the VG-8020 with our own
; synthetic cartridge (evidence/basicrom_synth.out) and with Vampier's report,
; 3D Golf Simulation (evidence/basicrom_golf.out, run, never decoded):
;   * the cartridge stays mapped in PAGE 2 for good;
;   * TXTTAB = TEXT + 1 (the program's first line; TEXT holds its 0 byte);
;   * the variables start at $C000 (VARTAB), the first byte past the ROM;
;   * BASROM = the high byte of TXTTAB, and stays that after the program has ended (probes/basic/basic_probe_startprogs.py);
;   * it runs in the screen it finds, without the title and the function-key line: SCREEN 1 at WIDTH 29 as the BIOS
;     leaves it, or the start-up screen when there is a disk ROM; at END the prompt follows, the program still
;     LIST-able from the ROM.
; Clean-room: the header layout is the published cartridge format; the rest is
; black-box measurement. No reference ROM byte read. See basic/PROVENANCE.md.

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

; --- ex_def: DEF USR[n] = <addr> -------------------------------------------
; HL -> the DEF token. `DEF USR` (USR is its own token, $DD) stores a machine-code
; vector; the DEF<type> verbs have their own tokens ($AB..$AE) and dispatch to
; ex_deftype. Anything after DEF that is not FN or USR is a syntax error. On success
; continues the line.
ex_def:
                cp      FN_TOKEN            ; DEF FN -> basic/deffn.asm
                jp      z,ex_deffn
                rst     $08                 ; DEF USR -> machine-code vector
                db      USR_TOKEN
                call    usr_index           ; A = vector index 0..9 (HL advanced)
                push    af
                dec     hl
                rst     $10
                rst     $08
                db      EQ_TOKEN
                call    eval_addr           ; POKE's address reader: Overflow outside
                                            ; -32768..65535, raised before the store
                pop     af                  ; A = index
                push    hl                  ; guard cursor across the store
                call    usr_setslot         ; USRTAB[index] = DE
                pop     hl
                ret                         ; continue the line

ex_print_using:
                inc     hl                      ; past USING
                call    req_operand
                call    str_eval
                rst     $08
                db      ';'
                push    hl
                ld      hl,(STRPTR)
                ex      (sp),hl                 ; [the format]
                xor     a
                push    af                      ; [the format][state]
pu_again:
                push    hl                      ; [the format][state][cursor]
                ld      b,0
pu_resume:                                      ; B = what is left of the format, 0 for all of it
                ld      hl,4
                add     hl,sp
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ld      a,b
                or      a
                ld      a,(hl)                  ; its length
                jr      nz,pu_from
                ld      b,a
pu_from:
                sub     b
                call    pu_deref_body
                add     a,l
                ld      l,a
                jr      nc,pu_scan
                inc     h
pu_scan:
                ld      a,b
                or      a
                jp      z,pu_end
                push    hl
                push    bc
; A number's field? D = num_fmt's format, E and C = its columns and places, B = what is left.
                ld      de,$8000
                ld      c,e
                ld      a,(hl)
                cp      '+'
                jr      nz,pu_first
                ld      de,$8801
                call    pu_next
pu_first:
                cp      '#'
                jr      z,pu_digits
                cp      '.'
                jr      nz,pu_twice
                call    pu_next                 ; .#
                cp      '#'
                jr      nz,pu_nonumber
                inc     c
                jr      pu_places
pu_twice:                                       ; ** $$ **$
                cp      '*'
                jr      z,pu_star
                cp      PU_CURRENCY
                jr      nz,pu_nonumber
                call    pu_next
                cp      PU_CURRENCY
                jr      nz,pu_nonumber
                inc     e
                jr      pu_dollar
pu_star:
                call    pu_next
                cp      '*'
                jr      nz,pu_nonumber
                set     5,d
                inc     e
                inc     e
                call    pu_next
                cp      PU_CURRENCY
                jr      nz,pu_columns
pu_dollar:
                set     4,d
                jr      pu_digits
pu_comma:
                set     6,d
pu_digits:
                inc     e
                call    pu_next
pu_columns:
                cp      '#'
                jr      z,pu_digits
                cp      ','
                jr      z,pu_comma
                cp      '.'
                jr      nz,pu_carets
pu_places:
                inc     c
                call    pu_next
                cp      '#'
                jr      z,pu_places
pu_carets:                                      ; ^^^^
                push    hl
                push    bc
                ld      c,4
pu_caretlp:
                cp      '^'
                jr      nz,pu_nocarets
                call    pu_next
                dec     c
                jr      nz,pu_caretlp
                ex      (sp),hl
                ld      c,l                     ; the places again
                pop     hl
                pop     af
                inc     d
                jr      pu_sign
pu_nocarets:
                pop     bc
                pop     hl
pu_sign:                                        ; a sign behind, if there is none in front
                bit     3,d
                jr      nz,pu_width
                call    pu_char
                cp      '-'
                jr      z,pu_behind
                cp      '+'
                jr      nz,pu_width
                set     3,d
pu_behind:
                set     2,d
                dec     b
                jr      pu_width
pu_nonumber:
                pop     bc
                pop     hl
                push    hl
                push    bc
                ld      a,(hl)
                ld      de,1                    ; D = 0: a string, E = its columns
                cp      '!'
                jr      z,pu_string
                dec     e                       ; 0: as long as it is
                cp      PU_WHOLE
                jr      z,pu_string
                cp      PU_FIELD
                jr      nz,pu_literal
pu_blanks:
                inc     e
                call    pu_next
                cp      ' '
                jr      z,pu_blanks
                inc     e
                cp      PU_FIELD
                jr      z,pu_string
pu_literal:
                pop     bc
                pop     hl
                ld      a,(hl)
                rst     $18
                inc     hl
                dec     b
    IF MODEL_MSX = MODEL_MSXTR
                jp      pu_half                 ; in the kanji mode with its second half
    ELSE
                jp      pu_scan
    ENDIF
pu_string:
                dec     b
pu_width:
                jp      pu_field

; skipsp_test -- skip spaces at (HL); A = the first non-space char, Z iff it is the terminator.
skipsp_test:
                dec     hl
                rst     $10
                or      a
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    19
                include "basic/mcl.asm"
    ENDIF
