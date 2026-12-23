; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — lineedit.asm  (numbered-line editor TXTTAB-memmove tenant)
; ===========================================================================
; The program-editing tenant of sub-ROM page 1: store_line's insert/delete
; body (prog_find_del / delete_at / open_gap / the token-body copy), the
; relink loop, and the argument parses and walks of DELETE, LIST/LLIST,
; RENUM and AUTO. docs/spec-eviction-g4-space.md section 4 gives the
; head/body split. The resident store_line head parses the line and
; marshals SL_NUM (target line number) and SL_TOK (crunched token-body
; pointer) into RAM (basic/sysvars.inc); this tenant reports back only a
; status byte in LE_STATUS, and the head raises any error itself
; (raise_error is main page-1 resident, unreachable from here).
;
; One subrom_call index, selected by LE_OP (passed in C; aliased onto the
; DISKOP_OP / DISKOP_STATUS cells the other tenants share, which is safe
; because one subrom_call reaches exactly one tenant):
;   LE_OP_STORE (0)     store SL_NUM / SL_TOK (empty body -> delete; else
;                       bounds-check + insert)
;   LE_OP_RELINK (1)    run the relink loop; reached by the resident
;                       `relink:` shim (basic/program.asm) for cload.asm
;   LE_OP_DELRANGE (2)  the whole DELETE <range> statement: parse, both
;                       validations and the walk (docs/spec-basic-delete.md).
;                       The walk drives delete_at / relink_body and the
;                       argument marshals as one pointer. Unlike the other
;                       ops it reports an ERR CODE, not a boolean, in
;                       LE_STATUS (basic/sysvars.inc records the contract).
;   LE_OP_LSTRANGE (3), LE_OP_LLSTRANGE (4)
;                       parse the LIST / LLIST range (the same parse; only
;                       the resident head's output sink differs)
;   LE_OP_RENUM (5), LE_OP_RENUM_NEXT (6)
;                       RENUM (le_renum, resumable)
;   LE_OP_AUTO (7)      parse AUTO's arguments only (its modal loop stays
;                       resident)
;
; vars_reset (called by relink's tail) lives in the main-ROM page-0 low
; region (< $4000). While a page-1 tenant runs only main page 1 is switched
; out (the BIOS and the low region stay mapped, see sub/sub.asm's header),
; so an ordinary in-slot `call vars_reset` reaches it with no subrom_call.
; It is in the resident-ABI import list (sub/basic-resident-abi.inc,
; tools/gen_resident_abi.py) so a shift of the low region cannot leave a
; stale address; tools/check_tenant_closure.py --page1 confirms the call is
; closure-clean.
;
; skip_to_eol and le_tok_skip (with its le_tsk* helpers) are duplicated
; sub-locally from basic/interp.asm. skip_to_eol is token-aware so a stored
; line's operand bytes (e.g. a float literal's $00 mantissa byte) are never
; mistaken for the line terminator; le_tok_skip is a pure leaf over the
; program text, so duplicating it needs no straddle.
;
; CLEAN-ROOM: original code, extracted from our own basic/program.asm
; (basic/lineedit-body.inc, basic/interp.asm; see those headers for the
; line-link-format and token-stream provenance: MSX2 Technical Handbook
; Table 2.20 / Figure 2.12 for the control-flow token set; line-link layout
; and text base from allowed sources, oracle-confirmed). The dispatch and
; marshalling glue is own design, after the fatprim/dirverb precedent and
; the MSX2 Technical Handbook CALSLT ABIs. No reference-ROM disassembly.
; See sub/PROVENANCE.md.
; ===========================================================================

; --- lineedit_tenant: the SUBROM_IDX_LINEEDIT entry -------------------------
; Runs with interrupts on: subrom_call enters every tenant under DI, but the
; program walks here (pfd_lp, le_tok_skip, skip_to_eol) can take milliseconds
; per stored line, long enough to lose typed keys (the VG-8020 and the CF-3300
; never hold the frame interrupt off past a few microseconds). Interrupts are safe in a
; page-1 tenant: page 0 is main's, so $0038 is the BIOS, whose work is all in
; page 0. Returns under DI like every tenant
; (the CALSLT restore after it must stay atomic); nothing here touches SP.
lineedit_tenant:
                ; Evidence: evidence/irqlat_probe.out.
                ei
                call    le_dispatch
                di
                ret
; Explicit ladder: every op has its own `jp z`, and the tail is an
; unreachable guard, so an op added without an arm reports Syntax error
; instead of silently running whichever verb sits last.
le_dispatch:
                ld      a,c                     ; the LE_OP_* code, passed in C
                or      a
                jr      z,le_store              ; LE_OP_STORE = 0
                dec     a
                jp      z,relink_body           ; LE_OP_RELINK = 1; tail: vars_reset; ret
                dec     a
                jp      z,le_delrange           ; LE_OP_DELRANGE = 2
                dec     a
                jp      z,le_lstrange           ; LE_OP_LSTRANGE = 3
                dec     a
                jp      z,le_lstrange           ; LE_OP_LLSTRANGE = 4: the same parse;
                                                ; only the resident sink differs
                dec     a
                jp      z,le_renum              ; LE_OP_RENUM = 5
                dec     a
                jp      z,le_renum_next         ; LE_OP_RENUM_NEXT = 6 (resume)
                dec     a
                jp      z,le_auto               ; LE_OP_AUTO = 7: argument parse only;
                                                ; the modal loop is main-resident
                ld      a,2                     ; unreachable: an op with no arm
                jr      le_st                   ; reports Syntax error

; --- le_store: store_line's body (empty body -> delete; else bounds-check
; + insert). OOM is reported through LE_STATUS instead of raised.
; In: SL_NUM (line number), SL_TOK (crunched token-body pointer), both RAM,
; set by the resident head before subrom_call.
le_store:
                ; Storing a line records the line number TYPED in DOT, so
                ; `LIST .` finds it (docs/spec-basic-dotgaps.md section 2,
                ; docs/dotgaps-msx1-characterization.md section 4). All three
                ; store forms funnel through here and write it: insert,
                ; replacement, and the bare-line-number delete (which leaves
                ; `.` naming a line that no longer exists). The DELETE verb does
                ; not write it, which is why le_delrange has no write of its own.
                ; It is written here and not on the success path: both references
                ; write it on an OOM-refused store, and not when the line number
                ; itself is refused (the 65529 ceiling is checked in the resident
                ; head, basic/program.asm dl_store, before marshalling).
                ; The bound below is SL_CEIL (not a constant), so `CLEAR n,himem`
                ; reaches the OOM check; `make txtceil-acceptance` exercises it.
                ; Evidence: tests/test_program.py.
                ld      hl,(SL_NUM)
                ld      (DOT),hl
                ld      hl,(SL_TOK)
                ld      a,(hl)
                or      a
                jr      z,le_delete             ; empty body -> delete only
                ; line size = 4 (link+lineno) + body length (incl 00), found
                ; by a token-aware walk so embedded 00 operand bytes don't
                ; truncate it.
                call    skip_to_eol             ; HL (= SL_TOK) -> past the body's 00
                ld      de,(SL_TOK)
                or      a
                sbc     hl,de                   ; HL = body length incl. terminator
                ld      bc,4
                add     hl,bc                   ; HL = full line size
                ld      (SL_SIZE),hl
                ld      b,h
                ld      c,l                     ; BC = size (for the bounds check)
                ; bounds: PRGEND + size must stay below the ceiling selected
                ; below -- SL_CEIL when CLEARPOOL, else the TXTMAX constant
                ld      hl,(PRGEND)
                add     hl,bc
    IF CLEARPOOL
                ld      de,(SL_CEIL)        ; the live variable-region ceiling,
                                            ; published by dl_store
    ELSE
                ld      de,TXTMAX           ; CLEARPOOL=0 never writes SL_CEIL,
                                            ; so keep the constant bound
    ENDIF
                or      a
                sbc     hl,de                   ; (PRGEND+size) - the ceiling
                jr      nc,le_oom               ; >= ceiling -> out of memory
                push    bc                      ; the full size, for the copy below
                                                ; (pushed after the le_oom exit, so
                                                ; that `ret` sees a balanced stack)
                call    prog_find_del           ; SL_SLOT = insertion point (post-delete)
                call    open_gap                ; make room of SL_SIZE at SL_SLOT
                ld      hl,(SL_SLOT)
                xor     a
                ld      (hl),a                  ; link placeholder (relink fills it)
                inc     hl
                ld      (hl),a
                inc     hl
                ld      de,(SL_NUM)             ; line number, LE
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                ld      de,(SL_TOK)             ; source = tokenised body
                ex      de,hl                   ; HL = source, DE = dest (after lineno)
                pop     bc                      ; body length = full size - 4 header bytes
                dec     bc
                dec     bc
                dec     bc
                dec     bc
                ldir                            ; copy body incl. its 00 terminator
                jr      le_ok
