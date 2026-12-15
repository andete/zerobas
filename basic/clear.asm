; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; clear.asm — the CLEAR statement handler.
;
;   CLEAR [<string-space>][,<memory-top>]
;
; Sets the string pool size (POOLSIZE) and the highest address BASIC may use
; (HIMEM). Both arguments are optional, and a bare `CLEAR` is valid. Game
; loaders do `CLEAR <strings>,&Hxxxx` before `BLOAD"…",R`.
;
; <string-space> is range-checked as an int16 (negative is Illegal function
; call) and stored in POOLSIZE only once the whole statement is accepted.
; <memory-top> is range-checked (clr_himem, clr_chk) and both values must leave
; room above the program (clr_floor), else Out of memory (clr_oom). An accepted
; CLEAR wipes the variables, closes every open file (clr_files) and moves the
; stack when the pool's frontier moves (ctl_reloc). A rejected CLEAR changes
; nothing.
;
; HIMEM ($FC4A) is consulted by clear_vars (heap_reset computes
; FRETOP := min(HIMEM,TXTMAX) and the pool floor derives from it), so the store
; is not inert: `CLEAR ,200:A=1` answers Out of memory.
;
; Each argument passes through the checked evaluators (docs/spec-basic-evalchk.md), so a malformed
; expression is not swallowed; trailing garbage falls through to `stmt_error`
; via the normal `exec_stmt` dispatch.
;
; Clean-room: original code. CLEAR *semantics* (string space + memory ceiling)
; from the public MSX-BASIC language reference; the CLEAR token ($92) is from the
; MSX2 Technical Handbook Table 2.20 and HIMEM ($FC4A) from the C-BIOS system
; variables (see sysvars.inc / PROVENANCE.md). No disassembly.
;
; Entry: ex_clear, HL -> the CLEAR token. On success continues the statement
; loop (`jp exec_stmt`), so `CLEAR …:SCREEN n:BLOAD …` chains on one line.

; The arguments are evaluated first (they may still read variables), then
; everything (VARTAB / DEFtbl / strings) is wiped, as NEW does.
ex_clear:
                call    stmt_bare_end       ; Z iff the statement ends here
                jr      z,clr_done
                ; No special case for a leading comma (docs/spec-basic-clrfix.md): `CLEAR ,200` is a Syntax error
                ; on the VG-8020 and the CF-3300. The empty first argument reaches
                ; eval_int16_checked, ev_f_empty sets the deferred FPERR=4 and that
                ; routine's own check_expr_errors raises it before POOLSIZE is stored
                ; and before clear_vars can eat the ON ERROR trap.
                ; The new pool size rides the stack ([new], pushed below) and
                ; clr_floor reads it from there; POOLSIZE is not written until CLEAR
                ; is accepted, so a rejected CLEAR leaves it untouched.
                ; Evidence: evidence/t6enum_b6.out.
    IF CLEARPOOL
                ; The argument is recorded and checked first: Overflow beyond int16
                ; (raised by get_int16_checked), Illegal function call inside it, plus
                ; a type check (`CLEAR "200"` is Type mismatch). Both rejects run at
                ; ex_clear's own depth (exec_stmt `jp`s here), so neither needs
                ; return-address parking.
                ; The int16 entry point, not the byte one: `CLEAR 500` is accepted on
                ; both references.
                call    eval_int16_checked  ; DE = int16, or aborts
                bit     7,d                 ; sign bit, tested in place
                jp      nz,gb_illegal       ; negative -> ERR 5
    ELSE
                call    eval                ; <string-space>, evaluated and ignored
                ld      de,(POOLSIZE)       ; ...so the "new" size is the current one
    ENDIF
                push    de                  ; [new]: not stored until CLEAR is accepted, so a fault in
                                            ; the memory-top argument, the range check or the
                                            ; fit check leaves POOLSIZE as it was
                call    skip_comma          ; a second (memory-top) arg?
                jr      z,clr_himem         ; yes -> the memory-top arm
                ; No second argument: the ceiling stays where it is, and the new
                ; string space must fit under it by the same rule the memory-top arm
                ; applies (floor = PRGEND + POOLSIZE + margin).
                ld      de,(HIMEM)          ; "value" = the CURRENT ceiling
                jr      clr_chk             ; (in range: only CLEAR, boot and the disk
                                            ; kernel store HIMEM, all inside the window)
clr_himem:
                ; Reached by `jr z,clr_himem` above (the comma).
                rst    $10                ; past the comma
                ; The value is coerced in the MSX address domain (docs/spec-basic-himdom.md),
                ; -32768..65535 (as
                ; basic/poke.asm): `CLEAR 200,50000` and `&HFFFF` are accepted on the
                ; VG-8020 and the CF-3300, `CLEAR 200,70000` is ERR 6. eval_addr
                ; defers (sets FPERR, returns), so check_expr_errors is a separate call;
                ; it preserves DE and raises before the store and the wipe.
                ; Range rules, agreed by both machines (docs/spec-basic-himrange.md):
                ;   value >= 65536         -> ERR 6 (eval_addr sets FPERR=1)
                ;   value >  $F380 (62336) -> ERR 5 (above the top of RAM)
                ;   value <  $8000         -> ERR 5 (below RAM, in ROM)
                ;   $8000 <= value < floor -> ERR 7 (no room for prog + strings)
                ;   floor <= value <= $F380-> accepted, HIMEM moves
                ; floor = PRGEND + POOLSIZE + CLR_HIMEM_MARGIN, with the NEW pool size
                ; read off the stack; variables do not count because CLEAR wipes them.
                ; The upper edge is a fixed $F380, not the live HIMEM (boot HIMEM
                ; differs between the machines, yet raising it back up works).
                ; The low edge is a range, not a sign test: &H9000 has bit 15 set like
                ; -1 yet is accepted.
                ; Evidence: evidence/himdom_probe.py.
                call    eval_addr           ; DE = -32768..65535, FPERR=1 past it
                call    fperr_test
                jr      nz,clr_h_raise      ; >=65536: overflow pending -> ERR 6;
                                            ; skip the range check (DE is 0 here anyway)
                                            ; and HL is still the statement cursor.
