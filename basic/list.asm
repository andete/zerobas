; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; list.asm -- the LIST and LLIST statements (display the stored program), and the
; resident `detok` stub that serves them and ASCII SAVE.
;
; LIST walks the stored numbered-line program and prints each line as source text:
; the decimal line number, a space, the de-tokenised body, then CR/LF. The
; detokeniser body is basic/detok.inc, which runs as a sub-ROM page-0 tenant
; (sub/detok.asm); `detok` here is the stub that calls it and prints the result.
; It renders every token the tokeniser can emit, so it covers the same token set
; as `tok_skip` (interp.asm).
;
; Clean-room: original code. LIST semantics (number, space, source, newline) from
; the public MSX-BASIC language reference; the detokeniser is the reverse of this
; project's own oracle-sourced tokeniser (interp.asm `tokenise:` / `kwtable`,
; spec-tokenise.md / spec-tokens-statements.md). Each token byte it decodes is
; defined and cited in sysvars.inc. No disassembly.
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
; the argument parse is sub/lineedit.asm's le_lstrange.
;
; Only the parse goes sub-side: list_walk prints through pchar (main page 1) and
; reaches the detokeniser by CALSLT to a page-0 tenant, and a page-1 tenant has
; main page 1 switched out and cannot call either, so the walk stays resident. The
; parse marshals as one pointer (grammar `[$0E lo] [$F2 [$0E hi]]`, no expression
; evaluation).
;
; Nothing comes back but a status: LIST ends the line and the program (`LIST 20:B=9`
; leaves B at 0 with ERR 0; `20 LIST 40` inside a RUN stops the program), as
; measured on the references. The advanced cursor has no reader and is not
; marshalled back.
; --- ex_llist: LLIST [<lo>][-[<hi>]] ---------------------------------------
; LLIST is LIST with a different sink (the twenty range shapes were re-measured on
; the printer, on both references, and all agree, docs/editverb-msx1-characterization.md
; §4). It shares the parse, the validation, the walk and the ENDFLAG tail; only the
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
                ; enter the handler with PRDEST still 1, and the handler's own PRINT
                ; would go to the printer. Every exit above leaves PRDEST alone.
                pop     af                  ; A = the verb
                sub     LE_OP_LSTRANGE      ; LIST -> 0 = the screen sink;
                ld      (PRDEST),a          ; LLIST -> 1 = the file-channel sink
                jr      z,exl_walk
                ld      (PRDEV),a           ; A = 1 = LPT: the printer
exl_walk:
                call    list_walk           ; walk + emit [LST_LO, LST_HI]
                ; The screen sink is restored by `repl`, which opens with its own
                ; `ld (PRDEST),a`, not here: every exit from this verb reaches the
                ; REPL (the ENDFLAG below stops the run, and the raise above happens
                ; before the sink is set). If LLIST ever stops ending the run, the
                ; sink leaks into the next statement (`llt-sink` would catch it).
                ;
                ; The run stops: the run loop tests ENDFLAG right after `exec` returns
                ; (as ex_end / DELETE). Unlike DELETE, CONTVALID is not cleared: LIST
                ; is not a program edit, so CONT still resumes (lse-cont gates it).
                jp      end_line_end
; reached by `jp z` from files.asm and expr.asm
err_notopen_raise:                          ; EOF()/LOF() on a closed channel (ERR 59)
                ld      a,59
                jp      raise_error

; --- lst_setall / list_all: the WHOLE program ------------------------------
; list_walk has three callers and a LIST range must not leak into two of them
; (spec §3.3): SAVE ,A and SAVE "CAS:" (sub/loadsave.asm, through p0cb) drive the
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

; --- list_walk: walk the stored program, emitting each line as "number space
; detokenised-body CRLF" through pchar. pchar follows the PRDEST sink: the screen
; for LIST (PRDEST=0), or the open file channel for ASCII SAVE (PRDEST=1, see
; SAVE ,A in sub/loadsave.asm), so the one detokeniser feeds both. Returns after
; the $0000 end-of-program link. Clean-room: our own detokeniser; the ASCII listing
; format is the public MSX-BASIC language reference.
list_walk:
                ld      hl,(TXTTAB)  ; program start (a cartridge program sits at TEXT+1)