le_delete:
                call    prog_find_del           ; deletes a matching line if present
                ; A bare number naming no line is `Undefined line number` (8),
                ; trappable by an armed ON ERROR, and touches nothing: no relink,
                ; no vars_reset.
                jr      c,le_ok
                ld      a,8                     ; LE_STATUS 8: store_line raises it
                jr      le_st
le_ok:
                xor     a
                ld      (LE_STATUS),a           ; 0 = ok
                ; Relink from the slot, not from TXTTAB: nothing before SL_SLOT
                ; moved, and the line before it already points at the slot, so
                ; every earlier link is valid. A whole-program relink per stored
                ; line made loading a program quadratic. prog_find_del sets
                ; SL_SLOT on every path here.
                ; Evidence: evidence/asctape_pc.out.
                ld      hl,(SL_SLOT)
                jp      rlb_lp                  ; tail: vars_reset; ret
le_oom:
                ld      a,1                     ; 1 = out of memory
le_st:                                          ; shared status tail: A -> LE_STATUS
                ld      (LE_STATUS),a           ; (le_dispatch's guard and ldr_fail
                ret                             ;  jr here)

; --- le_delrange: DELETE [<lo>][-[<hi>]] (LE_OP_DELRANGE) ------------------
; docs/spec-basic-delete.md section 2, measured in
; docs/delete-msx1-characterization.md. The whole verb is here (parse, both
; validations, walk) because the walk drives the memmove engine below and the
; parse marshals as one pointer. The statement head is sub/pgmedit.asm
; pe_delete, calling here through main's le_call_op by p0cb.
;   IN : SL_DELPTR = the statement cursor, ON the DELETE token (an alias of
;        SL_TOK; store_line's cells are never in flight with this op).
;   OUT: LE_STATUS = 0 (deleted; program relinked and vars_reset run) or the
;        ERR CODE itself: 2 (R-D6) or 5 (R-D2/R-D4).
;
; The two ends of the range are not symmetric. The high end must name a
; stored line exactly (R-D2); the low end need not name anything (R-D3).
; `DELETE 15-30` deletes two lines and `DELETE 20-35` deletes nothing and
; raises.
le_delrange:
                ld      hl,(SL_DELPTR)
                inc     hl                      ; past the DELETE token
                call    ldr_num                 ; DE = lo (0 if absent -- R-D5)
                ld      (SL_DELLO),de
                ld      (SL_DELHI),de           ; R-D1: `DELETE n` IS `DELETE n-n`
                call    ldr_skipsp
                cp      MINUS_TOKEN             ; the '-' is the ordinary minus
                jr      nz,ldr_endarg           ; token and does not disarm
                inc     hl                      ; line-number mode, so the number
                call    ldr_num                 ; behind it is another $0E
                ld      (SL_DELHI),de           ; (characterization section 1)
ldr_endarg:
                ; R-D6: anything but end-of-statement here is ERR 2, raised
                ; before a byte is deleted. A ':' is accepted and the rest of
                ; the line is abandoned (R-D8).
                call    ldr_eos                 ; NZ + A=2 unless end-of-statement
                jr      nz,ldr_fail
ldr_check:
                call    lines_to_numbers        ; also when it is refused below
                ; R-D4: lo > hi -> ERR 5. This is a different rule from R-D2:
                ; `DELETE 30-20` has an existing high end, so R-D2 passes.
                ld      hl,(SL_DELHI)
                ld      de,(SL_DELLO)
                or      a
                sbc     hl,de
                jr      c,ldr_fc
                ; R-D2: a line numbered exactly hi must exist, checked before
                ; the walk (`DELETE 20-35` leaves lines 20 and 30 standing).
                ; `DELETE 10-65529` is ERR 5 as well.
                ld      bc,(SL_DELHI)
                call    ldr_find
                jr      c,ldr_walk
ldr_fc:
                ld      a,5                     ; ERR 5: illegal function call
ldr_fail:
                jr      le_st                   ; R-D7: a failed delete is a complete
                                                ; no-op: no relink, no vars_reset, and
                                                ; the head leaves CONTVALID alone
ldr_walk:
                ; Delete every stored line whose number is in [lo, hi].
                ; The walk steps with PRGEND + skip_to_eol, not the link chain:
                ; the first delete_at makes every later link stale until
                ; ldr_done relinks. (ldr_find may use the chain because it runs
                ; before any delete.)
                ld      hl,(TXTTAB)             ; the program start (a cartridge program sits at TEXT+1)
ldr_lp:
                call    le_atend                ; HL == PRGEND -> the end marker
                jr      z,ldr_done
ldr_line:
                inc     hl
                inc     hl
                ld      e,(hl)                  ; DE = this line's number
                inc     hl
                ld      d,(hl)
                dec     hl
                dec     hl
                dec     hl                      ; HL back to the link field
                ld      bc,(SL_DELHI)
                ld      a,c                     ; hi - number: CF set -> past the
                sub     e                       ; top of the range. Lines are
                ld      a,b                     ; stored ascending, so nothing
                sbc     a,d                     ; further on can be in it either.
                jr      c,ldr_done
                ld      bc,(SL_DELLO)
                ld      a,e                     ; number - lo: CF set -> not yet at
                sub     c                       ; the range (R-D3: the low end need
                ld      a,d                     ; not name a line; the walk starts
                sbc     a,b                     ; at the first stored line >= lo)
                jr      c,ldr_skip
                ld      (SL_SLOT),hl            ; in range: unlink it. delete_at
                call    delete_at               ; shifts the tail DOWN over this
                ld      hl,(SL_SLOT)            ; slot, so HL now addresses the
                jr      ldr_lp                  ; NEXT line and must not advance.
ldr_skip:
                call    le_skipline             ; -> next line (token-aware)
                jr      ldr_lp
ldr_done:
                xor     a
                ld      (LE_STATUS),a           ; 0 = ok
                jp      relink_body             ; R-D7: DELETE is a program edit, so
                                                ; relink; tail -> vars_reset

; --- le_lstrange: LIST [<lo>][-[<hi>]] -- parse only (LE_OP_LSTRANGE) ------
; docs/spec-basic-listrange.md section 2, measured in
; docs/listrange-msx1-characterization.md. The walk stays resident because it
; prints through main page-1 pchar and CALSLTs the page-0 detokeniser, neither
; of which a page-1 tenant can reach.
;   IN : LST_PTR = the statement cursor, ON the LIST token.
;   OUT: LST_LO / LST_HI = the range; LE_STATUS = 0, or 2 for R-LS6.
;
; LIST's range rules differ from DELETE's: no high-end existence check
; (`LIST 20-35` lists two lines where `DELETE 20-35` is ERR 5), no reversal
; check (`LIST 30-20` lists nothing), and an absent high end is 65535, not 0
; (`LIST 20-` lists to the end of the program).
le_lstrange:
                ld      hl,(LST_PTR)
                inc     hl                      ; past the LIST token
                ld      de,0
                ld      (LST_LO),de             ; R-LS5: with neither end given,
                dec     de                      ; bare LIST is 0-65535, which rules
                ld      (LST_HI),de             ; out "hi defaults to lo"
                call    ldr_num                 ; CF set -> a $0E number was there
                jr      nc,llr_dash
                ld      (LST_LO),de
                ld      (LST_HI),de             ; R-LS1: `LIST n` IS `LIST n-n`
llr_dash:
                call    ldr_skipsp
                cp      MINUS_TOKEN             ; the '-' is the ordinary minus token
                jr      nz,llr_end              ; and does not disarm line-number
                inc     hl                      ; mode, so the number behind it is
                ld      de,$FFFF                ; another $0E (characterization section 1)
                ld      (LST_HI),de             ; R-LS5: an absent high end is the end
                call    ldr_num                 ; of the program
                jr      nc,llr_end
                ld      (LST_HI),de
llr_end:
                ; R-LS6: anything but end-of-statement here is ERR 2, raised
                ; before a line is printed. A ':' is accepted and the rest of
                ; the line is abandoned (R-LS7). This is also the rule that
                ; answers `LIST .`, whose '.' is not crunched (spec section 6).
                call    ldr_eos                 ; NZ + A=2 unless end-of-statement
                jr      nz,llr_fail
llr_ok:
                xor     a
llr_fail:
                ld      (LE_STATUS),a
                ret                             ; no relink, no vars_reset (R-LS8):
                                                ; LIST is not a program edit

; --- ldr_skipsp: advance HL past blanks; A = (HL) --------------------------
; Sub-local clone of main page-1 `skip_spaces`, unreachable from a page-1
; tenant. A pure leaf over RAM.
ldr_skipsp:
                ld      a,(hl)
                cp      ' '
                ret     nz
                inc     hl
                jr      ldr_skipsp

; --- ldr_eos: the end-of-statement test every verb's parse ends with ----------
; Z = end of statement (a $00, or a ':' whose tail the verb abandons); NZ with
; A = 2 (Syntax error) for anything else. On the ':' path A is 2 too, but Z
; still holds from the `cp` (an `ld` sets no flags), and every OK path reloads
; A. HL is left on the non-blank byte.
ldr_eos:
                call    ldr_skipsp
                or      a
                ret     z
                cp      COLON
                ld      a,2
                ret

; --- le_atend: Z iff HL == PRGEND (the end marker). Clobbers A only. ----------
; The equality test the walks use; relink_body keeps its own `>=` form
; (see there).
le_atend:
                ld      a,(PRGEND)
                cp      l
                ret     nz
                ld      a,(PRGEND+1)
                cp      h
                ret

; --- ldr_num: read an optional `$0E,lo,hi` line-number reference, or `.` ---
; Out: DE = its value, or 0 when there is none (R-D5: an absent number is 0,
; which is what makes `DELETE -30` = 0-30, `DELETE 20-` = 20-0 (ERR 5) and bare
; `DELETE` = 0-0 (ERR 5) fall out of R-D2/R-D4). HL advances only if there was
; one. Blanks are skipped first.
; CF set = a number was read, clear = none. Only LIST, RENUM and AUTO read CF:
; DELETE treats an absent number as 0 and ignores it, while LIST's absent high
; end is 65535 and its absent low end is 0, so the caller must know which case
; it is in.
;
; The `.` arm (docs/spec-basic-dotline.md, R-DOT1/R-DOT2): this is the single
; place every verb reads a line number from, so `.` works in all of them. A `.`
; does not disarm line-number mode: `LIST .-30` stores `<93> . <F2><0E><1E><00>`,
; the '.' being the literal $2E and the 30 behind the '-' still an armed $0E, so
; the ldr_num call after the '-' parses it. CF is set for `.` as for a $0E, so
; `LIST .-` gets the open-high-end default.
ldr_num:
                call    ldr_skipsp
                ld      de,0                    ; R-D5 (does not disturb the flags
                cp      LINENO_TOKEN            ;  ldr_skipsp left in A)
                jr      z,ldrn_yes
                cp      '.'                     ; R-DOT1: the current-line form
                jr      z,ldrn_dot
                or      a                       ; CF CLEAR = no number here
                ret
ldrn_dot:
                inc     hl                      ; past the '.' (one byte, not four)
                ld      de,(DOT)
                scf                             ; CF SET = a number was read
                ret
ldrn_yes:
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                scf                             ; CF SET = a number was read
                ret

; --- ldr_find: does a line numbered BC exist? CF set = yes -----------------
; Duplicate of basic/program.asm's `find_line_bc` (main page-1 resident).
; Walks the link chain, which is valid here because R-D2 runs before anything
; is deleted. Clobbers A, DE, HL; BC is the input and survives.
ldr_find:
                ld      hl,(TXTTAB)             ; the program start (a cartridge program sits at TEXT+1)
ldrf_lp:
                ld      e,(hl)                  ; DE = link
                inc     hl
                ld      d,(hl)
                dec     hl
                ld      a,d
                or      e
                ret     z                       ; $0000 -> not found (`or e` left
                                                ; CF clear)
                push    hl                      ; compare line number at HL+2,+3
                inc     hl
                inc     hl
                ld      a,(hl)
                cp      c
                jr      nz,ldrf_next
                inc     hl
                ld      a,(hl)
                cp      b
                jr      nz,ldrf_next
                pop     hl
                scf
                ret
ldrf_next:
                pop     hl                      ; HL = current slot; DE = its link
                ex      de,hl
                jr      ldrf_lp

; --- prog_find_del: locate the slot for SL_NUM, deleting an exact match ----
; Walks the (currently valid) link chain. Sets SL_SLOT to the first line
; whose number >= SL_NUM (or the end marker). If a line of exactly SL_NUM
; exists, it is removed first so the caller can insert in its place.
; Out: CF set = a line was deleted. Clobbers A, BC, DE, HL.
prog_find_del:
                ld      hl,(TXTTAB)             ; the program start (a cartridge program sits at TEXT+1)
pfd_lp:
                ld      e,(hl)                  ; DE = link
                inc     hl
                ld      d,(hl)
                dec     hl
                ld      a,d
                or      e
                jr      z,pfd_here              ; end marker -> insert here, no match
                push    hl                      ; stored number at slot+2..+3
                inc     hl
                inc     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)                  ; BC = stored line number
                pop     hl
                ld      de,(SL_NUM)
                ld      a,c                     ; compare stored(BC) - target(DE)
                sub     e
                ld      a,b
                sbc     a,d
                jr      c,pfd_next              ; stored < target -> keep walking
                ; stored >= target: this is the slot
                ld      a,c                     ; exact match?
                cp      e
                jr      nz,pfd_here
                ld      a,b
                cp      d
                jr      nz,pfd_here
                ld      (SL_SLOT),hl            ; same number -> delete then reuse slot
                call    delete_at
                ld      hl,(SL_SLOT)
                scf                             ; CF = a line was deleted
                ret
