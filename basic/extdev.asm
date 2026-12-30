; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; extdev.asm -- devices of cartridges: OPEN "NAME:" and the statements on such a file.
;
; A ROM with a DEVICE word in its header (bit 6 of its SLTATR entry) is asked whether a name is its own: the word at
; $4006 or $8006 is called in its slot with A = $FF and the name, upper case and 0-terminated, in PROCNM. CF = 1: no.
; CF = 0: A = the device's number, 0 to 3. The file's block then has at +4
;
;   the place of the ROM in SLTATR * 4 + the number          $44 .. $FB
;
; where a disk file has its drive (0 .. 8) and BASIC's own devices $FC and up. A cartridge's file goes the way of a disk file, and blk_ext tells them apart where the disk ROM's
; hook would be called. The handler is called with HL = the block, DEVICE = the number and A = what is asked:
;
;    0  OPEN: E = 1 INPUT, 2 OUTPUT, 4 neither, 8 APPEND; D = the value at +4. It sets PTRFIL and the block's mode
;    2  CLOSE                       6  write the byte in C
;    4  GET (B = 0) or PUT ($80):   8  read a byte into A; CF = 1: the end
;       DE = the text after the    10, 12, 14, 16  LOC, LOF, EOF, FPOS: the value in DAC, its type in VALTYP
;       file number; HL past it    18  take back the byte in C
;
; Clean-room: the header's word and the function numbers are the MSX2 Technical Handbook's; the registers, the order of
; the calls and the block's bytes were measured on the VG-8020 and the CF-3300 with a cartridge of our own
; (evidence/devcart_probe.py). See basic/PROVENANCE.md.


; lh_jphl -- the loaded code of a BLOAD ,R (basic/tapefile.asm), with the registers it gets on every generation.
; Evidence: evidence/tapestart_probe.out.
lh_jphl:
                ld      bc,0
                ld      de,7
                ld      a,b
                add     a,b                 ; F = $40
                jp      (hl)
; --- newstt ($4601): the next statement, for code outside BASIC -------------------
; A Disk BASIC handler leaves a statement by SP := (SAVSTK), HL := past the statement (its ':' or the line's end), `jp $4601`
; (measured on the VG-8020). The address and contract are the MSX2 Technical Handbook's (ch.2); the code is our own.
; Such code may have loaded a program first (a disk ROM's H.BINL sets VARTAB and has the lines relinked at $4253). Then the statement
; runs, and what follows it in memory, a typed line's too.
; Evidence: evidence/AE_fbsavstk_vg.out.
newstt_go:
                push    hl
                ld      hl,(ARYTAB)
                ld      de,(VARTAB)
                rst     $20
                call    c,relink            ; one that left that out: the variables still begin inside its text
                pop     hl
                jp      exec_stmt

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

                include "basic/numwrite.asm"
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
                jp      pu_scan
pu_string:
                dec     b
pu_width:
                jp      pu_field

; --- print_in_line: " in <HL>", or nothing if HL is $FFFF, a typed line; the prompt opens the new line ---
; in: HL = CURLIN (a break) or ERRLIN (an error). Clobbers A, BC, DE, HL.
print_in_line:
                ld      a,h
                and     l
                inc     a
                ret     z
pil_say:
                push    hl
                ld      hl,in_msg
                call    print_string        ; " in "
                pop     hl
                jp      ln_div_entry
print_in_hl:                                ; " in <HL>" + CRLF: RENUM's report
                call    pil_say
                jp      print_crlf

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
CIRCLE_PART     defl    4
                include "basic/circle.asm"
    ELSE
MCL_PART        defl    19
                include "basic/mcl.asm"
MCL_PART        defl    2
                include "basic/mcl.asm"
    ENDIF
; slt_word -- HL = an entry of SLTATR, A = 4 or 6: IX = that word of the ROM's header, IYh = its slot, for CALSLT.
slt_word:
                push    af
                call    slt_slot
                ld      b,a
                pop     af
                ld      l,a
                ld      a,b
                call    search_roms_read    ; DE = the word; A is kept
                push    de
                pop     ix
                push    af
                pop     iy
                ret

; ext_call -- the handler of the file whose block is at HL: A = the function, C, B, DE as it wants them. Out: what
; it returns; IX and IY are lost. PTRFIL is the block while a byte goes or comes or the file is closed, as in MS-BASIC, and what
; it was after that. For GRP:, CRT:, LPT: and CAS: it is H.GEND that is called, with the same registers. An extension that drops one word has
; done it; else BASIC does it: OPEN sets the mode, CLOSE has nothing to do, a byte is printed, and the rest is an error.
; Evidence: evidence/devhook_probe.out.
ext_call:
                ld      ix,(PTRFIL)
                push    ix                  ; [PTRFIL]
                push    af
                or      a
                jr      z,exc_ptr
                sub     10
                cp      8
                jr      c,exc_ptr           ; LOC .. FPOS
                ld      (PTRFIL),hl
exc_ptr:
                call    blk_dev             ; its number + 4, so the same low two bits, and the rest one more
                jr      c,exc_own
                push    bc
                push    de
                push    hl
                ld      b,a
                and     3
                ld      (DEVICE),a
                ld      a,b
                rrca
                rrca
                and     $3F
                add     a,(low SLTATR) - 1  ; slt_slot looks at L only
                ld      l,a
    IF DEFINED MSX2_BASIC
                push    hl
                call    slt_slot
                ld      hl,EXBRSA
                cp      (hl)
                pop     hl
                jr      z,exc_ramdisk
    ENDIF
                ld      a,6
                call    slt_word
                pop     hl
                pop     de
                pop     bc
                pop     af
                call    CALSLT
exc_end:
                ei
                pop     ix
                ld      (PTRFIL),ix
                ret
    IF DEFINED MSX2_BASIC
exc_ramdisk:                                ; the sub-ROM's RAM disk: no look in the header for each byte
                pop     hl
                pop     de
                pop     bc
                pop     af
                call    exr_go
                jr      exc_end
    ENDIF
exc_own:
                pop     af
                call    exc_hook
                jr      exc_end

; gp_ext -- GET / PUT on a cartridge's file: HL = the block, [the text] [the verb].
gp_ext:
                pop     de
                pop     af
                cpl                         ; GP_VERB_GET has bit 7, GP_VERB_PUT not
                and     $80
                ld      b,a
                ld      a,4
                jp      ext_call            ; HL = the text, as the handler leaves it
