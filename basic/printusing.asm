; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; printusing.asm -- PRINT USING formatted output: the resident driver.
;
;   PRINT USING <format$> ; <value> [ ; <value> ]...
;
; The format string is scanned left to right: literal characters are emitted as-is,
; and "fields" are replaced by successive values from the list. Fields:
;   #...#    numeric field, width = the count of '#'. The value is right-justified;
;            a value that does not fit is printed in full preceded by '%'. The
;            field can also carry a decimal point, a thousands comma, a leading or
;            trailing sign, `**` fill, `$$` and a `^^^^` exponent, which pu_to_field
;            (basic/pu-render.inc, a sub-ROM tenant) recognises.
;   \...\    fixed-width string field, width = 2 + the characters between the
;            backslashes. The string is left-justified and space-padded (truncated
;            if longer than the field).
;   !        the first character of the string value.
;   &        the whole string value (variable width).
; When the value list still has values after the format ends, the format repeats
; from the start (so e.g. "## " applied to 1,2,3 gives " 1  2  3 "). When the values
; run out, the remaining literal text up to the next field is emitted and output
; stops. A trailing ';' suppresses the closing newline, exactly like PRINT.
;
; What is in this file: ex_print_using (the head, with its error cases for a missing
; or non-string format, a bad separator, and a format with no field), pu_main (one
; value per field, cycling the format), pu_hold_fmt, pu_do_number (an integer takes
; pu_fmt_int; anything else goes to the sub-ROM number renderer), and pu_do_string.
; Padding and emission of the finished field are done by sub-ROM tenants whose
; output is drained through print_string, so the output sink is honoured.
;
; PRINT# USING (the file form) is supported: ex_print (basic/print.asm) dispatches a
; USING after a #channel here with PRDEST=1, so the formatter streams through pchar
; to the file. Checked byte-for-byte on the CF-3300.
;
; Clean-room: original code. Field semantics follow the public MSX-BASIC language
; reference; the USING token ($E4) is oracle-locked to the VG-8020 crunch. The
; integer formatter reuses print.asm's div10. No disassembly.
;
; Entry: ex_print_using, HL -> the USING token (ex_print dispatched here).

BACKSLASH       equ     $5C                 ; '\' (avoid the assembler's escape char)

; pu_deref_body ([len][ptr] -> body) is in the low region (basic/str-engine.asm);
; the string-field sites below reach it by in-slot call.

; Error cases of the head, as the VG-8020 and CF-3300 answer them
; (docs/spec-basic-pusing.md):
;
;   no format at all (EOL or ':')                     -> 24 Missing operand
;   format present but not a string                   -> 13 Type mismatch
;   format present, separator absent or ','           ->  2 Syntax error
;   ';' present, no values, format has a field        -> 24 Missing operand
;   ';' present, format has no field (values or not)  ->  5 Illegal function call
;
; A ',' is not a separator between the format and the values, though it is between
; values: `PRINT USING"##",5` is ERR 2, `PRINT USING"##";1,2` is fine.
ex_print_using:
                inc     hl                  ; past the USING token
                ; The EOL/':' test comes first so that an NC from str_eval below can
                ; only mean "present but not a string" (ERR 13).
                call    req_operand         ; `PRINT USING` / `PRINT USING:` -> ERR 24
                call    str_eval            ; STRPTR -> the format [len][bytes]
                jp      nc,type_mismatch_error  ; `PRINT USING 5` -> ERR 13
                push    hl                  ; guard the token cursor
                call    pu_hold_fmt         ; keep the format where it is
                pop     hl                  ; HL = cursor past the format operand
                ; only ';' separates the format from the value list
                call    skip_spaces
                cp      ';'
                jp      nz,stmt_error       ; ',' / EOL / a bare value -> ERR 2
                inc     hl
                xor     a
                ld      (PU_POS),a          ; (PU_FLAGS: pu_to_field clears it
                                            ; before any reader runs)
                ; a field-less format is an error whether or not values follow (ERR 5);
                ; without the ';' the separator test above already gave ERR 2
                push    hl                  ; pu_has_field clobbers HL (the token cursor)
                call    pu_has_field
                pop     hl
                jp      nc,pu_ifc           ; no field -> ERR 5, values or not
                ; a field is present, so at least one value is required; pu_main's own
                ; end-of-list test cannot serve, as pu_msep reaches it after a legal
                ; trailing separator
                call    req_operand         ; `PRINT USING"##";` -> ERR 24