clr_chk:                                    ; both arms: [new] stacked, HL = cursor
                push    hl                  ; guard the cursor across the arithmetic
                                            ; The statement must END here before the value
                dec     hl                  ; is range-checked or acted on: `CLEAR 1,2,3` is
                call    stmt_bare_end       ; ERR 2 (not 5), `CLEAR 200,&H8100,3` is 2 (not 7),
                ld      a,4                 ; but an overflow still wins (`CLEAR 200,70000,3` = 6).
                jr      nz,clr_h_set        ; FPERR 4 through clr_h_set leaves POOLSIZE alone.
                                            ; Evidence: evidence/clear3_run.out.
                ld      hl,CLR_HIMEM_TOP    ; value > $F380 -> ERR 5. No `or a`: both
                sbc     hl,de               ; of stmt_bare_end's Z exits leave CF = 0
                jr      c,clr_h_ill
                bit     7,d                 ; value <= $7FFF (< $8000) -> ERR 5
                jr      z,clr_h_ill
clr_floor:
                pop     bc                  ; the cursor
                pop     hl                  ; HL = the NEW pool size
                push    hl
                push    bc                  ; [new][cursor] again
                ld      bc,(PRGEND)         ; floor = PRGEND + POOLSIZE + margin
                add     hl,bc
                jr      c,clr_oom           ; floor past 65535: no ceiling fits (both
                ld      bc,CLR_HIMEM_MARGIN ; references: ERR 7); else the sum wraps
                add     hl,bc               ; to a small floor
                jr      c,clr_oom
                                            ; Evidence: evidence/clearwrap_run.out.
                scf
                sbc     hl,de               ; floor - value - 1: CF iff value >= floor
                jr      c,clr_h_ok          ; value >= floor -> accepted
clr_oom:
                ld      a,6                 ; value < floor -> ERR 7 Out of memory
                db      $21                 ; (fperr_to_err[6] = 7); ld hl,nn: steps over the
                                            ; next 2-byte load (HL is popped below)
clr_h_ill:
                ld      a,3                 ; ERR 5 Illegal function call
clr_h_set:                                  ; (fperr_to_err[3] = 5)
                call    penderr_set         ; preserves DE and the pushed cursor
clr_h_ok:
                pop     hl
clr_h_raise:                                ; [new] still stacked -- a raise re-bases SP
                call    check_expr_errors   ; raise BEFORE any store and the wipe
                ; An accepted CLEAR closes every file; a rejected one (ERR 5 / 7,
                ; raised above) leaves them open. The channels close under the OLD
                ; pool size and ceiling, since each channel's block is located from
                ; both (sub/strheap.asm sh_chan_addr) and nothing has stored the new
                ; ones yet.
                ; Evidence: evidence/clearopen_probe.py.
                push    de                  ; [new][ceiling]
                call    clr_files
                pop     de
                ld      (HIMEM),de          ; record CLEAR's ceiling
                pop     bc
                ld      (POOLSIZE),bc       ; and its string space
                jr      clr_wipe
clr_done:                                   ; a bare CLEAR: nothing moved yet
                call    clr_files
clr_wipe:
                push    hl                  ; clear_vars clobbers HL; guard the
                                            ; statement cursor across the wipe
                ; CLEAR moves the pool's frontier and the machine stack is based on
                ; it (docs/spec-basic-spmerge.md §9). A bigger string pool drops
                ; `strheap_varceil()`, which would leave the stack above the new
                ; frontier, inside the pool, so the next string allocation would
                ; overwrite it. The stack is therefore moved by the delta below.
                ld      hl,(CSP)            ; the frontier BEFORE the wipe
                push    hl
                call    hstke
                call    clear_vars
                call    vars_reset          ; CLEAR wipes any live scalars/arrays too;
                                            ; PRGEND is already valid here
                                            ; (a program may already exist)
                pop     hl                  ; the OLD frontier
                ld      de,(CSP)            ; the NEW one
                or      a
                sbc     hl,de               ; HL = how far the frontier FELL
                jr      c,clr_nomove        ; it ROSE (a smaller pool): the stack is
                                            ; still below it; a negative delta would wrap
                                            ; ctl_reloc
                ex      de,hl               ; DE = the delta, HL = the new frontier --
                call    ctl_reloc           ; ctl_reloc's contract; moves the block, SP and SAVSTK
clr_nomove:
                jp      fch_modes_zero      ; the blocks' modes, then the next statement (HL)

clr_files:                                  ; close every file, HL kept
                push    hl
                call    fch_close_all
                pop     hl
                ret