pfd_here:
                ld      (SL_SLOT),hl
                or      a                       ; CF = 0: no line of that number
                ret
pfd_next:
                ld      e,(hl)                  ; reload link (the compare clobbered DE
                inc     hl                      ;  with SL_NUM), then advance to it
                ld      d,(hl)
                ex      de,hl                   ; HL = link -> next line
                jr      pfd_lp

; --- delete_at: remove the line whose slot is in SL_SLOT --------------------
; Shifts the rest of the program (including the end marker) down over it and
; shrinks PRGEND. Clobbers A, BC, DE, HL.
delete_at:
                call    lines_to_numbers
                ld      hl,(SL_SLOT)
                call    le_skipline             ; HL = next-line address (token-aware)
                ex      de,hl                   ; DE = next-line address
                ; count = (PRGEND+2) - next   (bytes to move, incl. end marker)
                push    de                      ; next (move source)
                ld      hl,(PRGEND)
                inc     hl
                inc     hl
                or      a
                sbc     hl,de
                ld      b,h
                ld      c,l                     ; BC = count
                ; PRGEND -= (next - slot)
                ld      hl,(SL_SLOT)
                ex      de,hl                   ; DE = slot, HL = next
                or      a
                sbc     hl,de                   ; HL = removed size (next - slot)
                ex      de,hl                   ; DE = size, HL = slot
                ld      hl,(PRGEND)
                or      a
                sbc     hl,de
                ld      (PRGEND),hl
                pop     hl                      ; HL = next (source)
                ld      de,(SL_SLOT)            ; DE = slot (dest)
                ld      a,b
                or      c
                ret     z                       ; nothing trailing to move
                ldir
                ret

