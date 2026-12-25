; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; bload.asm -- main's half of BLOAD from a tape: bload_cont, where the statement goes on once it is read (it runs the tape's loader,
; overflow/bload.asm, and raises its error), and load_handoff, the `,R` call into the loaded program, which must not run inside a CALSLT. A
; disk's BLOAD is the disk ROM's, which takes it over while the name is read (basic/files.asm).
;
; Derived only from basic-spec/docs/spec-bload-r.md and spec-tokenise.md (this
; project's own black-box oracle observations) + the MSX2 Technical Handbook.
; No disassembly.
;
; bload_sub, the tenant wrapper bload_cont calls, sits at the end of basic/cload.asm.
; bload_cont -- ls_bload's continuation: the load and the decision on its status,
; run once the overflow ROM's frame is off the stack. Run from the tenant, a tape load
; went ~26 B deeper than the VG-8020's (SP $F072 against $F08C) into RAM a
; no-CLEAR loader may fill. BL_STAT: 0 loaded, n: ERR n.
bload_cont:
                call    bload_sub           ; the overflow ROM BLOAD tenant 
                ld      a,(BL_STAT)
                or      a
                jp      z,load_handoff      ; plain BLOAD returns; ,R calls EXECPTR
                jp      raise_error         ; A = the tenant's ERR code

; load_handoff -- shared ,R exec handoff.
load_handoff:
                ; The tenant parses the `,R`/`,S` tail and leaves the cursor past it
                ; in FN_RESUME; plain BLOAD continues there, so `BLOAD "Y.BIN":PRINT 1`
                ; prints as on the CF-3300.
                ; `,R` CALLS the program, and when it returns the rest of the line
                ; runs -- `BLOAD"CAS:T",R:PRINT"[OK]"` prints [OK] on the VG-8020,
                ; direct and in a program, whatever the code does to HL/DE/BC. A
                ; `jp (hl)` would let the program's `ret` go back past the statement
                ; and end the line silently. The cursor rides the STACK across the
                ; call, not FN_RESUME: the loaded code may use RAM that is our
                ; workspace but free on the reference.
                ; Evidence: evidence/colon_probe.py.
                ld      hl,(FN_RESUME)
                push    hl                  ; the statement cursor, kept on the stack
                ld      hl,(EXECPTR)
lho_run:                                    ; HL = the start address, the cursor on the stack
                ld      a,(RUNFLAG)
                or      a
                call    nz,lh_jphl          ; ,R: run it; it RETURNS here
lh_back:                                    ; $6CF3's target: a game that pops our
                                            ; return and jumps there lands here with
                                            ; the cursor on top, as after a `ret`
                pop     hl
                jp      lh_adopt            ; the rest of the line runs, ,R or not --
                                            ; after adopting a VARTAB the code moved
lh_jphl:
                ; BLOAD ,R: user machine code in RAM, entered with HL = its own address and
                ; nothing else handed over (a program relying on more is outside this contract)
                ; z80flow: targets external reads=HL
                jp      (hl)

