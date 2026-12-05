; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; clear.asm — the CLEAR statement handler.
;
;   CLEAR [<string-space>][,<memory-top>]
;
; MSX-BASIC's CLEAR sets the size of the string heap and the highest address
; BASIC may use (HIMEM). Both arguments are optional and comma-separated, and a
; bare `CLEAR` is valid. Nearly every game-loader `.BAS` stub does
; `CLEAR <strings>,&Hxxxx` to drop the memory ceiling before `BLOAD"…",R`, so
; reaching BLOAD requires CLEAR to parse the full syntax without raising a
; `syntax error`.
;
; CLEAR also RESETS ALL VARIABLES (VARTAB, the string table, and the per-letter
; DEFtbl) — the MS-BASIC / MSX-BASIC semantics: CLEAR frees the variable space,
; not just resizes the heap.
;
; In the code below: the string-space value becomes the new pool size (POOLSIZE),
; stored only once the whole statement has been accepted, and a negative value is
; Illegal function call. A memory-top value is range-checked (clr_himem, clr_chk),
; and both values must leave room above the program (clr_floor), otherwise Out of
; memory (clr_oom). An accepted CLEAR then wipes the variables, closes every open
; file (clr_files) and moves the stack when the pool's frontier moves (ctl_reloc).
; A rejected CLEAR changes nothing.
;
; 🔴 THE FIVE LINES BELOW WERE TRUE UNTIL D-CLP AND ARE NOW FALSE: there IS a
; string pool, `CLEAR n` sizes it (POOLSIZE; clearpool-acceptance pins FRE("")
; after every size 0..4000), and the HIMEM half two bullets down moves under
; D-HIMRANGE's five measured bands. Kept, struck, so the next reader sees what
; changed (D-EDITBUCKET 2026-09-10) [[a-fix-falsifies-the-justification-beside-it]]:
; ~~zerobas's memory model is deliberately minimal: there is NO string heap, and~~
; ~~the RAM layout is fixed (variables live in VARTAB; BLOAD loads to fixed~~
; ~~regions per sysvars.inc). So:~~
; ~~  - the <string-space> argument is accepted and evaluated, then ignored —~~
; ~~    there is no heap to size yet; and~~
;   - the <memory-top> argument is recorded in the documented HIMEM sysvar
;     ($FC4A), CLEAR's real home for the ceiling, so it is honoured as far as
;     the current model allows.
;     🔴 THE SENTENCE THAT USED TO FOLLOW HERE IS FALSE AND IS INVERTED, NOT
;     DELETED (D-CLRFIX, 2026-08-23). It said: "No allocator consults HIMEM yet,
;     so this is record-only today; a future string heap / variable mover would
;     read it." HIMEM IS CONSULTED, AND BY CLEAR ITSELF: basic/str-engine.asm
;     heap_reset -- called from clear_vars, which clr_done calls two lines below
;     -- computes FRETOP := min(HIMEM,TXTMAX), and the string pool's floor is
;     derived sub-side from the same figure. MEASURED, not argued: row q.commak
;     (`CLEAR ,200:A=1`) answered `Out of memory`, because writing 200 into
;     HIMEM and then wiping the variables leaves no heap for the very next
;     assignment. A comment saying a store is inert is the kind that stops
;     anyone auditing the store.
; Each argument still passes through `eval`, so a genuinely malformed expression
; is not silently swallowed, and any trailing garbage after the statement falls
; through to `stmt_error` via the normal `exec_stmt` dispatch.
;
; Clean-room: original code. CLEAR *semantics* (string space + memory ceiling)
; from the public MSX-BASIC language reference; the CLEAR token ($92) is from the
; MSX2 Technical Handbook Table 2.20 and HIMEM ($FC4A) from the C-BIOS system
; variables (see sysvars.inc / PROVENANCE.md). No disassembly.
;
; Entry: ex_clear, HL -> the CLEAR token. On success continues the statement
; loop (`jp exec_stmt`), so `CLEAR …:SCREEN n:BLOAD …` chains on one line.