; --- open_gap: insert SL_SIZE bytes at SL_SLOT, shifting the tail up --------
; Moves [SL_SLOT .. PRGEND+1] (program tail incl. end marker) up by SL_SIZE
; and grows PRGEND. The caller has already bounds-checked. Clobbers A, BC, DE,
; HL.
open_gap:
                call    lines_to_numbers
                ld      hl,(PRGEND)             ; count = (PRGEND+2) - slot
                inc     hl
                inc     hl
                ld      de,(SL_SLOT)
                or      a
                sbc     hl,de
                ld      b,h
                ld      c,l                     ; BC = count
                ld      hl,(PRGEND)
                inc     hl                      ; HL = last tail byte (PRGEND+1) = source end
                ld      de,(SL_SIZE)
                push    hl
                add     hl,de                   ; dest end = source end + size
                ex      de,hl                   ; DE = dest end
                pop     hl                      ; HL = source end
                ld      a,b
                or      c
                jr      z,og_end
                lddr                            ; shift the tail upward
og_end:
                ld      hl,(PRGEND)             ; PRGEND += SL_SIZE
                ld      de,(SL_SIZE)
                add     hl,de
                ld      (PRGEND),hl
                ret

; --- lines_to_numbers: every line address in the program back to its number ----
; Before a line moves, and before SAVE and RENUM read the program. Nothing to do while
; PTRFLG is 0. The lengths stay as they are. Keeps HL; clobbers A, DE.
; Evidence: evidence/lineptr2_probe.out, evidence/lineptr3_probe.out.
lines_to_numbers:
                ld      a,(PTRFLG)
                or      a
                ret     z
                push    hl
                xor     a
                ld      (PTRFLG),a
                ld      hl,(TXTTAB)