; --- main loop: one value per field, cycling the format ---------------------
pu_main:
                call    skipsp_test
                jr      z,pu_endlist        ; end of line
                cp      COLON
                jr      z,pu_endlist        ; next statement
                push    hl                  ; pu_to_field clobbers HL (the token cursor)
                call    pu_to_field         ; emit literals up to the next field
                pop     hl
                jr      c,pu_endlist        ; (defensive: no field -> stop)
                ld      a,(PU_TYPE)
                and     $03                 ; bit2 is a numeric-field modifier, not a type
                jr      z,pu_mnum
                call    pu_do_string
                jr      pu_msep_chk
pu_mnum:
                call    pu_do_number
pu_msep_chk:
                call    skip_spaces
                cp      ';'
                jr      z,pu_msep
                cp      ','
                jr      nz,pu_endlist       ; no separator -> value list done
pu_msep:
                inc     hl
                jr      pu_main
pu_endlist:
                ; Z = the list ended on a trailing separator: only pu_main's EOL/':'
                ; exits arrive Z (pu_main is re-entered only from pu_msep, and
                ; req_operand refused EOL/':' on the first pass). `jr nz` (no
                ; separator) and pu_to_field's no-field exit (A=1, `or a`) arrive NZ.
                push    af                  ; Z = suppress the newline
                push    hl                  ; pu_emit_tail clobbers HL (the token cursor)
                call    pu_emit_tail        ; trailing literals up to the next field
                pop     hl
                pop     af
                call    nz,print_crlf       ; (pchar keeps every register: HL survives)
                call    skip_spaces
                cp      COLON
                jp      z,exec_stmt         ; HL on ':' -> step into the next statement
                ret

; pu_ifc is an alias of gb_illegal (equ in basic/aliases-early.inc).

