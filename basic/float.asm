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

for_type:                                   ; A = the loop variable's type, from its entry
                ld      hl,(TEMP)
                dec     hl
                dec     hl
                dec     hl
                ld      a,(hl)
                ret

; --- new_prog: clear the stored program (NEW) --------------------------------
; Empty program = a $0000 link word at the text base. Clobbers everything.
; Every open file is closed first, but not file 0, from which LOAD reads. The cold boot's early reset enters at new_prog_quiet, without the hooks.
new_prog:
                call    new_prog_quiet
                call    hrunc
                jp      clear_vars

; --- ev_f_con: the number CHRGTR ($4666) has read, for an evaluator that starts at $46E6; the text goes on at CONTXT.
ev_f_con:
                ld      hl,CONTYP
                ld      a,(hl)
                inc     hl
                call    vlf_value
                ld      hl,(CONTXT)
                ret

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

; IMOD, the math pack's published entry: HL := the remainder of DE divided by HL, two integers, FACTYP 2, with DE's sign; DE = twice the
; remainder, without a sign. HL = 0 is Division by zero. Page 0 alone, as IDIV. Evidence: evidence/idiv_probe.py --mod.
                ds      $323A - $, $00
                call    signed_mod
                ex      de,hl
                ret

; et_find: HL = text number A, from 1, of the list whose first 0 HL is at. Clobbers A, B.
et_find:
                ld      b,a
et_skip:
                ld      a,(hl)
                inc     hl
                or      a
                jr      nz,et_skip
                djnz    et_skip
                ret

; --- nr_char: HL to the next character that is not a blank; A = it, a capital. nr_blank: Z = A is a blank.
nr_skip:
                inc     hl
nr_char:
                ld      a,(hl)
                call    nr_blank
                jr      z,nr_skip
                jp      upcase

; boot_run -- $4173's routine, where a disk ROM's hand-over jumps after its banner (page 1 = main, the line it
; wrote at BUF+10): the stack from STKTOP, then the hand-over line, RUN or RUN"AUTOEXEC.BAS, whose RUN calls
; H.STKE (MemMan's message lands there), and the prompt.
; Evidence: docs/archive/disk/disk-basic-hooks.md "The hand-over at boot", evidence/AE_zbnms_boot.out.
boot_run:
                ld      sp,(SAVSTK)
                call    autoexec_run        ; the hand-over's RUN"AUTOEXEC.BAS (cload.asm)
                jp      repl                ; read/eval loop (never returns)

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
; --- run_prog: execute the stored program (RUN) ------------------------------
; RUN closes the files, clears the variables and the control stacks, then runs lines from the one in HL on.
;
; Where a run is, is two cells, as in MS-BASIC (evidence/runcells_probe.out): CURLIN, the number of the line,
; $FFFF for a typed one, and the place in the text. A place is always a separator: the `:` before a
; statement, or the end byte of the line before, behind which the next line's link and number follow.
; The loop goes from line to line by the text alone, not by the links, as MS-BASIC does.
;
; There is one place where a program goes on: go_line for GOTO, GOSUB, a trap and an error handler, go_stmt
; for RETURN, NEXT, RESUME and CONT. They jump to it from whatever depth they are at: the stack is taken
; back to SAVSTK, the newest FOR or GOSUB frame, as on the references. What ends a run (END, a Break,
; an error) goes to the prompt the same way (repl, basic/repl.asm).
run_prog:
                call    ms_runc             ; HL = the end byte before the first line; (RUN <lineno> does not call H.RUNC)
                inc     hl
; go_line: HL = the line to go on with (its link field).
go_line:
                dec     hl                  ; the end byte before it
; go_stmt: HL = the place to go on at, a `:` or a line's end byte; CURLIN = the line it is in. A statement that moved
; SAVSTK ends here too (FOR, the end of a NEXT loop).
go_stmt:
                ld      sp,(SAVSTK)
; STOP, CTRL-STOP and the traps are looked at by exec_stmt, on every separator.
                jp      exec_stmt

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