ltn_line:
                call    le_atend
                jr      z,ltn_end
                inc     hl
                inc     hl
                inc     hl
                inc     hl
ltn_tok:
                ld      a,(hl)
                or      a
                jr      z,ltn_eol
                cp      LINEADDR_TOKEN
                jr      z,ltn_ref
                call    le_tok_skip
                jr      ltn_tok
ltn_eol:
                inc     hl
                jr      ltn_line
ltn_ref:
                ld      (hl),LINENO_TOKEN
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the byte before the line
                inc     de
                inc     de
                inc     de
                ld      a,(de)
                dec     hl
                ld      (hl),a
                inc     de
                inc     hl
                ld      a,(de)
                ld      (hl),a
                inc     hl
                jr      ltn_tok
ltn_end:
                pop     hl
                ret

; --- relink_body: recompute every line's link pointer, stopping at the end
; marker, then vars_reset. A line's link = the address of the following
; line's link field. Clobbers A, DE, HL, B, C. This is the loop the resident
; `relink` shim (basic/program.asm) reaches for LE_OP_RELINK; le_store's tail
; reaches it directly.
relink_body:
                ld      hl,(TXTTAB)             ; the program start (a cartridge program sits at TEXT+1)
rlb_lp:
                ; Reached the end marker? (A fresh line's link is a placeholder
                ; 0000, so we cannot stop on link==0.)
                ; The test is `>=`, not `==`. On a well-formed program HL lands
                ; on PRGEND exactly, but a truncated `LOAD` can leave a last line
                ; cut off mid-body: skip_to_eol then runs past the end marker
                ; looking for a terminator never written, HL overshoots, and an
                ; equality test would walk RAM forever
                ; (docs/spec-basic-truncload.md section 5).
                ld      de,(PRGEND)
                push    hl
                or      a
                sbc     hl,de
                pop     hl
                jr      c,rlb_more              ; HL < PRGEND -> more lines to link
                jp      vars_reset              ; tail call (page-0 low region,
                                                ; directly reachable here)
rlb_more:
                push    hl                      ; remember this link field
                call    le_skipline             ; HL = next line (token-aware end-find)
                ex      de,hl                   ; DE = next-line address
                pop     hl                      ; HL = link field to fill
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ex      de,hl                   ; HL = next-line address
                jr      rlb_lp

