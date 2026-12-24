; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; strvar.asm -- the evaluator's string operands: a literal, a string variable or element,
; INPUT$ (str_inputd), MKI$ / MKS$ / MKD$ (str_mkf) and DSKI$ (str_dski); also the two small
; routines relink and trace_line.
;
; A string value is a [length][pointer] descriptor: STRPTR points at it and FACTYP is 3.
; The variables are in basic/vars.asm, the string space in sub/strheap.asm.
;
; Clean-room: original code. String *semantics* are from the public MSX-BASIC
; language reference; the descriptor + store layout are zerobas' own design (the
; reference's heap layout is not reproduced -- ours is in sub/strheap.asm and is
; not a copy of it). No disassembly.

; --- the string operands of ev_f (basic/expr.asm) -----------------------------
; Each arm is entered with HL (and IX) on its token and leaves through str_eval_ok with
; HL past the operand and STRPTR -> its descriptor. Clobbers A, BC, DE, HL.
ev_f_lit:                                   ; a literal
                push    ix
                pop     hl
                jp      str_eval_lit        ; in the low region (str-engine.asm)
; a string name, keyed by ev_f_name: BC = key, HL past the name
ev_f_svar:
                ld      a,(hl)
                cp      '('
                jp      z,str_eval_arr      ; string array-element rvalue (basic/arrays.asm;
                                            ; docs/spec-basic-arrays-slice3-strings.md
                                            ; §5.2). Only a plain `$` name reaches
                                            ; here (function tokens dispatch earlier),
                                            ; so a `(` is unambiguously a subscript
                push    hl                  ; guard cursor across the lookup
                ; A FIELDed variable's own descriptor points into its channel's
                ; record (block+9+offset, written by FIELD as on the CF-3300), so
                ; this one read serves FIELDed and ordinary variables alike.
                call    str_get_key         ; HL -> [len][ptr] descriptor
                ld      (STRPTR),hl
                pop     hl
; str_eval_ok -- every string arm's exit: the operand is a string, IX past it.
str_eval_ok:
                push    hl
                pop     ix
                ld      a,3
                ld      (FACTYP),a
                ret

