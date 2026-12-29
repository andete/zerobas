; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, from black-box measurements: evidence/cartentry_probe.out (the addresses called with registers of our own, and
; the picture they leave). No disassembly.
;
; drawentry.asm -- the drawing routines that programs made from BASIC call at their addresses in the BASIC ROM. The colour is in
; ATRBYT, a point in BC (x) and DE (y), and LINE's other point in GXPOS and GYPOS. HL, BC and DE are kept.

; PSET. BC and DE come back as SCALXY leaves them.
fmk_back:
                ei                          ; a CALLF returns DI
                jp      usr_value

                ds      $57F5 - $, $00
gr_dot:
                push    hl
                call    GR_SCALXY           ; C-flag set iff it is on the screen
                jr      nc,gr_dot_off
                call    GR_MAPXYC
                call    GR_SETC
gr_dot_off:
                pop     hl
                ret

; LINE ,,BF
; inp_inlin / inp_qinlin -- LINE INPUT's and INPUT's typed line (basic/input.asm). Ctrl-C or Ctrl-STOP breaks and does not come back.
; With a program from a cartridge (BASROM) it counts as an empty line.
inp_inlin:
                call    INLIN
                jr      inp_brk
inp_qinlin:
                call    QINLIN
inp_brk:
                ret     nc
                ld      a,(BASROM)
                or      a
                ret     nz
                jp      isc_brk

; exc_tape -- exc_hook's for the tape: B = the function, HL = the block, C = the byte to write.
exc_tape:
                ld      a,b
                cp      8
                jp      z,cas_get           ; the next byte
                cp      6
                jp      z,ext_write
                cp      14
                jp      z,ext_eof2
                cp      2
                jp      z,ext_close
                jp      err_illegal         ; LOC, LOF, FPOS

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

                ds      $58C1 - $, $00
                ld      a,2
                jr      de_line
; LINE
; --- brom_run: RUN a cartridge's program, whose H.RUNC has been called (boot_lay) -------------
; Returns at once without one; its end is the prompt.
brom_run:
                call    brom_find
                ret     z
                call    run_reset
                ld      hl,(DATPTR)         ; the end byte before the program
                jp      go_stmt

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

repl_out:
                call    lpt_flush
                call    file_close0         ; an error in SAVE or LOAD has left its file open
                jp      scr_plain           ; the prompt and any output go to the screen

                ds      $58FC - $, $00
                xor     a
                jr      de_line
; LINE ,,B
; relink: every line's link anew, then the variables start behind the program (MS-BASIC's $4253 too). A line's end is found by its tokens, for
; a constant may hold a 0. relink_from: only from the line at HL on.
relink:
                ld      hl,(TXTTAB)
                call    relink_from
                jp      vars_reset