; --- le_tok_skip: advance HL past one token, including its operand bytes ------
; Sub-local duplicate of basic/interp.asm le_tok_skip (a pure leaf), with the
; ,word/,byte prefix tests folded into one range test. It includes the SNG/DBL
; float-literal cases.
le_tok_skip:
                ld      a,(hl)
                inc     hl
                ; The four ,word prefixes $0B..$0E and INT1's $0F are contiguous,
                ; so one range test replaces five compares; no token tested
                ; below sits under $0B, so a byte there is a plain byte. (The
                ; flags on return are unspecified: every caller -- skip_to_eol,
                ; lrn_scan, errtrap's sse_lp -- re-reads (HL).)
    IF OCT_TOKEN != $0B || HEX_TOKEN != $0C || LINEADDR_TOKEN != $0D || LINENO_TOKEN != $0E || INT1_TOKEN != $0F
                db      LE_TOK_SKIP_NEEDS_0B_TO_0F_CONTIGUOUS
    ENDIF
                cp      OCT_TOKEN               ; < $0B: 0-operand / plain byte
                ret     c
                cp      INT1_TOKEN              ; $0B..$0E: OCT/HEX/LINEADDR/LINENO ,word
                jr      c,le_tsk2
                jr      z,le_tsk1               ; $0F: INT1 ,byte
                cp      INT2_TOKEN              ; $1C ,word
                jr      z,le_tsk2
                cp      PEEK_PREFIX             ; $FF ,function-token byte
                jr      z,le_tsk1
                cp      SNG_TOKEN               ; $1D ,4 float value bytes. A mantissa
                jr      z,le_tsk4                  ; byte can be $00, so without this
                cp      DBL_TOKEN               ; stride skip_to_eol would take it
                jr      z,le_tsk8                  ; for the line/stmt terminator
                cp      '"'                     ; string literal
                jr      z,le_tsk_str
                cp      REM_TOKEN               ; REM -> rest of line
                jr      z,le_tsk_rem
                cp      DATA_TOKEN              ; DATA -> verbatim body to ':' / EOL
                jr      z,le_tsk_data
                ret                             ; 0-operand token / plain byte
le_tsk1:
                inc     hl
                ret
le_tsk2:
                inc     hl
                inc     hl
                ret
le_tsk8:                                           ; DBL_TOKEN: 8 value bytes (4 here + 4 in le_tsk4)
                inc     hl
                inc     hl
                inc     hl
                inc     hl
le_tsk4:                                           ; SNG_TOKEN: 4 value bytes
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ret
le_tsk_str:
                ld      a,(hl)
                or      a
                ret     z
                inc     hl
                cp      '"'
                jr      nz,le_tsk_str
                ret
le_tsk_rem:
                ld      a,(hl)
                or      a
                ret     z
                inc     hl
                jr      le_tsk_rem
le_tsk_data:                                       ; DATA body: verbatim ASCII to ':' or EOL,
                ld      a,(hl)                  ; left un-consumed (the ':' / 00 is stepped
                or      a                       ; by the caller's outer loop). Skipping the
                ret     z                       ; body as a unit means a stray control byte
                cp      COLON                   ; in it can never be misread as an operand-
                ret     z                       ; bearing token.
                inc     hl
                jr      le_tsk_data

; --- skip_to_eol: HL at a token body -> HL just past the line's 00 ---------
; terminator. Token-aware (steps whole tokens via le_tok_skip), so an operand
; byte equal to 00 is not mistaken for the terminator. Sub-local duplicate of
; basic/interp.asm skip_to_eol.
; le_skipline: HL on a line's LINK field -> past link(2) + lineno(2), then
; falls into skip_to_eol: HL = the next line.
le_skipline:
                inc     hl
                inc     hl
                inc     hl
                inc     hl
skip_to_eol:
                ld      a,(hl)
                or      a
                jr      z,ste_done
                call    le_tok_skip
                jr      skip_to_eol
ste_done:
                inc     hl                      ; advance past the 00 terminator
                ret

; ===========================================================================
; --- le_renum: RENUM [<new>][,[<old>][,<inc>]]  (LE_OP_RENUM / _NEXT) ------
; ===========================================================================
; docs/spec-basic-editverb.md section 3.2, measured in
; docs/editverb-msx1-characterization.md section 2.
;   IN : RN_PTR = the statement cursor, ON the RENUM token (op 5 only).
;   OUT: LE_STATUS = 0 (done) / 1 (RN_TGT + RN_LINE hold one undefined-line
;        report; the head, sub/pgmedit.asm pe_renum, prints it and re-enters
;        with op 6) / else the ERR CODE itself: 2 (R-RN14, R-RN15) or
;        5 (R-RN11..R-RN13).
;
; RENUM never changes a line's length: a line number is a fixed 2-byte header
; field and a reference a fixed 3-byte `$0E,lo,hi`, so every rewrite is in
; place. No gap to open, no tail to move, no relink, and no vars_reset
; (R-RN17): RENUM leaves the variables and the CONT point standing, where
; DELETE clears them.
;
; The reference pass runs before the header pass, and the order is forced: a
; reference names an OLD line number, so it can only be resolved while the
; headers still hold old numbers. Renumbering the headers first would turn
; `1 GOTO 3` into `10 GOTO 10` instead of `10 GOTO 30`. Pass 2 rewrites every
; reference against untouched headers; pass 3 rewrites the headers.
;
; The walk is token-aware (R-RN19). `1 A=&H0E0E` stores `$0C $0E $0E`, and a
; byte scan for $0E would take the constant's low byte for a line reference,
; report `Undefined line 14 in 1` and corrupt the constant. le_tok_skip steps
; over it.
le_renum:
                ld      hl,(RN_PTR)             ; the statement cursor, on the token
                inc     hl                      ; past it
                ld      de,10                   ; R-RN5: an absent new start is 10,
                ld      (RN_NEW),de             ; not 0 (`RENUM ,,5` renumbers to
                ld      (RN_INC),de             ; 10,15). AUTO's R-AU4 is the
                ld      de,0                    ; opposite (`AUTO ,7` starts at 0).
                ld      (RN_OLD),de
                call    ldr_num                 ; [<new>]
                jr      nc,lrn_c1
                ld      (RN_NEW),de
lrn_c1:
                call    ldr_skipsp
                cp      ','
                jr      nz,lrn_end
                inc     hl
                call    ldr_num                 ; [<old>]
                jr      nc,lrn_c2
                ld      (RN_OLD),de
lrn_c2:
                call    ldr_skipsp
                cp      ','
                jr      nz,lrn_end
                inc     hl
                call    ldr_num                 ; [<inc>]
                jr      nc,lrn_end
                ld      (RN_INC),de
lrn_end:
                ; R-RN15: a fourth argument is Syntax error and nothing is
                ; renumbered. A ':' is accepted and the rest of the line is
                ; abandoned (R-RN16).
                call    ldr_eos                 ; NZ + A=2 unless end-of-statement
                jr      nz,lrn_fail
lrn_valid:
                ; R-RN11: increment 0 is ERR 5, checked before anything is read
                ; from the program, so it is a complete no-op.
                ld      hl,(RN_INC)
                ld      a,h
                or      l
                jr      z,lrn_fc
                call    lrn_order               ; R-RN12 + R-RN13 (below); CF set = ok
                jr      c,lrn_start
lrn_fc:
                ld      a,5                     ; ERR 5: illegal function call
lrn_fail:
                jr      lrn_st                  ; a refused renum is a complete no-op
lrn_start:
                call    lines_to_numbers
                ; Pass 2 begins at the first stored line, not at RN_OLD (R-RN7):
                ; a reference in a line that is not itself renumbered is
                ; rewritten too (`RENUM 100,3` turns `1 GOTO 3` into `1 GOTO 100`).
                ld      hl,(TXTTAB)             ; the program start (a cartridge program sits at TEXT+1)
lrn_line:
                ; HL = a line's link field. Steps with PRGEND, not the link
                ; chain, because the resume path (op 6) re-enters in the middle
                ; of a body and has no link in hand.
                call    le_atend
                jr      z,lrn_pass3             ; end of program -> renumber headers
lrn_body0:
                inc     hl
                inc     hl
                ld      e,(hl)                  ; this line's old number (R-RN8: the
                inc     hl                      ; report names the number the line
                ld      d,(hl)                  ; has now, not the one it will get)
                inc     hl
                ld      (RN_LINE),de
                ld      (RN_PTR),hl             ; load-bearing: the resume entry
                                                ; below re-reads RN_PTR, so keeping
                                                ; the body pointer only in HL would
                                                ; lose it to the previous line's
                                                ; cursor
le_renum_next:
                ; Op 6 re-enters here with RN_PTR mid-body and RN_LINE already
                ; standing; everything pass 2 needs across the round trip is in
                ; RAM (the head ran print_string and list_num in between,
                ; through p0cb).
                ld      hl,(RN_PTR)
lrn_scan:
                ld      (RN_PTR),hl
                ld      a,(hl)
                or      a
                jr      z,lrn_eol
                cp      LINENO_TOKEN
                jr      z,lrn_ref
                call    le_tok_skip             ; R-RN19: whole tokens, so a &H/&O
                jr      lrn_scan                ; value, a string body, a DATA body
                                                ; and a REM body are stepped over
lrn_eol:
                inc     hl                      ; past the 00 -> next line's link
                jr      lrn_line
lrn_ref:
                inc     hl                      ; -> the operand's low byte
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                dec     hl                      ; HL back on the low byte
                push    hl
                call    lrn_map                 ; BC = old target -> CF set + DE = new
                pop     hl
                jr      nc,lrn_undef
                ld      (hl),e                  ; rewrite the reference in place
                inc     hl
                ld      (hl),d
                inc     hl
                jr      lrn_scan
lrn_undef:
                ; R-RN8/R-RN9/R-RN10: report one dangling reference and hand
                ; back. Not an error (ERR stays 0, ON ERROR does not trap it),
                ; hence status 1 and not an ERR code. The renumbering still
                ; happens: the reference keeps its original value and the walk
                ; continues past it (`1 GOTO 77` ends up as `10 GOTO 77`).
                ; lrn_map already wrote RN_TGT, so nothing is stored here.
                inc     hl
                inc     hl                      ; resume past this reference, or the
                ld      (RN_PTR),hl             ; re-entry reports it again forever
                ld      a,1
lrn_st:                                         ; RENUM's shared status tail (lrn_fail
                ld      (LE_STATUS),a           ; and lrn_done jr here)
                ret