; --- INPUT$(n[,[#]f]): read EXACTLY n raw bytes as a string ---------------------
; Reached from ev_f when the operand is the INPUT token ($85). "INPUT$" crunches
; to INPUT ($85) + '$' ($24), not a dedicated token (oracle: VG-8020 + zerobas both
; emit $85 $24). The form without a channel reads the keyboard.
; Unlike INPUT#/LINE INPUT#, INPUT$ does no delimiter handling -- it takes n bytes
; verbatim and the file cursor advances by n. The bytes go into a string-space
; TEMP allocated before the first is read. HL is the string-eval cursor; the numeric
; args use `eval` (which saves/restores IX); fat_io_getbyte's CALSLT clobbers
; everything, so the count rides the Z80 stack from its eval to the read, then the
; temp's own length byte and B (pushed around each byte), and the cursor is guarded
; on the stack too. The count is not a RAM cell, because INPUT$ can nest inside its
; own channel expression (`INPUT$(3,#VAL(INPUT$(1)))`). CF-3300-validated.
; --- MKI$(n): pack a 16-bit integer into a 2-byte little-endian string -----------
; MKI$(n) returns the 2-byte string [lo][hi] of n; the inverse is CVI
; (basic/expr.asm). The numeric arg uses `eval` (saves/restores IX); the 2-byte
; result fills the STRSCR [len][bytes] descriptor (binary-safe: len-prefixed, so a
; $00 byte is fine). HL is guarded across the STRSCR write. CF-3300-validated.
; --- MKI$ / MKS$ / MKD$: the value's STORED BYTES, as a string ---------------
; docs/spec-basic-mksd.md. One body, parameterised by C = the byte count, because
; the three verbs differ only in how many bytes and what the argument is coerced to.
;
; The byte count is the FACTYP code: MSX numbers the types 2/4/8 and the widths are
; 2/4/8, so `C` serves as both and no second table is needed.
;
; MKS$/MKD$ emit exactly what the variable store holds, measured on the CF-3300:
; `MKS$(1.5)` reads back `65 21 0 0`, which is what `PEEK(VARPTR(A!))` gives for
; `A!=1.5` on all three machines (docs/spec-basic-faczero.md §0). The coercion is the
; same pair `var_store_fac` uses (widen, then round/pack to the target precision).
; `MKS$(0)` is `0 0 0 0` on the reference.
str_mki:        ld      c,2
                jr      str_mkf
str_mks:        ld      c,4
                jr      str_mkf
str_mkd:        ld      c,8
str_mkf:
                call    inc_skip_paren     ; past the name AND any spaces before '('
                                            ; (both references accept `LEFT$ ("AB",1)`)
                jp      nz,ev_f_empty
                inc     hl
                push    bc                  ; C (the width) across the argument eval
                call    eval_any            ; DE = n if int; FAC/FACTYP otherwise
                pop     bc
                ld      a,(hl)
                cp      ')'
                ; Anything but `)` here is `Syntax error` on the CF-3300 (`MKI$(1,1)`
                ; reads (2, 20) there); not a type error.
                ; Evidence: evidence/t6enum_b3.out.
                jp      nz,stmt_error
                inc     hl                  ; HL past ')'
                push    hl                  ; guard the cursor
                ; The three verbs belong to the disk ROM (docs/disk/disk-code-home.md §3),
                ; reached through a hook each as MS-BASIC reaches them: the argument as it
                ; was evaluated, VALTYP 2 with the integer at DAC+2 or a float in DAC. The
                ; handler builds the string with BASIC's published cells (FRETOP, TEMPPT)
                ; and leaves by the function exit, which drops the word under its call
                ; frame and returns to the next one, with DAC+2 = the descriptor, VALTYP 3.
                ; Unclaimed the cell is a bare `ret` and takes the word the exit would have
                ; dropped: mkf_none, so a diskless zerobas raises Illegal function
                ; call, as the reference does.
                ; Evidence: docs/archive/disk/disk-basic-hooks.md, "The three exits", "A string result".
                ld      a,(FACTYP)
                cp      3
                jp      z,dsk_badtype       ; a string
                cp      2
                jr      nz,mkf_sel
                ld      (FAC+2),de          ; an integer: DAC+2
                ; The hook address cannot be carried in a register from the entry stub
                ; (`eval` owns IX as its token cursor), so it is selected here from the
                ; width in C.
mkf_sel:
                ld      a,c
                ld      hl,H_MKI
                cp      2
                jr      z,mkf_hook
                ld      hl,H_MKS
                cp      4
                jr      z,mkf_hook
                ld      hl,H_MKD
mkf_hook:
                push    ix                  ; the evaluator's; the CALLF clobbers IX and IY
                push    iy
                ld      de,mkf_back
                push    de                  ; where the function exit returns
                ld      de,mkf_none
                push    de                  ; the word it drops; unclaimed, the cell's `ret` takes it
                ; HL = the MKI$ / MKS$ / MKD$ hook cell, by width (mkf_sel)
                ; z80flow: targets H_MKI H_MKS H_MKD
                jp      (hl)
mkf_none:
                pop     de                  ; mkf_back, which nobody took
                pop     iy
                pop     ix
                ld      a,5                 ; Illegal function call
                jp      raise_now
mkf_back:
                ei                          ; a CALLF returns DI
                pop     iy
                pop     ix
                ld      hl,(FAC+2)          ; the descriptor, a temporary on TEMPST
                jp      str_pub_ok
str_eval_maybe_inputd:
                inc     hl                  ; tentatively past the INPUT token
                ld      a,(hl)
                cp      '$'
                jp      nz,ev_f_empty       ; INPUT alone: Syntax error
                call    inc_skip_paren     ; past the name AND any spaces before '('
                                            ; (both references accept `LEFT$ ("AB",1)`)
                jp      nz,ev_f_empty
                inc     hl
                ; The count is a BYTE argument, typed at the eval -- a string is 13,
                ; 70000 is 6, 256 / -1 are 5, all before the channel is looked at
                ; (`INPUT$(256,#1)` with #1 closed: 5 on the CF-3300, not 59). Only 0
                ; waits for the read, below.
                call    eval_byte_checked   ; A = E = n (0..255); HL past it
                push    af                  ; [n]: each INPUT$ keeps its own count,
                                            ; across the channel eval below
                call    skip_comma          ; Z iff ','; skips spaces first
                jr      z,sid_filef
                ; `)` here is the console form (`A$=INPUT$(1)` reads a key on both
                ; references). It reuses the file form's loop: sid_read's loop
                ; (`sidr_lp`) already consumes n bytes through the ARL_GETBYTE
                ; vector, so the console form points that vector at the keyboard and
                ; joins at sid_read. No channel, so no fch_check or fch_select.
                cp      ')'
                jp      nz,ev_f_empty        ; anything else after the count: Syntax error
                inc     hl                  ; HL past ')'
                push    hl                  ; guard the eval cursor; str_pub_ok pops
                ld      hl,chget_getbyte
                ld      (ARL_GETBYTE),hl
                jr      sid_read
sid_filef:
                ; The `#` is optional and spaces may follow the comma (the documented
                ; form is INPUT$(n[,[#]f])); the CF-3300 reads the file for
                ; `INPUT$(5,1)` and `INPUT$(5, #1)`.
                rst     $10                 ; CHRGTR: past ',' and spaces; A = (HL)
                cp      '#'
                jr      nz,sid_fnum         ; no '#': the file number starts here
                inc     hl
sid_fnum:
                call    eval_byte_arg       ; DE = channel f; HL advanced
                ld      a,(hl)
                cp      ')'
                jp      nz,ev_f_empty        ; anything else after the count: Syntax error
                inc     hl                  ; HL past ')'
                call    fch_check           ; 5 / 59 / 52 for a bad channel. We are
                                            ; already past the ')', so this is a
                                            ; raise, not a Syntax error
                push    hl                  ; guard the eval cursor (fch_select + CALSLT)
                ; Classify the channel BEFORE fch_select: a not-open (or device) slot
                ; must not be selected (see fch_mode_class's header). Measured
                ; reference rule: mode 1 reads; RANDOM is ERR 61; every other open
                ; mode is ERR 55, except a CAS: channel opened FOR INPUT
                ; (CAS_IN_MODE = 8), which the CF-3300 reads (`OPEN"CAS:D"FOR INPUT
                ; AS#3 : A$=INPUT$(1,#3)` returns the tape's first byte). The `cp 1`
                ; below is a whitelist of one; the CAS_IN_MODE arm follows it.
                ; Evidence: evidence/casfch_probe.py.
                call    fch_mode_class      ; A = FCH_MODES[E]; ERR 59 if NOT OPEN
                cp      1                   ; open FOR INPUT -> read it
                jr      z,sid_ok
                cp      CAS_IN_MODE         ; OPEN"CAS:" FOR INPUT reads on the
                jr      z,sid_cas           ; reference too (measured on the CF-3300)
                cp      4
                ld      a,55                ; input past end (modes 2/3/5/6 alike)
                jr      nz,sid_raise
                call    fch_select_e
                call    rnd_ext             ; 61, or a cartridge's file
                jr      sid_ok
sid_badmode:                                ; EOF() raises here too
                ld      a,61                ; bad file mode (RANDOM)
sid_raise:
                jp      raise_error         ; no `pop hl` -- raise_error resets SP
sid_cas:
                ; No fch_select on a cassette channel: it owns no fat.asm ctx and
                ; selecting it would LDIR garbage over the globals (input_common's
                ; own arm skips it for the same reason, basic/files.asm).
                call    arl_set_src         ; A = CAS_IN_MODE -> cas_in_getbyte
                jr      sid_read
sid_ok:
                call    fch_select_e        ; hands back the mode, the 1 we had
                call    arl_set_src         ; A = 1 -> fat_io_seqbyte
                ld      a,2                 ; INPUT$ reads RAW -- the CR-LF
                ld      (FCH_RDMODE),a      ; pair is two bytes of data to it
sid_read:
                ; A count of 0 is ERR 5 on the CF-3300 and VG-8020 (`INPUT$(0)`, and
                ; `INPUT$(0,#1)` on an open channel). Raised here, at the read,
                ; because the reference checks the channel first for this one value:
                ; `INPUT$(0,#1)` with #1 not open is 59 on both.
                ; Evidence: probes/disk/disk_probe_inputdn.py.
                pop     de                  ; the cursor
                pop     af                  ; A = n
                push    de                  ; the cursor back on top, for sfi_done
                or      a
                jp      z,gb_illegal        ; 5 (raise_error resets SP)
                ; The result is a TEMP in string space, allocated before a byte is
                ; taken (as INKEY$ does, and the reference): with no room it raises 14
                ; and leaves the typed keys queued (`CLEAR 10:A$=INPUT$(30)` on the
                ; VG-8020 answers 14 without consuming them).
                ; Evidence: evidence/inpoom_probe.out.
                call    str_temp_alloc      ; A = n -> HL = the temp, DE = its body
                ld      (STRPTR),hl
                ld      b,(hl)              ; B = n, the temp's [len]
                ex      de,hl               ; HL = the body
sidr_lp:
                push    bc
                push    hl
                call    arl_getbyte         ; through the vector (console, a CAS: or a
                pop     hl                  ; disk channel; CALSLT clobbers every
                pop     bc                  ; register)
                jp      c,gp_past_eof       ; the end before n bytes is 55, and the
                                            ; target keeps its old value (a raise:
                                            ; raise_error resets SP)
                ld      (hl),a
                inc     hl
                djnz    sidr_lp
                jp      sfi_done            ; pop the cursor, then str_eval_ok
; sidr_done: the STRSCR loop's tail, used by read_into_strscr's `ris_done` alias
; (basic/files.asm, INPUT # / LINE INPUT #).
sidr_done:
                ld      a,(IN_RDLEN)
                ld      (STRSCR),a          ; descriptor length
                ret
; pl_exit: PLAY's success exit, entered only by play.asm's `jp pl_exit`. It compares
; a label, so it works at any address.
; pin: everything after this point in the segment keeps its address, so no `jr`
; spanning the pin grows.
; Evidence: tools/pin_plan.py.
pl_exit:
                ex      (sp),hl             ; HL = the word under the cursor, which
                                            ; is parked in its place
                ld      a,l
                cp      low bp_ret
                jr      nz,ple_stmt
                ld      a,h
                cp      high bp_ret
ple_stmt:
                ex      (sp),hl             ; the word back, HL = the cursor
                ret     z                   ; called from basicint_play -> bp_ret
                jp      exec_stmt           ; the PLAY statement: chain the next one

; print_strval (emit the descriptor at STRPTR via CHPUT) is in the low region
; (basic/str-engine.asm), as are strscr_desc and pu_deref_body; print.asm reaches
; it by in-slot call.

; relink and trace_line are described where they are used: basic/program.asm and
; basic/missing.asm.
relink:
                ld      c,LE_OP_RELINK      ; in C, as le_call_op passes it
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LINEEDIT)
                ret
trace_line:
                push    hl                  ; guard the token cursor
                ld      a,'['
                rst     $18
                call    cur_lineno          ; HL = the line number
                call    ln_div_entry
                ld      a,']'
                rst     $18
                pop     hl
                ret
