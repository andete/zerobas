; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; tokenise.inc — the tokeniser body (crunch ASCII line -> token stream).
; ===========================================================================
; Lives in overflow ROM page 0 (overflow/overflow.asm), beside the tk_float literal crunch
; (overflow/tkfloat.asm). The main ROM keeps only a `tokenise` dispatch stub
; (interp.asm) that CALSLTs this body once per line.
;
; Cold path: runs only at line entry / program load, never during RUN. It is
; pure buffer computation over page-2/3 RAM: no BIOS, low-region or ISR use.
; The only non-RAM callees are pure leaves cloned sub-side: upcase
; (overflow/tkfloat.asm), is_letter (overflow/overflow.asm) and tk_float (an in-slot jump to
; the co-located crunch).
;
; Derived only from this project's own black-box oracle observations
; (basic-spec/docs/spec-tokenise.md, spec-tokens-statements.md) and the public
; MSX-BASIC language reference. No disassembly.
; ===========================================================================

; --- tokenise: ASCII line -> token stream ----------------------------------
; in:  HL = source (0-terminated ASCII), DE = destination buffer
; out: destination holds tokens, 0x00-terminated
; spec-tokenise.md / spec-tokens-statements.md: a keyword crunches to its token
; byte(s) (case-folded); string literals and other bytes are copied verbatim;
; REM (and the '\'' abbreviation) keep the rest of the line verbatim.
; External entry: reset the per-line state, then run the per-char loop. Internal
; jumps target tk_loop (which preserves the in-name flag across characters).
tokenise:
                xor     a
                ld      (TKNAME),a          ; a fresh line starts outside any name
                ld      (TKLNUM),a          ; ...and outside line-number mode
                                            ; (docs/spec-basic-lnlist.md)
                ld      (TKVALEND),a        ; ordinary tokenising is always unbounded;
                ld      (TKVALEND+1),a      ; only VAL (entering tk_float directly) sets
                                            ; a bound, so clear it against RAM garbage
                ld      (TKOVF),a           ; ...and no crunch-time reject yet
tk_loop:
                ; Bound at every step: once the body is past TOKMAX_BODY, stop
                ; crunching and let tk_end refuse the line (DE stays past the
                ; ceiling, so its own test fires). One step from a body of at
                ; most 314 writes at most 3 + a 253-byte verbatim tail (tk_apos;
                ; the inner copy loops run 1:1 to the source's 0, never past
                ; LINEMAX), 570 + the three zeros, inside TOKBUFSZ.
                ; Evidence: evidence/tokovf_probe.out.
                push    hl
                ld      hl,-(TOKBUF+TOKMAX_BODY+1)
                add     hl,de               ; CF <=> DE >= TOKBUF+315: body > 314
                pop     hl
                jp      c,tk_end
                ld      a,(TKNAME)
                ld      b,a                 ; B = were we inside a name? (digit rule)
                xor     a
                ld      (TKNAME),a          ; default after this char: not in a name
                ld      a,(hl)
                or      a
                jp      z,tk_end
                ; (docs/spec-basic-nameblank.md) A blank is copied but changes no
                ; state, so the in-a-name flag
                ; survives a run of blanks and a digit behind it still continues
                ; the name (`20 A=B1 1` is the one identifier B11, as on the
                ; VG-8020 and CF-3300). Tested before match_kw because B is only
                ; known-live ahead of that call; a blank matches no keyword or
                ; operator, so skipping them is behaviour-neutral.
                cp      ' '                 ; (`jp`, not `jr`: tk_blank sits past
                jp      z,tk_blank          ;  tk_copy_up, out of relative range)
                cp      '"'                 ; string literal: copy verbatim
                jp      z,tk_string
                cp      QUOTE_REM           ; "'" comment -> treat as REM
                jp      z,tk_apos
                call    is_digit_cf         ; a digit? (A kept; overflow/tkfloat.asm)
                jr      nc,tk_nondigit
                ; A digit continues a name (verbatim) only if we were in one;
                ; otherwise it begins a numeric constant. This is why `A1` keeps
                ; the '1' as $31 while `=1` crunches `1` to a number token.
                ld      a,b
                or      a
                jr      nz,tk_namedig
                ; (docs/spec-basic-lnlist.md) In line-number mode a digit run that
                ; would begin a numeric
                ; constant begins a line-number reference instead (`20 GOTO 1+5`
                ; is two $0E references). The mode runs to the end of the
                ; statement.
                ld      a,(TKLNUM)
                or      a
                jp      nz,bl_num           ; -> $0E,<line LE>, then back here
                jp      tk_float            ; '0'..'9' starting a numeric constant
                                             ; (float-aware, basic/float.asm)
