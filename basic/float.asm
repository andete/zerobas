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
; --- sub_first ---------------------------------------------------------------
; The key scan on (SCNCNT := 1). interp.asm calls it just before the boot scan runs the cartridges' INITs.
; Evidence: probes/bios/biosl/b5sound.asm.
sub_first:
                ld      a,1                 ; key scan on from here
                ld      (SCNCNT),a
                ld      a,$F1               ; TRGFLG idle (triggers and space released), as
                ld      ($F3E8),a           ; the VG-8020 has it when a cartridge starts (its
                                            ; boot has scanned by then; ours scans from
                                            ; here; docs/bios/INITIO.md case XI 1)
                ld      a,11                ; PSG R11 = $0B, as the VG-8020 has it when a
                out     ($A0),a             ; cartridge starts; its GICINI does not write
                out     ($A1),a             ; R11, so it is set once, at boot. Register
                                            ; and value are both 11. No PSG writer runs
                                            ; from the interrupt yet.
                ret

; Placed here to fill the pad ahead of the $3297 pin: a self-contained wrapper
; entered only by `call`; basic/float-arith.asm has the other copy in its ELSE arm.
; Evidence: tools/pin_plan.py.
eval_addr:
                call    eval_any            ; a string is refused after H.FRQI, as on the references
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    50
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    50
                include "basic/mcl.asm"
    ENDIF
; IMOD, the math pack's published entry: HL := the remainder of DE divided by HL, two integers, FACTYP 2, with DE's sign; DE = twice the
; remainder, without a sign. HL = 0 is Division by zero. Page 0 alone, as IDIV. Evidence: evidence/idiv_probe.py --mod.
                ds      $323A - $, $00
                call    signed_mod
                ex      de,hl
                ret

evnf_not:
; NOT where an operand of another operator begins: `2*NOT 0`, `2+NOT 0=0`, `-NOT 0=1`. The VG-8020
; takes NOT there as at an expression's start (over a whole comparison-level expression) and its
; result is the operand: -2, 2, 1.
; Evidence: evidence/KOP_run1.out.
                inc     hl                  ; past NOT
                call    evnf_rel            ; DE / FAC = the comparison-level operand
                call    get_int16_checked   ; -> int16 (else Overflow), FACTYP 2
                call    neg_de              ; NOT x = -x - 1
                dec     de
                ret

; The colour's byte at HL: the bits in C stay, those in B are set. Then the text's cursor comes from below the return address
; and the place goes there. Out: Z iff a comma follows, HL on it.
psp_merge:
                call    RDVRM
                and     c
                or      b
                call    WRTVRM
                ex      de,hl
                pop     bc
                pop     hl
                push    de
                push    bc
                ld      a,(hl)
                cp      ','
                ret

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
evh_done:
                pop     bc                  ; the operand is done: back to who asked for it
                jr      eva_value
ev_f_attr:
                call    attr_hook
eva_value:
                push    hl
usr_ret:
                call    usr_value
                pop     hl                  ; the text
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
