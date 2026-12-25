; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; list.asm -- LIST and LLIST, and the text of a stored line, which SAVE ,A writes too.
;
; LIST walks the stored lines and prints each one: its number, a blank, its text, CR LF. list_body makes the text in BUF, from
; the tokens tokenise.asm writes, and it goes out through pchar like any other text.
;
; Clean-room: original code. What LIST shows is the public MSX-BASIC language reference's; how a number is written and where a
; long line is cut was measured on the VG-8020 and the NMS 8250 (evidence/listlong_probe.out). No disassembly.
;
; Line-range arguments (docs/spec-basic-listrange.md, measured in
; docs/listrange-msx1-characterization.md):
;
;   LIST          the whole program        LIST n-m      lines n..m
;   LIST n        line n only              LIST n-       line n to the end
;   LIST -m       the start up to line m
;
; These are not DELETE's range rules, though the two verbs share an argument
; grammar. LIST has no high-end existence check, no reversal check and no range
; error: `LIST 20-35`, `LIST 30-20` and `LIST 10-65529` list what is in range (or
; nothing) with ERR 0, where DELETE raises ERR 5. An absent high end is 65535, so
; `LIST 20-` lists to the end of the program (`DELETE 20-` means 20-0 and raises).
;
; Entry: ex_list, HL -> the LIST token.

; --- ex_list: LIST [<lo>][-[<hi>]] ------------------------------------------
; HL enters on the LIST token (the es_hit contract). This is the marshalling head;
; the argument parse is overflow/lineedit.asm's le_lstrange.
;
; The parse is a page-1 tenant of the overflow ROM and gets one pointer (grammar `[$0E lo] [$F2 [$0E hi]]`, no expression
; evaluation).
;
; Nothing comes back but a status: LIST ends the line and the program (`LIST 20:B=9`
; leaves B at 0 with ERR 0; `20 LIST 40` inside a RUN stops the program), as
; measured on the references. The advanced cursor has no reader and is not
; marshalled back.
; --- ex_llist: LLIST [<lo>][-[<hi>]] ---------------------------------------
; LLIST is LIST with a different sink (the twenty range shapes were re-measured on
; the printer, on both references, and all agree, docs/editverb-msx1-characterization.md
; §4). It shares the parse, the validation, the walk and the tail that ends the run; only the
; sink pchar feeds differs.
;
; The verb rides the Z80 stack across the call, so the head knows its sink without
; a RAM flag (see basic/sysvars.inc at LE_OP_LLSTRANGE).
ex_llist:
                ld      a,LE_OP_LLSTRANGE
                jr      exl_entry
ex_list:
                ld      a,LE_OP_LSTRANGE
exl_entry:
                push    af                  ; [the verb], for the sink below
                call    H_LIST
                ld      (LST_PTR),hl        ; the statement cursor, on the token
                call    le_call_op          ; A = LE_STATUS, Z = ok
                                            ; LIST has no range error: a high end
                                            ; naming no stored line, a reversed range
                                            ; and a range past the program all list
                                            ; nothing with ERR 0 (DELETE raises 5)
                jp      nz,raise_error      ; error code in A (only ever 2)
                                            ; (raise_error resets SP: [verb] goes)
                ; The sink is chosen after the parse: set before it, an `LLIST 10,20`
                ; (Syntax error) raised inside a program with a live `ON ERROR` would
                ; leave a line on the printer first.
                pop     af                  ; A = the verb
                sub     LE_OP_LSTRANGE      ; LIST -> 0 = the screen sink;
                ld      (PRTFLG),a          ; LLIST -> 1 = the printer
                call    list_walk           ; walk + emit [LST_LO, LST_HI]
                ; The screen sink is restored by `repl`, which opens with its own
                ; `call out_scr`, not here: every exit from this verb reaches the
                ; REPL (the jump below stops the run, and the raise above happens
                ; before the sink is set). If LLIST ever stops ending the run, the
                ; sink leaks into the next statement (`llt-sink` would catch it).
                ;
                ; The run stops (as with END and DELETE). Unlike DELETE, OLDTXT is not cleared: LIST
                ; is not a program edit, so CONT still resumes (lse-cont gates it).
                jp      end_line_end