tk_namedig:
                ld      a,1
                ld      (TKNAME),a          ; the digit (or a '.') extends the name
                ldi                         ; copy it verbatim (BC is dead here:
                jr      tk_loop             ; tk_loop re-derives B, C carries nothing)
tk_nondigit:
                cp      '.'
                jr      nz,tk_nondot
                ; (docs/spec-basic-namedot.md) A '.' behind a live name state
                ; continues the identifier
                ; (`20 A=B.5` is the variable B.5). B is the in-a-name state
                ; loaded at the top of tk_loop, known-live only ahead of match_kw
                ; (docs/nameblank-msx1-characterization.md §3).
                ; tk_namedig is reused for this: it stores TKNAME=1, copies (HL)
                ; verbatim and returns to tk_loop. The jump goes backward into an
                ; existing label rather than to a new label placed in front of
                ; one, so no fallthrough is disturbed.
                ;
                ; With the state dead the '.' begins a numeric constant and the
                ; digit is optional: a bare '.' is the single-precision literal 0
                ; (`20 A=.B` stores $1D,0,0,0,0 then `B`, as on the reference).
                ld      a,b                 ; were we inside a name?
                or      a
                jr      nz,tk_namedig       ; the dot extends the name
                ; Line-number mode suppresses the literal rule: `20 GOTO .5`
                ; stores the value 5 (`<89> .<0E><05><00>`) and `20 GOTO .`
                ; stores a bare '.'. The dot is copied verbatim and the digit run
                ; behind it is its own line-number reference.
                ld      a,(TKLNUM)
                or      a
                jr      nz,tk_copy
                jp      tk_float            ; no digit required (overflow/tkfloat.asm)
tk_nondot:
                cp      '&'                 ; "&H" hex constant
                jp      z,tk_hex
                call    match_kw            ; keyword match runs at EVERY position, so
                jr      nc,tk_notkw         ; reserved words inside a name still tokenise
                                            ; (SCORE -> SC,OR,E); TKNAME stays 0 here, so
                                            ; a keyword correctly breaks the name.
                ; A reserved word disarms line-number mode (`20 GOTO 1 AND 5`
                ; keeps its 5 as <16>); branch_lineno re-arms it below for the
                ; fourteen words that take a line number.
                ;
                ; The clear is here, not inside branch_lineno, because REM, DATA
                ; and CALL are dispatched before that call and would never reach
                ; it. `20 IF A THEN CALL X(5)` stores `<CA> X(<16>)`: a '(' leaves
                ; the mode armed, so it is the CALL token that cleared it.
                push    af                  ; A = the token byte, live for the tests
                xor     a
                ld      (TKLNUM),a
                pop     af
                cp      REM_TOKEN           ; REM swallows the rest of the line
                jr      z,tk_rem_rest
                cp      DATA_TOKEN          ; DATA body is stored verbatim (to ':')
                jr      z,tk_data_rest
                cp      CALL_TOKEN          ; CALL <name>: the device name is verbatim
                jp      z,tk_call_name      ; (oracle: `call format` keeps "FORMAT", not
                                            ;  FOR+MAT — the extended name is not crunched)
                call    branch_lineno       ; GOTO/GOSUB/THEN/… <n> -> $0E,<n LE>
                jr      tk_loop
tk_notkw:
                ld      a,(hl)              ; not a keyword
                ; The nine symbolic operators, one table lookup (tk_optab): the
                ; char's token sits TK_OPN bytes after it. BC is dead here
                ; (match_kw clobbered it; tk_loop re-derives B).
                push    hl
                ld      hl,tk_optab
                ld      bc,TK_OPN
                cpir                        ; Z <=> A is one of them; A kept
                jr      nz,tk_noop
                ld      c,TK_OPN-1          ; B = 0 (BC <= TK_OPN); HL = hit+1
                add     hl,bc               ; -> hit+TK_OPN, the token
                ld      a,(hl)
                pop     hl
                jp      tk_op_emit