; --- pu_hold_fmt: name the format for the statement --------------------------
; The format is used where it is, with no length limit. It must survive the values'
; evaluation, which can run the GC (it moves heap bodies) and reuses RVDESC. A body
; below the heap (a literal in the program text, or a READ-by-reference string)
; cannot move, so its descriptor is copied into PU_FDESC. Anything else becomes an
; owned temp-stack entry (str_snapshot_arg keeps one that already is, and copies a
; variable's body); the GC keeps a temp's ptr current and the next statement pops it.
; PU_FMTD names whichever; every reader re-reads the ptr through it.
; in: STRPTR -> the format's descriptor. Clobbers AF, BC, DE, HL.
; Evidence: scratchpad/pulong_probe.out, tools/dupspan_indep.py.
pu_hold_fmt:
                ld      hl,(STRPTR)
                ld      a,(hl)
                ld      (PU_FMTLEN),a
                call    pu_deref_body       ; HL = the body
                ld      de,(FRETOP)
                or      a
                sbc     hl,de
                jr      nc,phf_snap         ; in (or above) the heap: it can move
                ld      hl,(STRPTR)
                ld      de,PU_FDESC
                ld      bc,3
                ldir
                ld      hl,PU_FDESC
                jr      phf_set
phf_snap:
                call    str_snapshot_arg    ; HL = the owning temp entry
phf_set:
                ld      (PU_FMTD),hl
                jp      check_expr_errors   ; a snapshot can run out of string space

; pu_has_field -- CF set iff the format's PU_FMTLEN bytes contain a field char
; (#/!/&/\). Clobbers A, B, DE, HL.
pu_has_field:
                ld      hl,(PU_FMTD)
                call    pu_deref_body       ; HL = the format's current body
                ld      a,(PU_FMTLEN)
                ld      b,a
                or      a
                ret     z                   ; empty -> CF clear
phf_lp:
                ld      a,(hl)
                cp      '#'
                jr      z,phf_yes
                cp      '!'
                jr      z,phf_yes
                cp      '&'
                jr      z,phf_yes
                cp      BACKSLASH
                jr      z,phf_yes
                inc     hl
                djnz    phf_lp
                or      a                   ; CF clear -> no field
                ret
phf_yes:
                scf
                ret

; --- pu_to_field / pu_emit_tail: the PRINT USING format literal-scanners ------
; docs/spec-evict-printusing.md. Both are leaves that live in sub-ROM page 0
; (sub/printusing.asm). The resident stubs CALSLT the tenant, which emits the
; literals into DETOKBUF, then drain DETOKBUF through print_string, honouring PRDEST
; (so PRINT# USING's file form is unaffected).
pu_to_field:
                call    sr_inl0             ; tenant: emit leading literals -> DETOKBUF,
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_PU_TOFIELD)
                                            ; set PU_TYPE/PU_W/PU_POS, A = no-field flag
                jp      c,subrom_absent_error
                push    af                  ; guard the tenant's answer across the drain
                call    print_dbwin         ; drain literals -> pchar (PRDEST sink)
                ld      a,(DB_MORE)         ; the scanner stopped because the window was
                or      a                   ; full, not at a field --
                pop     bc                  ; B = 0 field found / 1 none / 2 too wide
                jr      nz,pu_to_field      ; drained: scan on from PU_POS
                ld      a,b
                cp      2
                jp      z,pu_ifc            ; a field over 24 wide -> ERR 5
                or      a
                ret     z                   ; field -> CF clear
                scf                         ; no field -> CF set (pu_main: jr c,pu_endlist)
                ret
pu_emit_tail:
                ld      ix,SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_PU_TAIL
                jp      detok_emit

; pu_do_number -- eval the next value and emit it right-justified in PU_W; '%' + full
; number on overflow. HL = token cursor (guarded across div10). Clobbers everything.
pu_do_number:
                call    eval                ; DE = value; HL advanced
                ; raise the value's deferred fault here: a string in a numeric field
                ; (`PRINT USING "##";"AB"`) would otherwise surface at the next
                ; statement boundary, naming the wrong line in ERL
                ; Evidence: scratchpad/resnexteol_measure.out.
                call    check_expr_errors
                push    hl                  ; guard the token cursor
                ; --- route by type ---------------------------------------------
                ; An integer (FACTYP=2) takes the cheaper resident path. Anything
                ; else -- a fraction, or a magnitude past int16 -- goes to the
                ; sub-ROM renderer, which formats with the main ROM's flt_fmt and
                ; rounds half-up. docs/spec-basic-pufloat.md §5.
                ld      a,(FACTYP)
                cp      2
                jr      nz,pu_num_flt
                ; an integer with a `##.##` or `#,###` format still needs the
                ; renderer (` 5.00`, not ` 5`). Its value is in DE, which CALSLT
                ; destroys, so widen and pack it into FAC first.
                ld      a,(PU_FLAGS)
                and     $C0                 ; bit6 `.` or bit7 `,` -- either one
                jr      z,pu_num_int        ; needs the renderer
                call    widen_and_finalize  ; widen DE and round into FAC
pu_num_flt:
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_PUNUM)
                ld      b,a                 ; the rendered length
                jr      pu_num_typed
pu_num_int:
                ; pu_fmt_int is shared with STR$ (basic/str-engine.asm), which reads
                ; its result from NUMBUF, so that buffer must stay. The result is at
                ; most 7 bytes ("-32768"); only the renderer needs the wide buffer,
                ; so copy across.
                call    pu_fmt_int          ; NUMBUF = "[-]digits",0 ; B = length
                ld      hl,NUMBUF
                ld      de,PU_NUM
                ld      c,b
                inc     c                   ; digits + the 0 terminator
                ld      b,0
                ldir
pu_num_typed:
                ; `+`/`-` sign placement, done sub-side over PU_NUM. Returns the new
                ; length in A.
                ld      a,(PU_FLAGS)
                bit     3,a
                jr      z,pu_num_nosign
                call    sc_inl0             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_PUSIGN)
                ld      b,a                 ; the rewritten length
