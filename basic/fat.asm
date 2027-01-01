; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fat.asm -- FOR (ex_for) and the place where CONT goes on (cont_record).
;
; CLEAN-ROOM: written from the documented behaviour of MSX BASIC and from black-box
; runs of the original machines (basic/PROVENANCE.md); no ROM was disassembled.

; --- ex_for: FOR <variable>=<start> TO <limit> [STEP <step>] ---------------------
; The variable is made before the start is worked out, as LET does. Start, limit and step become the variable's own type here,
; once: a `%` loop cuts them toward zero and raises Overflow for what it cannot hold, a single one rounds them to six digits.
; The frame has them as doubles, so NEXT has nothing to convert. It is built on the stack as the values come, as on the
; references: the text behind the statement and its line, the limit, the step, and the rest when all is well (docs/control-stack.md).
; Whatever stands behind the last value is a Syntax error when the program goes on from there. An expression keeps its end in TEMP2.
; A `(` behind the name (`FOR A(1)=`) fails the `=` test. Evidence: evidence/forbuild_probe.out, probes/basic/answers/foragain.bas.
ex_for:
                call    req_name_p           ; BC = the name, (FACTYP) = its type; an element is a Syntax error at its `(`
                push    hl                  ; the references have a word more here, which counts for Out of memory
                call    ptg_scalar          ; DE = the variable's value, A = its type
                pop     hl
                call    let_val             ; the start, as LET stores it: the references go through LET's code too
                rst     $08
                db      TO_TOKEN
                rst     $28
                jp      z,err_type          ; a string variable has its start value by now
                push    hl
                call    skip_stmt_tail
                ld      (ENDFOR),hl
                ex      de,hl               ; DE = the body
                ld      hl,(SAVSTK)
fo_scan:                                    ; a loop that this same FOR opened before goes, with all loops inside it
                ld      a,(hl)
                cp      FOR_TOKEN
                jr      nz,fo_new           ; a GOSUB, or no frame at all
                ld      bc,FOR_FRAME-2
                add     hl,bc
                ld      a,(hl)
                inc     hl
                ld      b,(hl)
                inc     hl
                sub     e
                jr      nz,fo_scan
                ld      a,b
                sub     d
                jr      nz,fo_scan
                pop     de
                pop     bc
                ld      sp,hl
                ld      (SAVSTK),hl
                push    bc
                push    de