tk_noop:
                pop     hl
                cp      '?'                 ; '?' abbreviates PRINT
                jp      z,tk_print_q
                cp      '_'                 ; '_' abbreviates CALL: the name is verbatim
                jr      z,tk_underscore
                call    is_letter           ; a letter starts / continues a name
                jr      c,tk_copy_up
tk_copy:
                ld      a,(hl)              ; punctuation: copy verbatim
                ld      (de),a
                inc     de
                inc     hl
                ; The statement separator disarms line-number mode: `20 GOTO 1:5`
                ; stores $0E,0001 then ':' then <16>.
                ;
                ; Tested after the copy, on the character already in A. tk_copy is
                ; the fallthrough target of the is_letter test above, so nothing
                ; here may reload A or touch B; `ld (de),a`/`inc` leave the flags
                ; alone, so the `cp` still sees the copied byte.
                cp      COLON
                jp      nz,tk_loop
tk_lnoff:
                xor     a
                ld      (TKLNUM),a
                jp      tk_loop
tk_copy_up:
                ld      a,(hl)              ; a name letter, upcased
                call    upcase
                ld      (de),a
                inc     de
                inc     hl
                ld      a,1
                ld      (TKNAME),a          ; now inside a name
                ; A variable name disarms line-number mode like a reserved word
                ; (`20 GOTO X,5` stores `<89> X,<16>`). Only the leading letter
                ; needs this: tk_namedig is reachable only once a name is open.
                jr      tk_lnoff
; tk_blank must stay here, not next to tk_copy: tk_copy is entered by fallthrough
; from the `is_letter` test above, so a tk_blank placed just before it would put
; every punctuation character through this store, reading a B that match_kw has
; already clobbered (`20 A=B$1` would keep its digit verbatim;
; docs/spec-basic-nameblank.md §4.3/§5).
tk_blank:                                   ; a blank: the name survives it,
                ld      a,b                 ; and the blank itself is still copied
                ld      (TKNAME),a          ; verbatim -- `20 A= 1` keeps its blank
                jr      tk_copy             ; and still crunches the 1
tk_string:
                ldi                         ; opening quote (BC is dead)
tk_str_loop:
                ld      a,(hl)
                or      a
                jr      z,tk_end            ; unterminated string -> just end
                ldi                         ; (keeps A and the Z/C flags)
                cp      '"'                 ; copy through the closing quote
                jr      nz,tk_str_loop
                jp      tk_loop
tk_apos:
                ld      a,COLON             ; "'" -> $3A $8F $E6 (spec §3, byte-exact)
                ld      (de),a
                inc     de
                ld      a,REM_TOKEN
                ld      (de),a
                inc     de
                ld      a,APOS_MARK
                ld      (de),a
                inc     de
                inc     hl                  ; skip the "'"