; The bare/argument parse is shared, but the exit differs by build. In the
; repack build CLEAR resets ALL variables (VARTAB / DEFtbl / strings), like NEW
; — MS-BASIC semantics; the argument expressions are evaluated first (they may
; still read variables), then everything is wiped.
ex_clear:
                call    stmt_bare_end       ; D-BAREEND: Z iff the statement ends here
                jr      z,clr_done
                ; 🔴 D-CLRFIX (docs/spec-basic-clrfix.md). THE TWO LINES THAT USED
                ; TO STAND HERE ARE DELETED, AND THIS IS A CARVE, NOT A COST:
                ;
                ;     cp   ','               ; "CLEAR ,himem" -- string-space omitted
                ;     jr   z,clr_himem
                ;
                ; `CLEAR ,200` and `CLEAR ,&HD000` are **Syntax error on the
                ; VG-8020 AND the CF-3300** (rows q.comma / z.hd000) and completed
                ; SILENTLY here, having written HIMEM on the way (h.comma:
                ; `->200`). The form is not MSX BASIC. Without the special case a
                ; leading comma reaches eval_int16_checked, ev_f_empty sets the
                ; deferred FPERR=4, and that routine's OWN check_expr_errors
                ; raises it as ERR 2 at ex_clear's depth -- before POOLSIZE is
                ; stored and before clear_vars can eat the ON ERROR trap. The
                ; error the references give, for free, out of machinery already
                ; present. -4 B.
                ; ⚠️ THE ROWS IN docs/clearpool-vg8020-characterization.md §2.4 /
                ; §2.8 THAT USE THIS FORM ARE VACUOUS AND ARE ANNOTATED THERE, NOT
                ; DELETED: `CLEAR 500 : CLEAR ,&HD000` reads 500 on the reference
                ; because the second statement NEVER RAN (z.seq: `UNTRAPPED Syntax
                ; error in 30` on both references -- untrapped because the first
                ; CLEAR had already killed the handler, D-CLRTRAP §3.1).
                ; 🔴 D-CLEARFIT (2026-09-27): THE OLD POOL SIZE RIDES THE STACK UNTIL
                ; THE NEW ONE FITS. `CLEAR 30000` stored POOLSIZE with NO fit check:
                ; the sub-side pool floor fell below the program text, and zerobas
                ; HUNG (no prompt) where both references say `Out of memory`;
                ; `CLEAR 25000` -- ACCEPTED on the VG-8020, which has ~4.7 KB more
                ; BASIC RAM -- corrupted the screen instead (found by the T6
                ; enumeration, scratchpad/t6enum_b6.out). A rejected CLEAR must also
                ; leave the OLD size: the himem arm's own ERR 7 used to leave the
                ; new one stored behind it. Pushed in BOTH builds, so clr_h_store's
                ; pop balances whatever CLEARPOOL says.
                ; 🔴 D-REREAD batch 8: THE PARAGRAPH ABOVE IS HOW IT WORKED, NOT HOW
                ; IT WORKS. The OLD size no longer rides the stack: POOLSIZE is not
                ; written at all until CLEAR is ACCEPTED, so a rejected CLEAR leaves
                ; it untouched with nothing to restore. The NEW size rides the stack
                ; instead ([new], pushed below in BOTH builds) and clr_floor reads it
                ; from there. -42 B.
    IF CLEARPOOL
                ; --- D-CLP: the argument is RECORDED, and checked first ---------
                ; It used to be evaluated and thrown away, so `CLEAR -1`,
                ; `CLEAR 32768` and `CLEAR "200"` were all silently accepted where
                ; the reference raises (characterization §2.7). The rule is the
                ; two-stage int16 one every other numeric argument already uses --
                ; Overflow beyond int16 (raised by get_int16_checked itself),
                ; Illegal function call inside it -- plus a type check. Both
                ; rejects run at ex_clear's OWN depth (exec_stmt `jp`s here), so
                ; neither needs return-address parking.
                ; D-EVALCHK (docs/spec-basic-evalchk.md): the THIRD verbatim copy
                ; of `call eval` / inline TMISMATCH test / checked coercion, now
                ; one 3-byte call. 13 B -> 3 B, and -- as at ex_width -- the
                ; inline shape ran the check AFTER the coercion, so
                ; `CLEAR 70000+0*(1/0)` answered Overflow where both references
                ; answer Division by zero. `CLEAR "200"` -> Type mismatch and
                ; the Overflow-past-int16 stage are unchanged.
                ; ⚠️ THE int16 ENTRY POINT, NOT THE BYTE ONE: `CLEAR 500` is
                ; accepted on both references (probe row cl-500), so narrowing
                ; this to eval_byte_checked would be a regression -- which is
                ; exactly what knife K-EV3 cuts.
                call    eval_int16_checked  ; DE = int16, or aborts
                bit     7,d                 ; the sign bit, tested in place: 2 B
                jp      nz,gb_illegal       ; against `ld a,d`/`rla`/`jr c` + a
                                            ; local `jp` (7 B). Negative -> ERR 5.
    ELSE
                call    eval                ; <string-space>, evaluated and ignored
                ld      de,(POOLSIZE)       ; ...so the "new" size is the current one
    ENDIF
                push    de                  ; [new] -- D-DEFERRSTUDY: NOT stored until
                                            ; CLEAR is accepted, so a fault RAISED in the
                                            ; memory-top argument, the range check or the
                                            ; fit check leaves POOLSIZE as it was (the
                                            ; pool floor is derived sub-side)
                call    skip_comma          ; a second (memory-top) arg?
                jr      z,clr_himem         ; yes -> the memory-top arm
                ; D-CLEARFIT: NO second argument -- the ceiling stays where it is, and
                ; the new string space must fit UNDER it by the same rule the
                ; memory-top arm applies (floor = PRGEND + POOLSIZE + margin); the
                ; ERR 7 and the (unchanged) HIMEM store are all its.
                ld      de,(HIMEM)          ; "value" = the CURRENT ceiling
                jr      clr_chk             ; (in range: only CLEAR, boot and the disk
                                            ; kernel store HIMEM, all inside the window)
