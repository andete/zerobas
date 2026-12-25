; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; clear.asm — the CLEAR statement handler.
;
;   CLEAR [<string-space>][,<memory-top>]
;
; Sets the size of the string space and the highest address BASIC may use
; (HIMEM). Both arguments are optional, and a bare `CLEAR` is valid. Game
; loaders do `CLEAR <strings>,&Hxxxx` before `BLOAD"…",R`.
;
; <string-space> is range-checked as an int16 (negative is Illegal function
; call), <memory-top> by clr_chk, and both must leave room above the program
; (mem_fit), else Out of memory. An accepted CLEAR wipes the variables, closes
; every open file (clr_files) and starts the stack anew under STKTOP. A rejected one leaves the variables, the files and the layout.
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
; loop (exec_stmt), so `CLEAR …:SCREEN n:BLOAD …` chains on one line.

; The arguments are evaluated first (they may still read variables), then
; everything (VARTAB / DEFtbl / strings) is wiped, as NEW does.
ex_clear:
                call    stmt_bare_end       ; Z iff the statement ends here
                jr      z,clr_done
                ; No special case for a leading comma (docs/spec-basic-clrfix.md): `CLEAR ,200` is a Syntax error
                ; on the VG-8020 and the CF-3300. The empty first argument reaches
                ; eval_int16_checked, whose eval raises it before the layout is stored
                ; and before clear_vars can eat the ON ERROR trap.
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
                push    de                  ; [new]: the string space, stored when CLEAR is accepted
                call    skip_comma          ; a second (memory-top) arg?
                jr      z,clr_himem         ; yes -> the memory-top arm
                ; No second argument: the ceiling stays where it is, and the new
                ; string space must fit under it by the same rule.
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
                ; raises that before the store and the wipe.
                ; Range rules, agreed by both machines (docs/spec-basic-himrange.md):
                ; value >= 65536         -> ERR 6 (raised by eval_addr)
                ;   value >  $F380 (62336) -> ERR 5 (above the top of RAM)
                ;   value <  $8000         -> ERR 5 (below RAM, in ROM)
                ;   no room for program + strings + files -> ERR 7 (mem_fit)
                ; The upper edge is a fixed $F380, not the live HIMEM (boot HIMEM
                ; differs between the machines, yet raising it back up works).
                ; The low edge is a range, not a sign test: &H9000 has bit 15 set like
                ; -1 yet is accepted.
                ; Evidence: evidence/himdom_probe.py.
                call    eval_addr           ; DE = -32768..65535, else Overflow
clr_chk:                                    ; both arms: [new] stacked, HL = cursor
                push    hl                  ; guard the cursor across the arithmetic
                                            ; The statement must END here before the value
                dec     hl                  ; is range-checked or acted on: `CLEAR 1,2,3` is
                call    stmt_bare_end       ; ERR 2 (not 5), `CLEAR 200,&H8100,3` is 2 (not 7),
                ld      a,2                 ; but an overflow still wins (`CLEAR 200,70000,3` = 6).
                jr      nz,clr_h_set        ; raised before anything is stored
                                            ; Evidence: evidence/clear3_run.out.
                ld      hl,CLR_HIMEM_TOP    ; value > $F380 -> ERR 5. No `or a`: both
                sbc     hl,de               ; of stmt_bare_end's Z exits leave CF = 0
                jr      c,clr_h_ill
                bit     7,d                 ; value <= $7FFF (< $8000) -> ERR 5
                jr      z,clr_h_ill
                pop     hl                  ; the cursor
                pop     bc                  ; the string space
                push    hl
                push    de                  ; [cursor][ceiling]
                ld      a,(MAXF)
                call    mem_layout
                ld      bc,CLR_ROOM
                call    mem_fit
                push    hl
                push    de
                call    clr_files           ; they close where they still are: FILTAB is the old one
                pop     de
                pop     hl
                call    mem_set
                pop     hl
                ld      (HIMEM),hl
                pop     hl
                jr      clr_wipe
clr_h_ill:
                ld      a,5                 ; ERR 5 Illegal function call
clr_h_set:
                jp      raise_now
clr_done:                                   ; a bare CLEAR: nothing moved yet
                call    clr_files
clr_wipe:                                   ; HL = the text behind the statement
                ; Every FOR and GOSUB ends and STKTOP may have moved, so the stack starts anew there. It goes first:
                ; what is wiped below may be where it was.
                ex      de,hl
                ld      hl,(STKTOP)
                dec     hl
                dec     hl
                ld      sp,hl
                ld      hl,rp_ran           ; the run loop's return
                push    hl
                push    de
                call    hstke
                call    clear_vars
                call    vars_reset          ; CLEAR wipes any live scalars/arrays too;
                                            ; VARTAB is already valid here
                                            ; (a program may already exist)
                call    fch_zero            ; the blocks may stand somewhere new: every mode 0, closed
                                            ; Evidence: evidence/clearmode_ref.out.
                pop     hl
                jp      exec_stmt           ; the word a handler's `ret` uses went with the old stack

clr_files:                                  ; close every file, HL kept
                push    hl
                call    fch_close_all
                pop     hl
                ret