tk_rem_rest:
                ld      a,(hl)              ; rest of line copied verbatim
                or      a
                jr      z,tk_end
                ldi                         ; (BC is dead: C is tk_data_rest's alone)
                jr      tk_rem_rest
; DATA body: verbatim up to ':' or end of line. A quoted ':' is content
; (`DATA "A:B":C=7` is one item A:B, then C=7) and an unterminated quote swallows
; the rest of the line, as on both references. C carries a quote flag: '"'
; toggles it, ':' terminates only outside it, end of line terminates regardless.
; C is free here (tk_loop re-derives B from TKNAME and never touches C).
tk_data_rest:
                ld      c,0                 ; C = in-quote flag
tkd_lp:
                ld      a,(hl)              ; (oracle: items stored as ASCII text)
                or      a
                jr      z,tk_end
                cp      '"'
                jr      nz,tkd_nq
                ld      a,c                 ; toggle quote mode; the quote itself
                xor     1                   ; is body text and is copied below
                ld      c,a
                ld      a,'"'
                jr      tkd_copy
tkd_nq:
                cp      COLON
                jr      nz,tkd_copy
                bit     0,c                 ; ':' ends DATA only OUTSIDE quotes
                jp      z,tk_loop
tkd_copy:
                ld      (de),a
                inc     de
                inc     hl
                jr      tkd_lp
tk_underscore:                              ; '_' (CALL abbreviation): copy it, then the
                ; '_' expands to a word token like '?', never enters match_kw, and
                ; so needs its own mode clear (`20 IF A THEN _X(5)` stores
                ; `_X(<16>)`, like the spelled-out CALL).
                xor     a
                ld      (TKLNUM),a
                ldi                         ; device name verbatim (no keyword crunch).
                ; fall through into tk_call_name
tk_call_name:                               ; the extended-statement device name.
                ; docs/spec-basic-cname.md. This is a range test, not an
                ; identifier scan: a blank is an ordinary stored character that
                ; the scan runs straight past (`20 CALL X Y` is the one name `X Y`).
                ;
                ; The scan ends at EOL, ':' or '(' and at nothing else. The
                ; terminator is left for the ordinary crunch, so `20 CALL X(5)`
                ; stores the '(' and crunches its 5 (<16>, not ASCII), and
                ; `20 CALL X:PRINT 5` has a second statement.
                ; A character in $21..$2F is discarded and the scan continues
                ; ('+' '-' '*' '/' are dropped, '^' '\' '=' '<' '>' are kept, so
                ; no property of the token separates them).
                ; Everything else is stored: letters upcased, the rest verbatim,
                ; including the blank. No keyword crunch (oracle: `call format`
                ; -> CA 20 46 4F 52 4D 41 54, not FOR+MAT), no numeric crunch, no
                ; length bound.
                ;
                ; EOL must be tested first: $00 is below '0', so without the
                ; `or a` it would take the skip path and `inc hl` would run past
                ; the line terminator.
                ; TKNAME is deliberately not touched: it was cleared at the top
                ; of tk_loop before the CALL token matched and this scan never
                ; re-enters tk_loop, so a 5 behind a '(' or ':' still begins a
                ; numeric constant.
                ld      a,(hl)
                or      a
                jp      z,tk_loop           ; EOL (tk_loop reaches tk_end)
                cp      COLON               ; ':' ends the scan
                jp      z,tk_loop
                cp      '('                 ; '(' ends the scan
                jp      z,tk_loop
                cp      ' '                 ; the blank is stored
                jr      z,tcn_store
                cp      '0'                 ; $21..$2F is discarded
                jr      c,tcn_skip
tcn_store:
                call    upcase              ; (upcase touches $61..$7A only,
                ld      (de),a              ;  so '`' and '~' pass through)
                inc     de
tcn_skip:
                inc     hl
                jr      tk_call_name
tk_end:
                xor     a
                ld      (de),a              ; 0x00 terminator
                inc     de                  ; and a link of 0 behind it: a typed line is a program of
                ld      (de),a              ; one line for the run loop (rp_ran). 314 + 3 bytes fit in
                inc     de                  ; KBUF's 318
                ld      (de),a
                dec     de
                dec     de
                ; The crunch is bounded (docs/spec-basic-linemax.md §2): refuse a
                ; body longer than TOKMAX_BODY (314), the reference's measured
                ; ceiling, where it prints `Line buffer overflow` and stores
                ; nothing. TKOVF=25 is the reject reason and the ERR code;
                ; dispatch_line adjudicates it at line entry, like the =6
                ; float-literal reject, so an over-long line is never executed or
                ; stored.
                ;
                ; The verbatim inner loops (tk_str_loop / tk_rem_rest /
                ; tk_data_rest / the CALL name) never re-enter tk_loop and run 1:1
                ; bounded by LINEMAX, so TOKBUF absorbs their overshoot. The main
                ; loop expands (`0#` -> 9 B), which is why tk_loop's head also
                ; stops the crunch past the ceiling; this test still decides.
                push    hl                  ; HL = source cursor; callers don't read it,
                                            ; but tokenise's contract doesn't promise it
                ld      hl,-(TOKBUF+TOKMAX_BODY+1)
                add     hl,de               ; CF <=> DE >= TOKBUF+315, i.e. body > 314
                pop     hl                  ; (pop preserves flags)
                ret     nc                  ; it fits
                ld      a,(TKOVF)           ; first reject wins: overflow/tkfloat.asm sets =6
                or      a                   ; mid-line and jumps straight here, and that
                ret     nz                  ; overflow happened before the body ran long
                ld      a,25                ; the reject reason is the ERR code (=25), so
                ld      (TKOVF),a           ; dispatch_line needs no second constant
                ret

; --- tk_op_*: emit an operator token (spec §4) -----------------------------
tk_op_emit:
                ld      (de),a
                inc     de
                inc     hl
                jp      tk_loop
; The operator chars, then their tokens in the same order (tk_notkw's cpir).
; docs/mathpack.md §2: '^' -> POW_TOKEN.
tk_optab:
                db      '=','+','-','*','<','>','/','\','^'
                db      EQ_TOKEN,PLUS_TOKEN,MINUS_TOKEN,STAR_TOKEN,LT_TOKEN
                db      GT_TOKEN,DIV_TOKEN,IDIV_TOKEN,POW_TOKEN
TK_OPN          equ     9
tk_print_q:                                 ; '?' -> PRINT token (oracle: ? -> $91)
                ; '?' is a symbol that expands to a word token, so it never enters
                ; match_kw and needs its own mode clear (`20 IF A THEN ?5` stores
                ; `<91><16>`). It cannot share tk_op_emit's path: the symbolic
                ; operators that go there ($EE..$F5, $FC) must leave the mode
                ; armed (`20 GOTO 1+5` is two $0E references).
                xor     a
                ld      (TKLNUM),a
                ld      a,PRINT_TOKEN
                jr      tk_op_emit

; --- tk_hex: crunch "&H" hex / "&O" octal constants -> $0C / $0B,<word LE> ---
; Oracle: the reference crunches `&H<hex>` to $0C,<value16 LE> and `&O<oct>` to
; $0B,<value16 LE> (HEX_TOKEN / OCT_TOKEN), full 0..&HFFFF, the same shape as
; $1C int constants. `&B` and a bare `&` are copied verbatim: the VG-8020 has no
; `&B` binary token (`a=&b1010` crunches to `& B 1 0 1 0` ASCII), so none is
; invented; `&B` is a documented own-design descope (PROVENANCE.md). The single
; accumulator loop is parameterised by base (TKRADIX) and token (TKRTOK): hex *16
; over 0-9 A-F, octal *8 over 0-7.
tk_hex:
                push    hl                  ; [the '&']
                inc     hl
                call    tkf_fetch           ; blanks may stand before the letter
                call    upcase
                cp      'H'
                jr      z,tk_hex_h
                cp      'O'
                jr      z,tk_hex_o
                pop     hl                  ; not &H/&O (&B, bare &) -> copy '&' verbatim
                jp      tk_copy
tk_hex_h:
                ld      a,16                ; hex: radix 16, accumulate over 0-9 A-F
                ld      (TKRADIX),a
                ld      a,HEX_TOKEN
                ld      (TKRTOK),a
                jr      tk_hex_go
tk_hex_o:
                ld      a,8                 ; octal: radix 8, accumulate over 0-7
                ld      (TKRADIX),a
                ld      a,OCT_TOKEN
                ld      (TKRTOK),a
tk_hex_go:
                pop     af                  ; drop [the '&']
                inc     hl                  ; past the H / O
                push    de                  ; save destination cursor
                ld      de,0                ; DE = value
tk_hex_lp:
                ld      a,(hl)
                call    upcase
                cp      '0'
                jr      c,tk_hex_done       ; below '0' -> end of digits
                ld      c,a                 ; C = the upcased source char
                ld      a,(TKRADIX)
                cp      8
                jr      z,tk_hex_oct        ; octal: only '0'..'7'
                ; hex digit test: '0'..'9','A'..'F'
                ld      a,c
                cp      '9'+1
                jr      c,tk_hex_dig        ; '0'..'9'
                cp      'A'
                jr      c,tk_hex_done
                cp      'F'+1
                jr      nc,tk_hex_done
                sub     'A'-10              ; 'A'..'F' -> 10..15
                jr      tk_hex_acc
tk_hex_oct:                                 ; octal digit test: '0'..'7'
                ld      a,c
                cp      '7'+1
                jr      nc,tk_hex_done
                sub     '0'                 ; '0'..'7' -> 0..7
                jr      tk_hex_acc
tk_hex_dig:
                ld      a,c
                sub     '0'                 ; '0'..'9' -> 0..9
tk_hex_acc:
                ld      c,a                 ; digit value
                push    hl                  ; DE = DE*radix + digit
                ld      h,d
                ld      l,e
                ld      a,(TKRADIX)         ; 8 or 16: three or four doublings
tk_hex_dbl:
                add     hl,hl
                jr      c,tk_hex_ovf        ; past &HFFFF: the line is refused, `Overflow`
                rrca
                bit     0,a
                jr      z,tk_hex_dbl
                ld      e,c
                ld      d,0
                add     hl,de               ; + digit
                ex      de,hl               ; DE = new value
                pop     hl
                inc     hl
                jr      tk_hex_lp
tk_hex_ovf:
                pop     hl
                jp      tkf_overflow        ; overflow/tkfloat.asm
tk_hex_done:
                ld      b,d
                ld      c,e                 ; BC = value
                pop     de                  ; restore destination cursor
                ld      a,(TKRTOK)          ; HEX_TOKEN ($0C) or OCT_TOKEN ($0B)
                jp      tk_emit3            ; token, value LE (overflow/tkfloat.asm); it
                                            ; ends in tkf_done = tk_loop here, since
                                            ; tokenise zeroes TKVALEND at entry

; --- match_kw: is a table keyword present at (HL)? -------------------------
; in:  HL = source position, DE = destination cursor
; out: CF set   -> match: token byte(s) emitted to (DE), DE advanced, HL past
;                  the keyword, A = first token byte
;      CF clear -> no match: HL and DE unchanged
; Uses IX as the table cursor and IY as the keyword-char walker.
match_kw:
                ; Speed: an entry whose first char differs from the source's is
                ; skipped before any setup. C = the source's first char upcased,
                ; once. kwtable is in longest-match order, not sorted, so the walk
                ; cannot stop early. Every kwtable keyword starts with a letter
                ; (tests/test_tokenise.py asserts it), so a source char outside
                ; A..Z matches nothing and returns at once. The walk is in HL: an
                ; entry skip is HL += klen, HL += tlen+1.
                ; Evidence: evidence/asctape_pc.out, evidence/asctape_pc2.out.
                ld      a,(hl)
                call    upcase
                cp      'A'
                jr      c,mk_nolet          ; below 'A': no keyword starts there
                cp      'Z'+1
                jr      nc,mk_nolet
                ld      c,a
                push    iy
                push    hl
                pop     iy                  ; IY = the source start, kept
                ld      hl,kwtable
mk_entry:
                ld      a,(hl)              ; keyword length (0 = end of table)
                or      a
                jr      z,mk_none
                ld      b,a                 ; B = klen
                inc     hl                  ; HL -> its first char (stored uppercase)
                ld      a,c
                cp      (hl)
                jr      z,mk_try
mk_skip:                                    ; HL -> the first char, B = klen
                ld      a,b
                add     a,l
                ld      l,a
                adc     a,h
                sub     l
                ld      h,a                 ; HL -> the token-length byte
                ld      a,(hl)
                inc     a                   ; skip [tlen][tokens]
                add     a,l
                ld      l,a
                adc     a,h
                sub     l
                ld      h,a                 ; HL -> the next entry
                jr      mk_entry
mk_try:
                push    hl                  ; [the keyword's first char]
                push    iy                  ; [source start]
mk_cmp:
                ld      a,(iy+0)            ; source char
                call    upcase              ; case-fold before comparing (keeps B, C)
                cp      (hl)                ; keyword char (stored uppercase)
                jr      nz,mk_fail
                inc     hl
                inc     iy
                djnz    mk_cmp
                ; matched: HL -> token-length byte, IY advanced past the keyword
                pop     bc
                pop     bc                  ; discard both saves
                ld      b,(hl)              ; token length
                inc     hl                  ; HL -> token bytes
                ld      c,(hl)              ; remember first token byte
mk_emit:
                ld      a,(hl)
                ld      (de),a
                inc     hl
                inc     de
                djnz    mk_emit
                push    iy
                pop     hl                  ; HL = the source past the keyword
                ld      a,c                 ; A = first token byte
                pop     iy                  ; restore caller IY
                scf
                ret
mk_fail:
                pop     iy                  ; the source start
                pop     hl                  ; the keyword's first char
                dec     hl
                ld      b,(hl)              ; B = klen again
                inc     hl
                jr      mk_skip             ; (C is still the first char: upcase keeps it)
mk_none:
                push    iy
                pop     hl                  ; HL = the source start, unmoved
                pop     iy                  ; restore caller IY
mk_nolet:
                or      a                   ; CF clear (no match)
                ret

; --- branch_lineno: arm line-number mode after a branch keyword --------------
; in:  A = first token byte just emitted by match_kw
; out: TKLNUM armed if the keyword is one of the fourteen arming words; else
;      unchanged. HL/DE are not touched: the mode does its work back in tk_loop,
;      one character at a time.
;
; The arming words are GOTO GOSUB THEN RESTORE RUN RESUME LIST RETURN ERL ELSE
; LLIST DELETE AUTO RENUM, a list rather than a range or threshold
; (docs/lnref-msx1-characterization.md §1.1). ELSE is reached by its first token
; byte, which is COLON.
;
; After a branch keyword every digit run in the statement is a line-number
; reference, whatever stands between them (`20 GOTO 1+5` -> $0E,0001 <F1>
; $0E,0005; `20 GOTO 1.5.7` -> three of them). So this routine only arms the
; mode: tk_loop already copies blanks, commas and punctuation verbatim, and
; `ON KEY GOSUB 100,,600` works because the ',' characters are copied and the 600
; is still inside the mode.
;
; bl_acc..bl_done is a second copy of program.asm's parse_lineno, deliberately:
; the two live in different ROMs. It is entered from tk_loop's digit arm and
; returns there.
branch_lineno:
                cp      GOTO_TOKEN
                jr      z,bl_yes
                cp      GOSUB_TOKEN
                jr      z,bl_yes
                cp      THEN_TOKEN
                jr      z,bl_yes
                cp      RESTORE_TOKEN
                jr      z,bl_yes
                cp      RUN_TOKEN
                jr      z,bl_yes
                cp      RESUME_TOKEN        ; RESUME <line> / RESUME 0: crunch the
                jr      z,bl_yes            ; following number as $0E, like GOTO.
                                            ; RESUME NEXT / bare RESUME are
                                            ; unaffected (no digit follows, so the
                                            ; mode simply never fires).
                ; Four more, measured by walking all 162 reserved words
                ; (docs/spec-basic-lnref.md §2).
                ;
                ; The set must stay a list of `cp`s: every arming token has a
                ; non-arming neighbour: IF ($8B) sits between GOTO ($89) and
                ; RETURN ($8E); ERROR ($A6) abuts RESUME ($A7); TO ($D9) abuts
                ; THEN ($DA); ERR ($E2) abuts ERL ($E1).
                cp      LIST_TOKEN          ; LIST [<line>[-<line>]] -- the args are
                jr      z,bl_yes            ; ignored (ex_list), but the bytes
                                            ; round-trip through LIST
                cp      RETURN_TOKEN        ; RETURN <line> -- only the crunch
                jr      z,bl_yes            ; exists (ex_return ignores its argument)
                cp      ERL_TOKEN           ; IF ERL=<line> -- the $0E lands inside an
                jr      z,bl_yes            ; expression (ev_f accepts $0B..$0E,
                                            ; basic/expr.asm)
                ; ELSE crunches to COLON,$A1 and match_kw hands us the first
                ; token byte, so the test is `cp COLON`. Safe because
                ; branch_lineno is reached only from the match_kw success path and
                ; "ELSE" is the only kwtable.inc entry whose first token byte is
                ; COLON; tk_apos writes its own COLON without coming through here,
                ; and a bare ':' typed in a statement goes through tk_copy, which
                ; clears the mode.
                cp      COLON               ; ELSE <line> -- if_false (basic/interp.asm)
                jr      z,bl_yes            ; tests for the $0E this emits; without it
                                            ; `IF 0 THEN 20 ELSE 30` is a Syntax error
                ; The last four (docs/spec-basic-kwgap4.md §2). $A7..$AA is a
                ; contiguous arming run (RESUME/DELETE/AUTO/RENUM) but stays four
                ; `cp`s: a range test would also arm any byte later added inside
                ; the span, and the measured set has non-arming neighbours on the
                ; far side of its boundaries (ERROR $A6, DEFSTR $AB).
                ;
                ; Each of the four has a stmt_table row (ex_llist / ex_delete / ex_auto /
                ; ex_renum), which parses what the crunch armed.
                cp      LLIST_TOKEN         ; LLIST [<line>[-<line>]]
                jr      z,bl_yes
                cp      DELETE_TOKEN        ; DELETE <line>[-<line>]
                jr      z,bl_yes
                cp      AUTO_TOKEN          ; AUTO [<start>][,<inc>] -- the increment
                jr      z,bl_yes            ; is stored as $0E as well:
                                            ; nothing here knows what the digits mean
                cp      RENUM_TOKEN         ; RENUM [<new>][,[<old>][,<inc>]]
                jr      z,bl_yes
                ret                         ; not a branch keyword
bl_yes:
                ld      a,1                 ; arm line-number mode
                ld      (TKLNUM),a
                ret
bl_num:
                ; Entered from tk_loop's digit arm with the mode armed and HL on
                ; the first digit. tk_loop copies a ',' verbatim like any other
                ; punctuation and the next digit run re-enters here on its own,
                ; which is what makes `ON KEY GOSUB 100,,600` and
                ; `ON STRIG GOSUB ,300` work without an empty-slot case.
                push    de                  ; park dest while accumulating
                ld      de,0                ; DE = value
bl_acc:
                ; A reference takes another digit only while the value would stay
                ; <= LINENO_CEIL. The digit that would exceed it is not consumed:
                ; the reference ends and, the mode still being armed, that digit
                ; begins a new one (`GOTO 99999` is $0E,9999 then $0E,9).
                ;
                ; Tested before the character is fetched, which matters: the
                ; blank lookahead below commits to a whole run of blanks once it
                ; sees a digit past it, so a ceiling tested on the digit would
                ; already have swallowed the blank, and `20 GOTO 6 5 5 3 0` keeps
                ; its blank between the two references on both machines
                ; (`<0E><99><19>` ' ' `<0E><00><00>`).
                ;
                ; The bound is the accumulator's, not the value's: see
                ; LINENO_ACC_STOP (basic/sysvars.inc).
                ld      a,d
                cp      high LINENO_ACC_STOP
                jr      c,bl_ac_char
                jr      nz,bl_done
                ld      a,e
                cp      low LINENO_ACC_STOP
                jr      nc,bl_done
bl_ac_char:
                ld      a,(hl)
                call    is_digit_cf
                jr      nc,bl_ac_blank
                sub     '0'
                ld      c,a
                push    hl
                call    tkf_mul10           ; DE = DE*10 + C (overflow/tkfloat.asm)
                pop     hl
                inc     hl
                jr      bl_acc
bl_ac_blank:
                ; A blank inside a line-number reference is transparent, as in the
                ; leading line number: `GOTO 1 0` crunches to $0E,$000A,
                ; byte-identical to `GOTO 10`.
                ;
                ; As in parse_lineno, the run is transparent only when it ends in
                ; a digit: blanks before the number are copied verbatim by bl_yes
                ; (`GOTO   10` keeps all three), and so must a run that merely
                ; trails the number. Commit to the run only after looking past it.
                cp      ' '
                jr      nz,bl_done
                push    hl
bl_ac_lp:
                inc     hl
                ld      a,(hl)
                cp      ' '
                jr      z,bl_ac_lp
                call    is_digit_cf
                jr      nc,bl_ac_end
                pop     af                  ; a digit follows -> keep the advanced HL
                jr      bl_acc
bl_ac_end:
                pop     hl                  ; the run is not ours; bl_yes copies it
bl_done:
                ld      b,d
                ld      c,e                 ; BC = line number
                pop     de                  ; restore dest cursor
                ld      a,LINENO_TOKEN      ; $0E
                jp      tk_emit3            ; $0E, value LE (overflow/tkfloat.asm), then
                                            ; tkf_done = tk_loop (TKVALEND is 0 here)