clr_himem:
                ; ⚠️ Since D-CLEARFIT reached by `jr z,clr_himem` just above (the
                ; comma); D-CLRFIX had deleted the leading-comma arm's jump here.
                rst    $10                ; past the comma
                ; 🔴 D-CLRFIX: `call eval` STOOD HERE WITH NO CHECK OF ANY KIND,
                ; and the slot deferred EVERY fault code -- 24 (`CLEAR 200,`),
                ; 11 (`,1/0`), 13 (`,"x"`) -- storing DE anyway, falling into
                ; clr_done -> clear_vars, and aborting into a machine whose ON
                ; ERROR trap the wipe had just eaten. All three are trapped on
                ; both references, and all three WROTE here (h.trail / h.div /
                ; h.str, HIMEM `->0`). It also had NO int16 coercion, so
                ; `CLEAR 200,70000` completed where both references answer
                ; ERR 6 (q.ovf) after truncating 70000 to 4464.
                ; 🔴 D-HIMDOM (docs/spec-basic-himdom.md): THIS WAS
                ; `call eval_int16_checked` FOR ONE HOUR AND IT WAS THE WRONG
                ; LEAF. That routine's `get_int16_checked` stage raises ERR 6 for
                ; |x| > 32767, and D-CLRFIX justified it with `CLEAR 200,70000`
                ; -> ERR 6 on both references. **70000 is rejected under BOTH
                ; candidate rules**, so the row could not separate a SIGNED int16
                ; from the MSX ADDRESS domain -- and `&HD000` passed only because
                ; MSX BASIC reads a hex literal >= &H8000 as NEGATIVE (-12288),
                ; so |x| <= 32767 by accident. A DECIMAL in [32768, 65535] is the
                ; discriminator and no row had one:
                ;
                ;   CLEAR 200,50000   both references: ACCEPTED, HIMEM = 50000
                ;   CLEAR 200,40000   both references: ACCEPTED, HIMEM = 40000
                ;
                ; Rows d.50000 / d.40000. The coercion is the ADDRESS domain,
                ; -32768..65535, which is exactly what basic/poke.asm's argument
                ; parse already uses. `&HFFFF` and `-1` answer identically on
                ; both references, so the rule is the VALUE and not the syntax.
                ; ⚠️ eval_addr DEFERS (it sets FPERR and returns -- do_poke tests
                ; it by hand for the same reason), so check_expr_errors is a
                ; SEPARATE call here. It preserves DE and raises before the store
                ; and before clr_done falls into clear_vars, which is the whole
                ; point of D-CLRFIX and is unchanged.
                ; 🔴 D-HIMRANGE (docs/spec-basic-himrange.md): THE *RANGE* CHECK
                ; D-HIMDOM filed, now implemented. Measured on the VG-8020 AND
                ; the CF-3300 (both agree on every row, scratchpad/himdom_probe.py):
                ;   value >= 65536         -> ERR 6 (eval_addr sets FPERR=1 below)
                ;   value >  $F380 (62336) -> ERR 5 (above the top of RAM)
                ;   value <  $8000         -> ERR 5 (below RAM, in ROM)
                ;   $8000 <= value < floor -> ERR 7 (no room for prog + strings)
                ;   floor <= value <= $F380-> accepted, HIMEM moves
                ; floor = PRGEND + POOLSIZE + CLR_HIMEM_MARGIN -- it tracks the
                ; program TEXT (PRGEND) and the requested string space (the NEW
                ; size, read off the stack since D-REREAD batch 8 -- it was POOLSIZE,
                ; stored by the string-space arm above), as the
                ; reference does; variables do NOT count because CLEAR wipes them
                ; (rows p.dim*).
                ; ⚠️ THE UPPER EDGE IS A CONSTANT $F380 ON BOTH MACHINES despite
                ; boot HIMEMs of 62336 (VG) vs 56951 (CF): raising the ceiling
                ; back up works (row t.4to6), so the check reads a FIXED top, not
                ; live HIMEM -- which REFUTES D-HIMDOM §5's machine-specific guess
                ; and is why zerobas needs no boot-time HIMEM init.
                ; 🔴 NOT the pool arm's `bit 7,d` sign test: &H9000 has bit 15 set
                ; exactly as -1 does yet is ACCEPTED on all three -- the domain is
                ; a RANGE, not a sign (docs/spec-basic-clrfix.md STILL OPEN note).
                call    eval_addr           ; DE = -32768..65535, FPERR=1 past it
                call    fperr_test          ; D-FPCARVE: -1 B
                jr      nz,clr_h_raise      ; >=65536 overflow already pending -> ERR 6;
                                            ; skip the range check (DE is 0 here anyway)
                                            ; and HL is still the statement cursor.