lrn_pass3:
                ; Pass 3: the headers, now that every reference is resolved.
                call    lrn_head                ; HL = TXTTAB, DE = RN_NEW
lrn_p3lp:
                call    le_atend
                jr      z,lrn_done
lrn_p3line:
                push    hl
                inc     hl
                inc     hl
                ld      c,(hl)                  ; BC = this line's old number
                inc     hl
                ld      b,(hl)
                call    lrn_inspan              ; CF set = at or past RN_OLD
                jr      nc,lrn_p3next
                ld      (hl),d                  ; write the new number (HL is on the
                dec     hl                      ; high byte)
                ld      (hl),e
                ld      hl,(RN_INC)
                add     hl,de
                ex      de,hl                   ; DE = the next number to assign
lrn_p3next:
                pop     hl
                call    le_skipline
                jr      lrn_p3lp
lrn_done:
                xor     a                       ; 0 = done. No relink, no vars_reset
                jr      lrn_st                  ; (R-RN17): nothing moved.

; --- lrn_head: HL = the first line (TXTTAB), DE = RN_NEW. Touches nothing else.
; The start of all three RENUM walks (pass 3, lrn_map, lrn_order).
lrn_head:
                ld      hl,(TXTTAB)             ; the program start (a cartridge program sits at TEXT+1)
                ld      de,(RN_NEW)
                ret