lst_lp:
                ld      e,(hl)              ; DE = link to next line
                inc     hl
                ld      d,(hl)
                inc     hl                  ; HL -> line number
                ld      a,d
                or      e                   ; (also CF=0 for the sbc below)
                ret     z                   ; $0000 link -> end of program
                push    de                  ; guard the link across the print
                ld      c,(hl)              ; line number, LE
                inc     hl
                ld      b,(hl)
                inc     hl                  ; HL -> token body
                ; Range filter. Lines are stored ascending, so once one is above hi
                ; the walk stops rather than skipping on. Both exits reuse the link
                ; already pushed. (The whole-program callers have lo..hi = 0..65535
                ; from lst_setall.)
                ex      de,hl               ; DE = body; the link is on the stack
                ld      hl,(LST_HI)         ; hi - number: CF set -> past the top
                sbc     hl,bc               ;   (CF=0 from `or e`; nothing between
                jr      c,lst_stop          ;   touches the flags)
                ld      hl,(LST_LO)         ; lo - number - 1: NC -> not yet at the
                scf                         ; range. The walk starts at the first
                sbc     hl,bc               ; stored line >= lo; neither end has to
                jr      nc,lst_skip         ; name a stored line (`LIST 25-30` prints
                                            ; 25-30` prints only line 30).
                push    de                  ; guard the body pointer
                ld      h,b                 ; ln_div_entry wants the value in HL
                ld      l,c
                ; `.` (DOT) records the last line the walk printed
                ; (docs/spec-basic-dotline.md §2): the last line of the range
                ; (`LIST 10-30` records 30, bare `LIST` the last stored line), and a
                ; walk that prints nothing leaves it alone, since this code then
                ; never runs. The ASCII SAVE paths write it too, as the reference
                ; does (measured on the CF-3300): `.`=20, `SAVE"A:F.BAS",A` -> 40,
                ; tokenised `SAVE"A:F.BAS"` -> 20. A LIST range must not leak into
                ; SAVE (see list_all), but this write is the reference behaviour.
                ld      (DOT),hl
                call    ln_div_entry        ; print the line number (no extra spaces)
                ld      a,' '               ; one space between number and body
                rst     $18
                pop     hl                  ; HL = token body
                call    detok               ; render the body through pchar (PRDEST)
                call    print_crlf
lst_skip:                                   ; below lo joins here: the guarded link IS
                pop     hl                  ; HL = link -> next line's link field
                jr      lst_lp              ; next line
lst_stop:
                pop     de                  ; past hi: drop the guarded link and end
                ret                         ; the walk (lines are ascending)

; --- list_num: print DE as an unsigned decimal line number ------------------
; pn_fmt (PRINT's) formats a signed value with a sign space and a trailing space; a
; line number wants neither, so the magnitude is formatted by ln_div_entry.
list_num:
                ex      de,hl               ; HL = value (magnitude; line nos are >=0)
                jr      ln_div_entry        ; print HL as bare unsigned decimal

; --- detok: render the crunched token body at (HL) -------------------------
; The detokeniser body (basic/detok.inc) lives in sub-ROM page 0 (sub/detok.asm;
; docs/spec-basic-subrom-wave3-detok.md),
; where pchar/print_string are re-bound to DETOKBUF appends. `detok` here is a
; dispatch stub that CALSLTs the core once per line to fill DETOKBUF, then drains it
; through the real pchar, honouring PRDEST, so the one core feeds both
; LIST->screen and ASCII-SAVE->disk. Cold path, so the whole-line DI span is
; harmless. ln_div_entry stays resident: list_num and program.asm's error
; line-number printing reach it by in-slot call and must not page out.
detok:
                ld      ix,SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_DETOK
                ; basic/printusing.asm's number path jumps to detok_emit below.
; The tenant renders through a window (DB_WIN); while it reports DB_MORE, it is run
; again with DB_SKIP advanced past what was already drained. Only LIST and KEY LIST
; can set DB_MORE (re-runnable, pure over the line / the key table); PRINT USING's
; tenants cannot, and sub/printusing.asm asserts they fit one window.
; its callers pick the tenant in IX (key_drain, pu_emit_tail, LIST):
; analysed inside each, the CALSLT in its subrom_call sees that caller's constant
; z80flow: inline
detok_emit:
                ld      bc,-(DB_WINSZ-1)    ; the add below brings this to 0 (skip total)
de_fromstart:
                ld      a,c                 ; KEY LIST: re-run from the start
                add     a,DB_WINSZ-1        ; skip past what was just drained
                ld      c,a
                jr      nc,de_win
                inc     b
de_win:
                ld      (DB_SKIP),bc
                push    bc
                push    hl                  ; the tenant's argument, for a re-run
                push    ix
                call    subrom_call         ; HL=token body in; the core fills DB_WIN
                                            ; (0-terminated); CF=1 if the sub-ROM is absent
                jp      c,subrom_absent_error ; reduced build w/o sub-ROM
                call    print_dbwin         ; drain the window -> pchar (PRDEST sink)
                pop     ix
                pop     hl
                pop     bc
                ld      a,(DB_MORE)
                or      a
                ret     z                   ; the whole render fit -> back to list_walk
                ld      a,(DB_RESUME)
                or      a
                jr      z,de_fromstart
                ld      hl,(DB_RESPTR)      ; LIST: resume AT the token the window
                ld      bc,(DB_RESSKIP)     ; stopped in, skipping what was drained
                jr      de_win

; ln_div_entry (resident copy): print HL as bare unsigned decimal. list_num and
; program.asm's line-number printing reach it by in-slot call; detok.inc carries a
; byte-identical sub-side twin for the evicted detok_dec.
ln_div_entry:
                call    dgt_push            ; the shared digit loop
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
                jp      num_publish         ; tail-jump