clr_chk:                                    ; both arms: [new] stacked, HL = cursor
                push    hl                  ; guard the cursor across the arithmetic
                                            ; D-CLEAR3ARG (2026-10-24): the statement must
                dec     hl                  ; END here before the value is range-checked or
                call    stmt_bare_end       ; acted on. VG-8020: `CLEAR 1,2,3` / `CLEAR 1,2 X`
                ld      a,4                 ; are ERR 2, not 5; `CLEAR 200,&H8100,3` is 2,
                jr      nz,clr_h_set        ; not 7; an OVERFLOW still wins (the jr above,
                                            ; `CLEAR 200,70000,3` = 6). zerobas range-checked
                                            ; first, and a VALID `CLEAR 200,&HF000,3` acted
                                            ; -- wiping ON ERROR -- before the junk raised,
                                            ; untrapped (scratchpad/clear3_run.out). FPERR 4
                                            ; through clr_h_set leaves POOLSIZE untouched.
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
                jr      c,clr_oom           ; 🔴 D-CLEARWRAP: the floor is past 65535 --
                ld      bc,CLR_HIMEM_MARGIN ; no ceiling fits. Without these two carry
                add     hl,bc               ; tests `CLEAR 32100`..`CLEAR 32767` wrapped
                jr      c,clr_oom           ; to a small floor, were ACCEPTED, and hung
                                            ; (both references: ERR 7;
                                            ; scratchpad/clearwrap_run.out)
                scf
                sbc     hl,de               ; floor - value - 1: CF iff value >= floor
                jr      c,clr_h_ok          ; value >= floor -> accepted