; --- lrn_inspan: CF set when BC is at or past RN_OLD -----------------------
; The one place "is this line renumbered" is decided (R-RN3's boundary).
; Preserves HL and DE.
lrn_inspan:
                push    hl
                ld      hl,(RN_OLD)
                ld      a,c
                sub     l
                ld      a,b
                sbc     a,h                     ; BC - RN_OLD: CF set -> below it
                pop     hl
                ccf
                ret

; --- lrn_map: old line number BC -> its NEW number in DE -------------------
; CF set = the line exists (DE = the number it will have); CF clear = there is
; no such line, i.e. a dangling reference. A line below RN_OLD keeps its number
; (R-RN3): `RENUM 100,3` leaves `ON 1 GOTO 2,110`'s first element at 2 while
; rewriting its second.
; This resolves against the headers as they stand, so it is only correct
; before pass 3 has run.
lrn_map:
                ld      (RN_TGT),bc             ; the target; also the cell the
                                                ; report reads if it is undefined,
                                                ; leaving BC free as the walk's
                                                ; own line number
                call    lrn_head                ; DE = the next number to be assigned
lrnm_lp:
                call    le_atend
                jr      nz,lrnm_line
                or      a                       ; end of program -> CF clear = there
                ret                             ; is no such line (R-RN8/R-RN22)
lrnm_line:
                inc     hl
                inc     hl
                ld      c,(hl)                  ; BC = the WALKED line's number
                inc     hl
                ld      b,(hl)
                inc     hl                      ; HL -> this line's token body
                push    hl
                ld      hl,(RN_TGT)
                ld      a,l
                cp      c
                jr      nz,lrnm_no
                ld      a,h
                cp      b
                jr      z,lrnm_hit
lrnm_no:
                pop     hl                      ; HL -> the body again
                call    lrn_inspan              ; is the WALKED line renumbered?
                jr      nc,lrnm_step            ; no -> it consumes no increment
                push    hl
                ld      hl,(RN_INC)
                add     hl,de
                ex      de,hl
                pop     hl
lrnm_step:
                call    skip_to_eol             ; -> the next line's link field
                jr      lrnm_lp
lrnm_hit:
                pop     hl                      ; drop the body pointer, balancing
                                                ; the push above on this path too
                call    lrn_inspan              ; BC is the FOUND line's number
                ret     c                       ; renumbered -> DE already holds the
                                                ; number it will be given
                ld      d,b                     ; below RN_OLD -> it keeps its own
                ld      e,c
                scf
                ret

; --- lrn_order: R-RN12 + R-RN13, both validations, one walk ---------------
; CF set = the renumbering is legal.
;
; R-RN12: the new numbering must stay strictly above the last line left alone.
; `RENUM 20,30` on 10/20/30 is ERR 5 and `RENUM 21,30` is fine; equal is
; refused, hence a `sub` + carry test and not a "<".
; R-RN13: the last number assigned must not pass LINENO_CEIL. That is a
; computed overflow and is ERR 5 (`RENUM 65520,,10` on two lines); the literal
; ceiling in ldr_num does not cover it (`RENUM 65530` is a Syntax error from the
; tokeniser instead, R-RN14).
lrn_order:
                call    lrn_head
lrno_lp:
                call    le_atend
                jr      z,lrno_ok               ; walked it all without overflowing
lrno_line:
                push    hl
                inc     hl
                inc     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                call    lrn_inspan
                jr      c,lrno_span
                ; a line left alone: R-RN12 wants RN_NEW strictly above it, and
                ; lines are ascending, so testing every one of them is the same
                ; test as testing the last.
                ld      hl,(RN_NEW)
                ld      a,l
                sub     c
                ld      a,h
                sbc     a,b                     ; RN_NEW - number: CF set -> below,
                jr      c,lrno_bad              ; and equal falls through to the
                ld      a,l                     ; explicit equality test
                cp      c
                jr      nz,lrno_next
                ld      a,h
                cp      b
                jr      z,lrno_bad              ; RN_NEW == a kept line's number
                jr      lrno_next
lrno_span:
                ; a renumbered line: DE is its number. Refuse past the ceiling.
                ld      a,d
                cp      high (LINENO_CEIL+1)
                jr      c,lrno_inc
                ld      a,e
                cp      low (LINENO_CEIL+1)
                jr      nc,lrno_bad
lrno_inc:
                ; The overflow belongs to the line that needs the number, not to
                ; the addition: failing on the carry here would reject
                ; `RENUM 65529` on a one-line program, because the increment for
                ; a second, nonexistent line wraps. So a wrap parks DE at $FFFF,
                ; above the ceiling, which the next line's test above rejects, and
                ; which is harmless if there is no next line.
                ld      hl,(RN_INC)
                add     hl,de
                jr      nc,lrno_set
                ld      hl,$FFFF
lrno_set:
                ex      de,hl
lrno_next:
                pop     hl
                call    le_skipline
                jr      lrno_lp
lrno_bad:
                pop     hl
                or      a                       ; CF clear = refuse
                ret
lrno_ok:
                scf
                ret

; --- le_auto: AUTO [<start>][,<inc>] -- parse only (LE_OP_AUTO) ------------
; docs/spec-basic-editverb.md section 3.3. Only the argument is here; AUTO's
; modal prompt loop is main-resident because it drives read_line, dispatch_line
; and CHPUT, none reachable from a page-1 tenant. The statement head that
; calls this is sub/pgmedit.asm pe_auto; the loop is main's exa_loop.
;   IN : RN_PTR = the statement cursor, ON the AUTO token.
;   OUT: AU_NUM / AU_INC; LE_STATUS = 0, or the ERR CODE (2 or 5).
;
; AUTO's defaults are not RENUM's: `RENUM ,,5` starts at 10 (R-RN5) and
; `AUTO ,7` starts at 0 (R-AU4). Bare `AUTO` is 10 all the same, so 10 is a
; whole-argument-absent rule here and a per-field default there.
le_auto:
                ld      hl,(RN_PTR)
                inc     hl                      ; past the AUTO token
                ld      de,10
                ld      (AU_INC),de             ; R-AU1/R-AU2: the increment is 10
                ld      (AU_NUM),de             ; unless a comma form changes it, and
                                                ; bare AUTO starts at 10
                ld      b,0                     ; B = 1 once a START has been seen
                call    ldr_num                 ; (ldr_num preserves BC)
                jr      nc,lau_comma
                ld      (AU_NUM),de
                inc     b
lau_comma:
                call    ldr_skipsp
                cp      ','
                jr      nz,lau_end
                inc     hl
                ; R-AU5: an absent increment after the comma is 0, which the
                ; check below turns into ERR 5 (so bare `AUTO ,` is Illegal
                ; function call).
                ld      de,0
                ld      (AU_INC),de
                ; R-AU4: with a comma present and no start typed, the start is 0
                ; (the same DE = 0).
                ld      a,b
                or      a
                jr      nz,lau_inc
                ld      (AU_NUM),de
lau_inc:
                call    ldr_num
                jr      nc,lau_end
                ld      (AU_INC),de
lau_end:
                ; R-AU9: a ':' tail is accepted and then abandoned; anything else
                ; is ERR 2.
                call    ldr_eos                 ; NZ + A=2 unless end-of-statement
                jr      nz,lau_fail
lau_ok:
                ld      hl,(AU_INC)             ; R-AU5: increment 0 is ERR 5
                ld      a,h
                or      l
                ld      a,5
                jr      z,lau_fail
                xor     a
lau_fail:
                ld      (LE_STATUS),a
                ret
