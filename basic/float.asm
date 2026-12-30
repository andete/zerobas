; float.asm — math float pack: resident half (included inside
; basic/main.asm). See docs/concepts/numbers.md.
;
; A number's text is read by basic/number.asm and made by basic/numtext.asm. Here are:
;   * neg_de (flt_neg is in basic/str-engine.asm, where there is room).
;
; Own-design algorithms; number FORMAT is MSX2 TH; token bytes oracle-pinned. No disassembly.

                include "basic/numtext.asm"
; $325C, a math-pack entry a disk ROM calls directly (the NMS 1200's LOF / LOC): DAC (a single) times
; BC:DE (a single), a double. The body is basic/pubent-math.inc's.
; --- ev_f_arr: array-element rvalue  A(i[,j...])  --------------------------
; BC=key, (FACTYP)=type, HL=cursor at '(' on entry (reached from ev_f_name,
; expr.asm, right after var_name_key; ev_f reaches that only for a plain
; letter, never a function token, so a '(' after a plain name is a subscript).
; Resolves via ary_op0_vt (op=RESOLVE, auto-dim on read), then loads
; FACTYP and FAC or DE like var_load_fac's value-field read.
; An error in a subscript or in the resolve raises and does not return here.
ev_f_arr:
                call    ary_op0_vt     ; HL=cursor, DE=elem_addr
                push    hl
                ex      de,hl               ; HL = elem addr = the value field (DE dead)
                ld      a,(FACTYP)
                call    vlf_value           ; var_load_fac's value-field read:
                pop     hl                  ; FACTYP, then DE = int16 or FAC
                ret

; =============================================================================
; String arrays (docs/spec-basic-arrays-slice3-strings.md).
; A string element is a 3-byte descriptor, stored like a string variable's. What is
; here is the glue at the two dispatch sites, reached from page-1 call sites through a
; `$`-name-followed-by-`(` peek (interp.asm's ex_let_str, basic/strvar.asm's
; ev_f_svar), both built on ary_op0_vt.
; =============================================================================

; exec_stmt's: a STOP or CTRL-STOP was pressed
es_bl:
                call    skipsp_test         ; CONT goes on at the separator, past the blanks before it
                call    iscntc
                jp      es_next             ; no trap test at this boundary

; HL = a descriptor: if its bytes lie between DE and BC it is the best so far. HL ends behind it.
sgc_see:
                ld      a,(hl)
                inc     hl
                or      a
                ld      a,(hl)
                inc     hl
                jr      z,sgcs_next          ; an empty one has no bytes
                push    hl
                ld      h,(hl)
                ld      l,a
                rst     $20
                jr      c,sgcs_no
                push    hl
                or      a
                sbc     hl,bc
                pop     hl
                jr      nc,sgcs_no
                ex      de,hl
                pop     ix
                push    ix
sgcs_no:
                pop     hl
sgcs_next:
                inc     hl
                ret

; out_of_memory: every Out of memory a statement or an expression runs into, as on the
; VG-8020: the stack of FOR, GOSUB and trap records is emptied, so a trapped one leaves the
; handler room to work in, and a RETURN there is `RETURN without GOSUB`. A typed ERROR 7 and
; Out of string space empty nothing. Evidence: probes/basic/basic_probe_memedge.py.
out_of_memory:
                call    ctl_reset
                ld      a,ERRNO_OOM
                jp      raise_error

; IMOD, the math pack's published entry: HL := the remainder of DE divided by HL, two integers, FACTYP 2, with DE's sign; DE = twice the
; remainder, without a sign. HL = 0 is Division by zero. Page 0 alone, as IDIV. Evidence: evidence/idiv_probe.py --mod.
                ds      $323A - $, $00
                call    signed_mod
                ex      de,hl
                ret

hook_jp:        jp      (hl)
; arl_getbyte -- the next byte of the file in use, whose block it is, on
; tape or on disk (or a cartridge's), as MS-BASIC finds it. A = the byte, CF clear; CF set = the end. Keeps nothing.
arl_getbyte:
                ld      hl,(PTRFIL)
arl_file:                                   ; HL = the block
; The next byte of the file whose block is at HL: A, CF clear; at the end A = $1A, CF set. A disk's: H.INDS in
; BASIC's frame, HL = the block; BASIC's HL, DE and BC pushed, which the handler takes off when it returns past our call.
                ld      a,8
                call    blk_ext
                jp      c,ext_call
                bit     2,(hl)              ; a RANDOM file: 61, and only now, behind every check of the statement's text
                jp      nz,gp_bfm           ; Evidence: probes/basic/answers/readmode.bas
                call    din_inds
                ei                          ; a hook is a CALLF
                ret

; --- list_num: DE as a line number, without blanks. ln_div_entry: the same for HL.
ln_div_entry:
                ex      de,hl
list_num:
                call    line_text
                jp      print_string

                ds      $325C - $, $00
ms_smul_ent:                                ; $325C
                jp      ms_smul
; --- the small parts of basic/numwrite.asm
; The digit before place D, in front of the text.
nf_put:
                dec     d
                ld      a,d
                cp      e
                ld      a,'0'
                jr      nc,nf_put1              ; (a place in front of the first digit too)
                push    hl
                ld      a,d
                call    nf_at
                pop     hl
                add     a,'0'
nf_put1:
                dec     hl
                ld      (hl),a
                ret
nf_at:                                          ; A = a place -> HL = its digit, and A
                add     a,low FO_DIG
                ld      l,a
                ld      h,high FO_DIG
                ld      a,(hl)
                ret
nf_sign:                                        ; A = '-', '+' if the format wants it, or ' '. Keeps CF
                ld      a,(DAC)
                bit     7,a
                ld      a,'-'
                ret     nz
                ld      a,(NF_FORM)
                bit     3,a
                ld      a,'+'
                ret     nz
                ld      a,' '
                ret

; $3297 must hold `pop hl / ret` (Punch & Judy and Harry Fox call it, docs/
; game-internal-addresses.md): a fixed address (tools/pin_plan.py), placed after an
; unconditional `ret`; the `ds` pads up to it.
; BC, DE := the last point + (BC,DE), for STEP, DRAW and CIRCLE. Clobbers HL, F.
gr_from_last:
                ld      hl,(GRPACX)
                add     hl,bc
                ld      b,h
                ld      c,l
                ld      hl,(GRPACY)
                add     hl,de
                ex      de,hl
                ret

                ds      $3297 - $, $00
basicint_3297:
                pop     hl
                ret
; --- vars_reset: no variables and no arrays ---------------------------------
; The variables begin right after the program, so whenever VARTAB moves (every
; program edit) they are gone. Like stock MSX-BASIC, a program edit clears them all.
; Callers: new_prog and new_prog_quiet (basic/files.asm), run_prog, clr_done,
; relink (basic/strvar.asm).
; Also resets the string heap (heap_reset, basic/str-engine.asm): the whole
; chain (scalars, string scalars, arrays) is wiped, so nothing live can hold a
; reference into the heap and it is reclaimed at once. clear_vars (vars.asm)
; makes the same call, so run_prog/ex_clear see it twice (idempotent);
; relink and a standalone new_prog (LOAD) call vars_reset without clear_vars.
; Clobbers A, B, C, H, L.
vars_reset:
                ; Clearing the variable world disarms `ON ERROR` (VG-8020, 14
                ; cases; docs/spec-basic-onelin-reset-scope.md §3/§4): RUN, NEW,
                ; CLEAR (direct or in-run, MAXFILES too: it ends `jp clr_done`)
                ; and every program edit disarm; DIM, string traffic, a plain
                ; direct statement and a STOP/CONT suspension do not. That is
                ; exactly this routine's callers, which is why the zero lives
                ; here and not in clear_vars: a program edit never reaches
                ; clear_vars. It is not an invalidation of a stale link address:
                ; the reference disarms on an append that moves nothing. Placed at
                ; the head so DIM/string traffic cannot reach it on its own.
                ld      hl,0
                ld      (ONELIN),hl
                ; The DATA position obeys the same rule: CLEAR and a program edit put it in
                ; front of the first line, as RESTORE does.
                ; Evidence: evidence/kwt3_datareset.py@75c35e018.
                ld      hl,(TXTTAB)
                dec     hl
                ld      (DATPTR),hl
                ld      (TEMP),hl           ; as on the references. Evidence: evidence/target_probe.out
                call    heap_reset
; vars_empty: no variables and no arrays, from the program's end on.
vars_empty:
                ld      hl,(VARTAB)
                ld      (ARYTAB),hl
                ld      (STREND),hl
                ret


; =============================================================================
; flt_to_int16 (spec §9.4, §10.3)
; =============================================================================

; --- flt_to_int16: the real number in FAC -> DE, truncated toward zero
; maths, which knows its value is small. No error: DE = 0 outside -32769 < x < 65536.
; Statements and functions convert with fac_to_int_strict / fac_to_int_addr, which raise.
; Evidence: tests/test_float.py.
flt_to_int16:
                ld      c,1
                jp      domain_convert_core

; flt_neg is at the end of the low region, in basic/main.asm.