pu_num_nosign:
                ; the pad + emit is a sub-ROM tenant: it builds the finished field
                ; into DETOKBUF and this stub drains it through print_string,
                ; honouring PRDEST (a tenant cannot call `pchar`: one of BIOS page 0
                ; and main page 1 is always switched out under a tenant)
                call    sc_inl0             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_PUEMIT)
                call    print_dbwin
                pop     hl
                ret

; pu_fmt_int -- DE (signed 16) -> NUMBUF as "[-]digits",0; returns B = length.
; Reuses print.asm's div10 (which clobbers A,B,HL), so the length is derived from the
; final write pointer rather than counted in a register.
pu_fmt_int:
                ld      hl,NUMBUF
                bit     7,d
                jr      z,pfi_pos
                ld      (hl),'-'
                inc     hl
                call    neg_de              ; DE = magnitude (neg_de keeps HL = NUMBUF+1)
pfi_pos:
                ld      (PU_WP),hl          ; digits start
                ex      de,hl               ; HL = magnitude
                call    dgt_push            ; the shared digit loop
                ld      hl,(PU_WP)
pfi_wr:
                pop     af
                cp      $FF
                jr      z,pfi_done
                add     a,'0'
                ld      (hl),a
                inc     hl
                jr      pfi_wr
pfi_done:
                ; the digits dgt_push left are popped up to its $FF sentinel
                ; z80flow: depth 0
                ld      (hl),0              ; terminate
                ld      de,NUMBUF
                or      a
                sbc     hl,de
                ld      b,l                 ; B = length
                ret

; pu_do_string -- eval the next value as a string and emit it per PU_TYPE:
;   1 '&' whole, 2 '!' first char, 3 '\..\' fixed PU_W (left-justified, space-pad).
; pchar preserves all registers, so the B/C/HL loop counters survive each emit.
pu_do_string:
                call    str_eval            ; STRPTR -> the value [len][bytes]
                jr      c,pus_isstr
                ; a number in a string field is Type mismatch (13), but the value is
                ; evaluated first so its own fault wins: `PRINT USING "!";1/0` is
                ; Division by zero (11). str_eval declined with HL at the operand
                ; (an absent one never reaches here: ERR 24 already).
                ; Evidence: scratchpad/pustype2_measure.out.
                call    eval                ; the one evaluation; a raise stops here
                call    check_expr_errors   ; a deferred fault of the value first
                jp      type_mismatch_error
pus_isstr:
                push    hl                  ; guard the token cursor
                ld      a,(PU_TYPE)
                cp      1
                jr      z,pus_whole
                cp      2
                jr      z,pus_first
                ; '\..\' fixed-width field
                ld      hl,(STRPTR)
                ld      a,(hl)
                ld      c,a                 ; C = source length
                call    pu_deref_body       ; HL -> source bytes
                ld      a,(PU_W)
                ld      b,a                 ; B = field width
pus_fx_lp:
                ld      a,b
                or      a
                jr      z,pus_done          ; field filled
                ld      a,c
                or      a
                jr      z,pus_fx_pad        ; source exhausted -> pad with spaces
                ld      a,(hl)
                rst     $18
                inc     hl
                dec     c
                dec     b
                jr      pus_fx_lp
pus_fx_pad:
                ld      a,' '
                rst     $18
                djnz    pus_fx_pad
                jr      pus_done
pus_whole:
                ld      hl,(STRPTR)
                ld      b,(hl)              ; length
                call    pu_deref_body       ; HL -> bytes
pus_whole_lp:
                ld      a,b
                or      a
                jr      z,pus_done
                ld      a,(hl)
                rst     $18
                inc     hl
                dec     b
                jr      pus_whole_lp
pus_first:
                ld      hl,(STRPTR)
                ld      a,(hl)
                or      a
                jr      z,pus_done          ; empty string -> emit nothing
                call    pu_deref_body       ; HL -> bytes
                ld      a,(hl)              ; A = first byte
                rst     $18
pus_done:
                pop     hl
                ret