fo_new:
                ld      de,FOR_ROOM
                call    frame_room
                jp      c,out_of_memory     ; it would reach the variables: Out of memory
                ld      hl,(ENDFOR)
                pop     de
                ex      (sp),hl             ; [the body], in the place of the way back
                ex      de,hl
                ld      de,(CURLIN)
                push    de                  ; [its line]
                push    de                  ; (the references keep the loop's type there: `FRE(0)` counts it)
                call    eval
                pop     af                  ; (DE has the value)
                call    for_push            ; [the limit]
                call    set_factyp2         ; no STEP: the integer 1
                ld      a,(hl)
                ld      de,1
                cp      STEP_TOKEN
                call    z,inc_eval
                call    for_push            ; [the step]
                jr      z,for_ends          ; A = 0: `STEP 0` ends never
                rlca
                ld      a,4                 ; a positive step: when the variable is greater
                jr      nc,for_ends
                ld      a,1                 ; a negative one: when it is less
for_ends:
                ld      c,a
                call    for_type
                ld      (FACTYP),a
                ld      b,a
                cp      2
                jr      nz,for_real
                ld      a,6                 ; the rest of an integer loop's 16 bytes
for_pad:
                push    hl
                dec     a
                jr      nz,for_pad
for_real:
                push    bc                  ; [what ends it, the type]
                ld      hl,(TEMP)           ; the variable's value: let_val put it there
                push    hl
                ld      a,FOR_TOKEN
                push    af
                inc     sp
                ld      (SAVSTK),sp
                ld      hl,(TEMP2)
                jp      exec_stmt

; ---------------------------------------------------------------------------------------
; --- set_errflg: A = an ERR code -> call H.ERRO, then ERR := the code -------
; The VG-8020 calls the published error hook H.ERRO ($FFB1) once on every error --
; trapped or not, from ERROR or BASIC itself -- before ERR is stored, with E = the code,
; and takes the code back from E (a hook doing `ld e,5` turns ERROR 7 into Illegal
; function call). Every site that records an error calls this instead of storing
; ERRFLG directly. The editor rejects that print a fixed message (line too large,
; line-buffer overflow, CONT at the prompt) keep that message even if a hook rewrites E.
; Out: A = the (possibly rewritten) code. Clobbers DE.
; Evidence: evidence/catalias_design.md, evidence/herro_probe.py@75c35e018, evidence/strspace_run5.out.
set_errflg:
                ld      e,a
                call    H_ERRO              ; RET unless something hooked it
                ld      a,e
                ; A Device I/O error (19) waits for Ctrl-STOP to be released: the tape BIOS
                ; returns at the press with the key down, and the run loop polls the key's
                ; level, so an ON ERROR handler entered with it down would break at its first
                ; statement, where the VG-8020 runs it. Done here, which every raise
                ; passes. F is preserved.
                ; Evidence: probes/tape/bios_probe_tapdiff.py, evidence/caswbrk_hold_tap.out.
                push    af
                cp      19
                call    z,brk_release
                pop     af
                ld      (ERRFLG),a
                ret

; --- ex_cont: CONT statement -- resume a STOPped / broken program ------------
; If a CONT resume point is live (recorded by cont_record at the last run stop,
; and not invalidated by RUN / NEW / CLEAR / a program edit), restore CURLIN and
; go on at OLDTXT. Otherwise report "Can't CONTINUE".
; Reached as a direct-mode statement from the REPL.
; CONT does not consume the resume point (docs/spec-basic-cont-record.md §2.1): a second bare CONT
; re-resumes the
; same point, and after a run that has finished that point is the $0000 end
; marker, so it resumes past the end, runs nothing and returns silently to Ok.
ex_cont:
                ld      hl,(OLDTXT)
                ld      a,h
                or      l
                jr      z,ex_cont_no        ; nothing to continue
                ; The control stack is as the run left it. go_stmt drops what is after CONT on the typed
                ; line, as the VG-8020 does.
                ld      de,(OLDLIN)
                ld      (CURLIN),de
                jp      go_stmt
ex_cont_no:
                ld      a,17                ; Can't CONTINUE, an ordinary error, typed or not
                jp      raise_error         ; (as the VG-8020). Evidence: evidence/contusr_run.out.

ex_out:
                call    eval_addr
                call    vdp_comma_byte      ; BC = the port, DE = the byte value. No HL
                                            ; guard around `out (c),a` (out preserves HL).
                ld      a,e                 ; A = low byte of value
                out     (c),a               ; raw Z80 port write
                ret                         ; HL still the cursor (out preserves it)

; DRAW and PLAY's parts here
    IF DEFINED MSX2_BASIC
CIRCLE_PART     defl    8
                include "basic/circle.asm"
MCL_PART        defl    30
                include "basic/mcl.asm"
CIRCLE_PART     defl    5
                include "basic/circle.asm"
MCL_PART        defl    39
                include "basic/mcl.asm"
    ENDIF
; cont_record sits here, at the hole before the $6CF3 pin, so
; the `jr`s that span the hole keep their reach. program.asm holds the copies
; assembled when the pins are off.
; Evidence: tools/pin_plan.py.
cont_record:
                ld      de,(CURLIN)
                ld      a,d
                and     e
                inc     a
                ret     z                   ; a typed line: leave the resume point alone
                ld      (OLDTXT),hl
                ld      (OLDLIN),de
                ret