; reached by `jp z` from files.asm and expr.asm
err_notopen_raise:                          ; EOF()/LOF() on a closed channel (ERR 59)
                ld      a,59
                jp      raise_error

; --- lst_setall / list_all: the WHOLE program ------------------------------
; list_walk has three callers and a LIST range must not leak into two of them
; (spec §3.3): SAVE ,A and SAVE "CAS:" (overflow/loadsave.asm, through p0cb) drive the
; same walk to disk and tape, and a leftover `LIST 20-30` would make `SAVE"F",A`
; write two lines. They call list_all, which resets the range to 0..65535.
lst_setall:
                ld      de,0
                ld      (LST_LO),de
                dec     de                  ; DE = $FFFF
                ld      (LST_HI),de
                ret
list_all:
                call    lst_setall
                ; fall into list_walk

; --- list_walk: every stored line in the range as its number, a blank, its text and CR LF, through pchar: on the screen for
; LIST, on the printer for LLIST (PRTFLG), into file 0 for SAVE ,A (PTRFIL).
list_walk:
                ld      hl,(TXTTAB)         ; the program's start (a cartridge's is TEXT+1)
lst_lp:
                ld      e,(hl)              ; DE = the link to the next line
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      a,d
                or      e                   ; (CF clear for the sbc below)
                ret     z                   ; the program's end
                push    de                  ; [the link]
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = its number
                inc     hl
                ; The lines stand in order, so past the high end nothing more comes. Neither end has to be a stored line
                ; (`LIST 25-30`).
                ex      de,hl
                ld      hl,(LST_HI)
                sbc     hl,bc
                jr      c,lst_stop
                ld      hl,(LST_LO)
                scf
                sbc     hl,bc
                jr      nc,lst_skip
                push    de                  ; [its text]
                ld      h,b
                ld      l,c
                ; `.` is the last line listed, by LIST and by SAVE ,A (docs/spec-basic-dotline.md, 2; measured on the CF-3300).
                ld      (DOT),hl
                call    pn_uint             ; the number between two blanks
                inc     hl
                call    print_string
                pop     hl
                call    list_body
                call    print_string
                call    print_crlf
lst_skip:
                pop     hl                  ; the next line
                jr      lst_lp
lst_stop:
                pop     de
                ret

; --- list_num: DE as a line number, without blanks. ln_div_entry: the same for HL.
list_num:
                ex      de,hl
ln_div_entry:
                call    dgt_push
                ld      de,NUMBUF
dde_wr:
                pop     af
                cp      $FF
                jr      z,dde_tail
                add     a,'0'
                ld      (de),a
                inc     de
                jr      dde_wr
dde_tail:
                ; the digits dgt_push left are popped up to its $FF sentinel
                ; z80flow: depth 0
                jp      num_publish

; --- list_body: the stored text at HL as it is listed, in BUF; out: HL = BUF, 0 at its end. No line lists longer than 255
; characters: the rest is left out, as on the references. Clobbers all.
; Evidence: evidence/listlong_probe.out.
list_body:
                ld      de,LINEBUF
                ld      c,0                 ; bit 0: in quotes; bit 1: in DATA; bit 2: behind REM. All three are listed as they are
lb_loop:
                ld      a,(hl)
                inc     hl
                or      a
                jr      z,lb_end
                cp      '"'
                jr      nz,lb_noquote
                ld      a,c
                xor     1
                ld      c,a
                ld      a,'"'
                jr      lb_put
lb_noquote:
                cp      COLON
                jr      nz,lb_nocolon
                bit     0,c
                jr      nz,lb_put
                res     1,c
lb_nocolon:
                inc     c
                dec     c
                jr      nz,lb_put
                or      a
                jp      m,lb_token
                cp      COLON
                jr      z,lb_colon
                cp      ' '
                jr      nc,lb_put
                cp      OCT_TOKEN
                jr      nc,lb_number
lb_put:
                call    lb_char
                jr      lb_loop
lb_end:
                ld      (de),a
                ld      hl,LINEBUF
                ret