clr_oom:
                ld      a,6                 ; value < floor -> ERR 7 Out of memory
                jr      clr_h_set           ; (fperr_to_err[6] = 7)
clr_h_ill:
                ld      a,3                 ; ERR 5 Illegal function call
clr_h_set:                                  ; (fperr_to_err[3] = 5)
                call    penderr_set         ; preserves DE and the pushed cursor
clr_h_ok:
                pop     hl                  ; restore the statement cursor
clr_h_raise:                                ; [new] still stacked -- a raise re-bases SP
                call    check_expr_errors   ; raise BEFORE any store and the wipe
                ; 🔴 D-CLEARCLOSE (2026-10-06): AN ACCEPTED CLEAR CLOSES EVERY FILE,
                ; as on the CF-3300 (scratchpad/clearopen_probe.py: after `CLEAR
                ; 500`, `CLEAR 200,&HE000` or a bare `CLEAR`, `PRINT#1` is 59 and
                ; the file holds what was written plus its Ctrl-Z); a REJECTED one
                ; (ERR 5 / 7, raised just above) leaves them open, there and here.
                ; The channels close under the OLD pool size and ceiling: each
                ; channel's 265 B block is located from both (sub/strheap.asm
                ; sh_chan_addr) -- and both cells still hold the old values here,
                ; since nothing has stored the new ones yet.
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
                ; 🔴 CLEAR MOVES THE POOL'S FRONTIER, AND SINCE D-SPMERGE THE MACHINE
                ; STACK IS BASED ON IT (docs/spec-basic-spmerge.md §9). A bigger string
                ; pool drops `strheap_varceil()`, so after the wipe the stack is left
                ; sitting ABOVE the new frontier -- inside the pool CLEAR just enlarged
                ; -- and the next string allocation writes straight over it.
                ; MEASURED, on `CLEAR 4000:FORI=1TO5:A$=STRING$(250,65):NEXT`: before
                ; CLEAR SP=D902/CSP=D906; after it SP=D8FE but CSP=CA2E, a 3.7 KB drop,
                ; with HIMEM at F380 -- so SP sat squarely inside the new pool. One
                ; allocation later SP read 0038. The FOR frame is what made it fatal
                ; rather than merely wrong: NEXT then looped on a corrupted frame, so
                ; the machine HUNG instead of crashing, and six suites reported it as
                ; "no output".
                ; 🎯 `repl:` already re-bases SP at the prompt, which is exactly why
                ; splitting the CLEAR onto its own line hid this for so long.
                ld      hl,(CSP)            ; the frontier BEFORE the wipe
                push    hl
                call    hstke               ; D-HSTKE: CLEAR, once
                call    clear_vars          ; statement cursor across the wipe
                call    vars_reset          ; arrays slice-1 (§9.6) + slice-4b (§3b):
                                            ; CLEAR wipes any live scalars/arrays too;
                                            ; PRGEND is already valid here (a program
                                            ; may already exist)
                pop     hl                  ; the OLD frontier
                ld      de,(CSP)            ; the NEW one
                or      a
                sbc     hl,de               ; HL = how far the frontier FELL
                jr      c,clr_nomove        ; it ROSE (a smaller pool): the stack is
                                            ; still below it, so nothing to do -- and a
                                            ; negative delta would wrap ctl_reloc
                ex      de,hl               ; DE = the delta, HL = the new frontier --
                call    ctl_reloc           ; exactly ctl_reloc's contract, so the block
                                            ; move, SP and SAVSTK all come for free
clr_nomove:
                jp      pop_exec            ; HL = cursor; run the next statement

clr_files:                                  ; close every file, HL kept
                push    hl
                call    fch_close_all
                pop     hl
                ret