; boot_run -- $4173's routine, where a disk ROM's hand-over jumps after its banner (page 1 = main, the line it
; wrote at BUF+10): the stack from STKTOP, then the hand-over line, RUN or RUN"AUTOEXEC.BAS, whose RUN calls
; H.STKE (MemMan's message lands there), and the prompt.
; Evidence: docs/archive/disk/disk-basic-hooks.md "The hand-over at boot", evidence/AE_zbnms_boot.out.
boot_run:
                ld      sp,(SAVSTK)
                call    autoexec_run        ; the hand-over's RUN"AUTOEXEC.BAS (cload.asm)
                jp      repl                ; read/eval loop (never returns)

                ds      $5912 - $, $00
                ld      a,1
de_line:
                push    hl
                push    bc
                push    de
    IF DEFINED MSX2_BASIC
                ld      l,a
                ld      a,(SCRMOD)
                cp      5
                ld      a,l
                jr      c,de_dots
                ld      ix,$0085            ; the sub-ROM's DOGRPH
                or      a
                jr      z,de_sub
                ld      ix,$00C9            ; NVBXLN
                dec     a
                jr      z,de_sub
                ld      ix,$00CD            ; NVBXFL
de_sub:
                call    $015F               ; EXTROM
                jr      de_done
de_dots:
    ENDIF
                push    af
                call    gr_screen
                push    de
                ld      bc,(GXPOS)
                ld      de,(GYPOS)
                call    gr_screen
                pop     hl
                ex      de,hl
                pop     af
                call    gr_draw
de_done:
                pop     de
                pop     bc
                pop     hl
                ret

; PAINT, the border's colour in BDRATR.
; --- ex_return: RETURN [<line>] -----------------------------------------------
; The newest GOSUB frame, with every FOR opened since, goes, and the program goes on where it says. With no GOSUB the
; FORs go all the same and it is RETURN without GOSUB, whatever follows the word. `RETURN <line>` reads its line after
; that, as GOTO does, so an error in it is in RETURN's own line and finds the frame gone (as both references).
ex_return:
                call    H_RETU
                push    hl
                ld      hl,(SAVSTK)
                ld      de,FOR_FRAME
ret_walk:
                ld      a,(hl)
                cp      FOR_TOKEN
                jr      nz,ret_found
                add     hl,de
                jr      ret_walk
ret_found:
                ld      (SAVSTK),hl
                sub     GOSUB_TOKEN
                ld      a,3                 ; RETURN without GOSUB: the end of the stack, a zero
                jp      nz,raise_error
                pop     bc                  ; BC = RETURN's own text
                ld      sp,hl               ; the frame is on this stack, and it goes: nothing below it is needed any more
                inc     sp
                pop     hl                  ; the trap's entry, or 0
                ld      a,h
                or      l
                call    nz,trap_return_check
                pop     de                  ; DE = the line
                pop     hl                  ; where to go on
                ld      (SAVSTK),sp
                push    hl
                ld      h,b
                ld      l,c
                dec     hl
                rst     $10                 ; Z iff the statement ends here
                jp      nz,ex_goto
                ld      (CURLIN),de
                pop     hl
                jp      go_stmt

; ev_hook: H.EVAL, for an operand that is neither a number nor a variable: A = its first byte, HL on it. An extension that takes it drops
; the word under the hook and returns as one for H.ATTR does.
ev_hook:
                ld      bc,evh_done
                push    bc
                call    H_EVAL
                pop     bc
                ret

                include "basic/onerror.asm"
; mid_own: a READ string is in the DATA text, below the variables. MID$ does not write there, as on the VG-8020: a second READ
; gives the old text, and LIST shows it. So such a string gets a copy in the string space first (no room: Out of string space).
; DE = the string. Keeps HL.
mid_own:
                push    hl
                push    de
                ex      de,hl
                call    desc_in_text
                pop     de
                ld      h,d
                ld      l,e
                call    z,str_store
                pop     hl
                ret
; ===========================================================================
; String functions: HEX$/OCT$/SPACE$ (Group A, $FF-
; prefixed), STRING$ ($E3, Group B) and INSTR ($E5, Group C), per
; docs/spec-basic-string-functions.md. Group A mirrors CHR$/STR$ above; Group B/C
; are single-byte reserved-word tokens. All are reached through ev_optab.
;
; Clean-room: original code. Verb semantics (unsigned-16 HEX$/OCT$ text, STRING$
; numeric-code-vs-string-first-byte dual form, INSTR 1-based search) are from the
; public MSX-BASIC language reference, checked black-box on the Philips VG-8020.
; The STRMAX clamp / negative-length error are zerobas's own design. No
; disassembly.
; ===========================================================================

; get_vram_arg: FAC -> DE = a VRAM address 0..16383, else abort (ERR 6 if >int16,
; ERR 5 if in-int16 but outside 0..16383 -- top two address bits set, incl. any
; negative). Serves VPOKE (statement) and VPEEK (function; see expr.asm). A/HL kept.
get_vram_arg:
                call    get_int16_checked
                ld      a,d
                and     $C0                 ; 0..16383 iff $0000..$3FFF (top 2 bits clear)
                ret     z
                jp      err_illegal

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    15
                include "basic/mcl.asm"
    ENDIF
                ds      $59E3 - $, $00
                ld      a,(BRDATR)
                jp      paint_at

; CIRCLE, DE = the radius, the centre in GRPACX and GRPACY; HL = the text behind the radius, and it comes back behind what was read.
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

                include "basic/traps.asm"
; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    12
                include "basic/mcl.asm"
MCL_PART        defl    7
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    42
                include "basic/mcl.asm"
    ENDIF
                ds      $5B19 - $, $00
                jp      gr_c_radius