lb_colon:                                   ; the `:` in front of ELSE is not listed, nor `:` and REM where `'` was typed
                ld      a,(hl)
                cp      ELSE_TOKEN
                jr      z,lb_loop
                cp      REM_TOKEN
                jr      nz,lb_iscolon
                inc     hl
                ld      a,(hl)
                dec     hl
                cp      APOS_MARK
                jr      nz,lb_iscolon
                inc     hl
                inc     hl
                ld      c,4
                ld      a,QUOTE_REM
                jr      lb_put
lb_iscolon:
                ld      a,COLON
                jr      lb_put
lb_token:
                cp      PEEK_PREFIX
                jr      nz,lb_hook
                ld      a,(hl)              ; a function
                inc     hl
                and     $7F
lb_hook:
                push    bc
                ld      b,d
                ld      c,e
                call    H_BUFL              ; A = the token, HL behind it, BC = the place in BUF, as on the references
                pop     bc
                or      a
                jp      m,lb_word
lb_text:
                call    kw_text
                jr      lb_loop
lb_word:
                cp      DATA_TOKEN
                jr      nz,lb_nodata
                set     1,c
lb_nodata:
                cp      REM_TOKEN
                jr      nz,lb_norem
                set     2,c
lb_norem:
                cp      GT_TOKEN
                jr      c,lb_text
                cp      IDIV_TOKEN
                ld      b,'\'
                jr      z,lb_operator
                cp      AND_TOKEN
                jr      nc,lb_text          ; AND to MOD are words
                push    hl
                add     a,low (op_chars-GT_TOKEN)
                ld      l,a
                adc     a,high (op_chars-GT_TOKEN)
                sub     l
                ld      h,a
                ld      b,(hl)
                pop     hl
lb_operator:
                ld      a,b
                jr      lb_put
; A number: its value is read as an expression reads it, and its text made as PRINT makes it.
lb_number:
                push    de
                push    bc
                dec     hl
                push    hl
                pop     ix
                push    af
                ld      a,2
                ld      (FACTYP),a
                pop     af
                push    af
                call    ec_low              ; DE, or DAC and FACTYP; IX behind it
                pop     af
                cp      LINENO_TOKEN
                jr      z,lb_line
                jr      nc,lb_value
                cp      LINEADDR_TOKEN
                jr      z,lb_address
                ld      bc,'H'*256+$0F
                cp      HEX_TOKEN
                jr      z,lb_radix
                ld      bc,'O'*256+$07
lb_radix:
                ex      de,hl
                push    bc
                call    radix_text
                pop     bc
                ex      de,hl
                dec     hl
                ld      (hl),b
                dec     hl
                ld      (hl),'&'
                jr      lb_numtext
lb_address:                                 ; a line that ran: the address of the line before it stands here
                inc     de
                inc     de
                inc     de
                ex      de,hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
lb_line:
                ex      de,hl
                call    pn_uint
                jr      lb_numtext
lb_value:
                ld      a,(FACTYP)
                cp      2
                jr      nz,lb_real
                call    pn_fmt
                jr      lb_numtext
; A double ends in `#`, a single in `!` if it shows no point; one with an exponent in neither.
lb_real:
                cp      8
                push    af
                call    flt_fmt
                pop     af
                ld      bc,'E'*256+'#'
                jr      z,lb_suffix
                ld      bc,'.'*256+'!'
lb_suffix:
                push    hl
lb_suffixlp:
                inc     hl
                ld      a,(hl)
                cp      b
                jr      z,lb_nosuffix
                cp      'E'
                jr      z,lb_nosuffix
                cp      ' '
                jr      nz,lb_suffixlp
                ld      (hl),c
lb_nosuffix:
                pop     hl
lb_numtext:
                pop     bc
                pop     de
                ld      a,(hl)
                cp      ' '
                jr      z,lb_ntskip         ; the blank in front of a positive number
lb_ntlp:
                call    lb_char
lb_ntskip:
                inc     hl
                ld      a,(hl)
                cp      ' '+1
                jr      nc,lb_ntlp
                push    ix
                pop     hl
                jp      lb_loop

; --- lb_char: A at DE, if there is room; DE on. Every other register is kept.
lb_char:
                push    hl
                ld      hl,-(LINEBUF+255)
                add     hl,de
                pop     hl
                ret     c
                ld      (de),a
                inc     de
                ret
