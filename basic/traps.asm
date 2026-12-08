; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; traps.asm -- the interrupt-trap machinery in main page 1.
; ===========================================================================
; docs/spec-basic-interrupt-traps.md. Interrupt-path code: the per-frame event
; poll (event_poll), reached from C-BIOS's $0038 timer ISR through the H.TIMI
; ($FD9F) hook, and htimi_service, which the hook's guard (htimi_guard,
; basic/subromcall.asm) enters; and trap_init (cold-boot / RUN reset of the
; ZTRAP table). The rest is the table and dispatch side, which runs in the EI run
; loop and touches only RAM: ztrap_entry and set_state (the ZTRAP table and its
; ON / OFF / STOP states), es_trap, ct_find, check_traps (fire the
; highest-priority armed and pending trap) and trap_return_check (the RETURN
; re-enable). check_traps is called only when the resident TRAPPEND byte, which
; event_poll raises, is non-zero, so the per-statement cost is one RAM load.
; trap_pend / trap_pend_late set that byte. The file also holds tgt_store_ref
; and its neighbours (the string target stores).
;
; Interrupt discipline (as play_service, playsvc.asm): event_poll is entered DI
; (it is the ISR), stays DI, and is register-transparent: it saves every register
; it touches. GTTRIG is documented "Registers: All", so that set is
; AF/BC/DE/HL/IX/IY. It never reads JIFFY and never touches the BIOS key buffer.
; It runs before the PLAY drain each frame, so it must leave every register
; exactly as found.
;
; Event sources polled here: STRIG 0..4, via the published page-0 BIOS GTTRIG (a
; plain call, never CALSLT -- no CALSLT in the VBLANK path), and INTERVAL, a pure
; frame down-counter with no I/O. STOP is not polled: it rides the run loop's
; BREAKX detection (spec-traps-t1-stop-reslice.md §6). KEY is a C-BIOS
; keyboard-scan hook in `basic/keytrap.asm`, and SPRITE is sampled in
; `basic/sprtrap-body.inc` from `basic/subromcall.asm` ahead of the slot test.
;
; INTERVAL is an MSX1 statement (it works on the VG-8020); it is not a keyword
; but a reserved-word compound INT+"ER"+VAL (docs/spec-basic-interrupt-traps.md
; §0).
;
; CLEAN-ROOM: own-design table + poll (docs §3, quarantined in PROVENANCE.md).
; The trap MODEL (types, ON/OFF/STOP tri-state + auto-suspend, RETURN re-enable)
; is the published MSX Technical Handbook contract; the RAM layout and the
; TRAPPEND/service-stack mechanism are own-design. No ROM bytes lifted.


; htimi_service: the H.TIMI seam target (installed by play_install, playsvc.asm):
; the traps poll. The music is the BIOS interrupt's own (isr_music,
; basic/subromcall.asm), so it plays whether or not BASIC set this hook up.
htimi_service:
                jp      event_poll

; event_poll: one frame of trap event detection. Called from htimi_service every
; VBLANK, DI, register-transparent. Fast-out when no trap is ON (the common case).
; For each armed event source, set the entry's PENDING bit + raise TRAPPEND so the
; run-loop dispatcher wakes.
; --- trap_pend: raise TRAPPEND ---------------------------------------------
; Flag-transparent (neither `ld` nor `ret` writes F); A is left holding 1.
; Two callers are inside event_poll, the H.TIMI ISR path, which must be register
; transparent: this touches only A, which event_poll's entry `push af` has saved.
trap_pend:
                ld      a,1
tpd_set:
                ld      (TRAPPEND),a
                ret
; trap_pend_late: TRAPPEND := 2, one statement of grace. On the VG-8020 an event
; held back by `INTERVAL STOP` fires after the statement that FOLLOWS
; `INTERVAL ON`: `INTERVAL ON:C=C+1:C=C+1` -> the handler sees C=1;
; `INTERVAL ON:GOTO 50` / `:REM` -> 0, that statement being the one. es_trap
; counts it down.
; Evidence: scratchpad/traplatchwhen_run.out.
trap_pend_late:
                ld      a,2
                jr      tpd_set

; --- tgt_store_ref: a READ string, by reference ----------------------------
; The string target stores (basic/vars.asm's) live here.
; in:  BC = key (scalar targets only), DE = the item's first byte IN THE PROGRAM
;      TEXT, STRSCR[0] = its length, (TGT_ADDR).
; The descriptor [len][ptr] is written straight into the target: no heap body.
; A READ string is charged nothing, as on the VG-8020 (9 x 40-char DATA rows READ
; into A$() leave FRE("") at 200). The heap's GC leaves a descriptor that points
; outside [FRETOP,C) alone; MID$ copies such a body out before writing
; (sub/strheap.asm sh_mid_store); an edit, NEW or LOAD clears the variables, so
; none can dangle.
; Evidence: probes/basic/basic_probe_readref.py.
tgt_store_ref:
                ld      hl,RVDESC
                ld      a,(STRSCR)
                ld      (hl),a
                inc     hl
                or      a
                jr      nz,tsr_ptr
                ld      d,a
                ld      e,a                 ; length 0 -> ptr 0, the heap's convention
tsr_ptr:
                ld      (hl),e
                inc     hl
                ld      (hl),d
tgt_store_desc:                             ; RVDESC already filled
                ld      de,(TGT_ADDR)
                ld      a,d
                or      e
                jr      nz,tsr_put          ; an array element: DE = its descriptor
                ; The scalar's slot through var_alloc_or_find (type 1, the `$`
                ; unifier). Its contract is CF + HL = the entry / NC on OOM with
                ; FPERR set; no caller of tgt_store_desc / _ref reads the flags
                ; (FPERR is the signal).
                ld      a,1
                call    var_alloc_or_find
                ret     nc
                ld      de,3
                add     hl,de
                ex      de,hl               ; DE -> the scalar's descriptor
tsr_put:
                ld      hl,RVDESC
                ld      bc,3
                ldir
                ret

; es_trap: exec_stmt's statement-boundary trap test.
;   IN:  TRAPPEND != 0, HL = the statement about to run (spaces not yet skipped;
;        exec_stmt skips them next anyway, so HL may come back past them).
;   OUT: returns -- nothing fired (BC, DE kept: a handler's entry contract; A, F
;        free: exec_stmt reloads A); or does NOT return: a trap fired, its GOSUB
;        frame resumes at HL, and exec leaves as a GOTO to the handler line
;        (GOTOTGT / GOTOFLAG, which rp_run hands to rp_goto) -- the run loop's
;        own `call exec` return is the word under es_trap's.
;   An end of line is not a statement: the next line's first statement comes back
;   here. A `:` is a boundary: exec_stmt does not re-run this test past it, so a
;   trap fires AT the `:` -- its GOSUB frame resumes there, and the `:` then
;   dispatches the same statement. Direct mode never dispatches.
es_trap:
                call    skipsp_test         ; A = the first non-space, Z = end of line
                ret     z
                ld      a,(TRAPPEND)
                cp      2                   ; only 2 is trap_pend_late's countdown: the
                jr      nz,est_go           ; sprite source writes $20 (sprtrap-body.inc),
                dec     a                   ; which would read as one more deferral
                jr      tpd_set             ; every frame
est_go:
                ld      a,(DIRECTF)
                or      a
                ret     nz
                push    bc
                push    de
                push    hl
                call    check_traps         ; CF=1 -> fired, CURLINE = the handler
                jr      c,est_fired
                pop     hl
                pop     de
                pop     bc
                ret
est_fired:
                ld      hl,(CURLINE)
                ld      (GOTOTGT),hl
                ld      a,1
                ld      (GOTOFLAG),a
                ld      hl,8                ; hl de bc and es_trap's return are
                add     hl,sp               ; dropped; the word under them is rp_run's
                ld      sp,hl               ; `call exec` return (exec_stmt runs at
                ret                         ; handler depth)

event_poll:
                push    af                  ; register-transparent on ALL paths (the
                                            ; H.TIMI contract): the fast-out must not
                                            ; leak the TRAPENA test into A/flags.
                ld      a,(TRAPENA)
                or      a
                jr      nz,ep_live
                ; TRAPENA counts only ON traps, and check_traps decrements it on
                ; fire, so with a single armed trap it is 0 while that trap's
                ; handler runs. A press inside the handler must latch and fire
                ; after RETURN, so a live service stack keeps the poll running too.
                ld      a,(TRAPSVC)
                or      a
    IF TRAPS_T5
                jr      nz,ep_live
                ; ...and a third term: with INTERVAL the sole trap and STOPped,
                ; TRAPENA and TRAPSVC are both 0, yet the counter must keep ticking
                ; while suspended (docs/spec-traps-t5-interval.md §1.4, measured
                ; against the reference).
                ;
                ; A-only on purpose: `ld hl,(ZINTVAL)` would clobber HL ahead of
                ; ep_live's `push hl`, on the fast-out path too, which restores
                ; only AF. A is already saved by the entry `push af`.
                ld      a,(ZINTVAL)         ; armed at all? (0 = disarmed; ON INTERVAL=0
                or      a                   ; is ERR 5, so an armed ZINTVAL is never 0)
                jr      nz,ep_live
                ld      a,(ZINTVAL+1)
                or      a
    ENDIF
                jp      z,ep_out            ; nothing ON, nothing servicing, no INTERVAL
ep_live:
                push    hl
                push    de
                ; --- STOP's edge shadow, released on a schedule ----------------
                ; docs/spec-traps-t1-stop-reslice.md. While the STOP entry is ON
                ; and Ctrl-STOP is held, the VG-8020 re-fires the handler on the
                ; keyboard auto-repeat schedule: once per press, then again after
                ; ~41 frames held and every ~3 frames after. The shadow release
                ; reproduces it: STOPHOLD counts the frames Ctrl-STOP is down
                ; (read off the NEWKEY snapshot the BIOS interrupt keeps -- row 7
                ; bit 4 STOP, row 6 bit 1 CTRL, 0 = down); at STOPREP_FIRST it
                ; releases the shadow and drops back by 3, so the next release is
                ; 3 frames on. The count only starts once the interrupt's key scan
                ; has put the press in NEWKEY, hence a constant below the 41
                ; seen from outside.
                ;
                ; The release only clears a level observation; it never aborts a
                ; running handler (rp_break latches, it never breaks while the
                ; entry is sampled).
                ;
                ; Exactly ON only, not SERVICING: a handler running, then
                ; `STOP OFF` with the key still down must leave bit 6 set, so
                ; basic/program.asm rp_real_break sees the press was consumed
                ; (the reference answers `< 1 >`). `cp ZTS_ON` excludes
                ; SERVICING (3) and both unsampled states. The counter keeps
                ; the rhythm regardless.
                ; Evidence: scratchpad/stoprelatch_probe.py, scratchpad/stoptap_probe.py.
                ld      a,(NEWKEY+7)
                and     $10                 ; STOP
                ld      d,a
                ld      a,(NEWKEY+6)
                and     $02                 ; CTRL
                or      d                   ; Z = Ctrl-STOP is down
                ld      a,(STOPHOLD)
                jr      nz,ep_sh_up
                inc     a
                cp      STOPREP_FIRST       ; first re-fire after ~41 frames held
                jr      c,ep_sh_keep
                ld      hl,ZTRAP+ZTI_STOP*ZTRAP_ENTSZ
                ld      a,(hl)
                and     ZTS_STATE_MASK
                cp      ZTS_ON              ; exactly ON: not SERVICING, not OFF
                jr      nz,ep_sh_rep
                res     6,(hl)              ; ZTS_SHADOW: next boundary is a fresh edge
ep_sh_rep:
                ld      a,STOPREP_FIRST-3   ; ...and again every 3 frames
                jr      ep_sh_keep
ep_sh_up:
                xor     a                   ; key up: the next press starts over
ep_sh_keep:
                ld      (STOPHOLD),a
ep_stop_held:
    IF TRAPS_T5
                ; --- INTERVAL (entry 0): the per-frame down-counter -------------
                ; docs/spec-traps-t5-interval.md §2.1. The counter ticks whenever
                ; armed, including while the trap is STOPped and while its handler
                ; runs (the period is counted from the fire, not from RETURN);
                ; PENDING is latched unless the state is OFF. ZTS_OFF is 0, so the
                ; latch guard is one `and`.
                ;
                ; Latching without firing while STOPped makes STOP remember exactly
                ; one elapsed period while OFF forgets. There is no edge shadow:
                ; the event is generated, not sampled.
                ld      hl,(ZINTVAL)
                ld      a,h
                or      l
                jr      z,ep_ivl_done       ; not armed -> nothing to tick
                ld      hl,(ZINTCNT)
                dec     hl
                ld      (ZINTCNT),hl
                ld      a,h
                or      l
                jr      nz,ep_ivl_done      ; period not elapsed yet
                ld      hl,(ZINTVAL)        ; reload at the fire (not at RETURN)
                ld      (ZINTCNT),hl
                ld      hl,ZTRAP+ZTI_INTERVAL*ZTRAP_ENTSZ  ; the INTERVAL state byte
                bit     6,(hl)              ; running (ON since the last OFF)? Not ->
                jr      z,ep_ivl_done       ; elapse silently, do not latch
                set     2,(hl)              ; PENDING (ZTS_PENDING)
                call    trap_pend   ; wake the run-loop dispatcher
ep_ivl_done:
    ENDIF
                ; --- STRIG 0..4 (entries ZTI_STRIG0..+4): joystick trigger edges ---
                ; docs/spec-traps-t2-strig.md §4. A trigger is sampled while its entry
                ; is ON or SERVICING, not while OFF or STOP. Both sampled states have
                ; bit 0 set (ON=01, SERVICING=11) and neither unsampled one does
                ; (OFF=00, STOP=10), so the whole test is one `bit 0`.
                ; A press while the handler runs is latched (VG-8020-measured, §1.1
                ; case I): it cannot fire then (state != ON), but trap_return_check
                ; re-raises TRAPPEND when RETURN restores ON, so it fires exactly
                ; once afterwards. A press during OFF/STOP is forgotten (§1.2, G/H);
                ; one predating an ENABLE is handled by the arming statement seeding
                ; the shadow.
                ; GTTRIG is a published page-0 BIOS entry: a plain `call`, not a
                ; CALSLT. It is documented "Registers: All", so BC/IX/IY join the
                ; saved set (AF/DE/HL are already guarded above).
                push    bc
                push    ix
                push    iy
                ld      hl,ZTRAP+ZTI_STRIG0*ZTRAP_ENTSZ
                ld      e,0                 ; E = trigger number 0..4
ep_strig_lp:
                bit     0,(hl)              ; state bit 0 = ON or SERVICING (see above)
                jr      z,ep_strig_next     ; OFF / STOP -> not sampled at all
                push    hl
                push    de
                ld      a,e                 ; A = trigger number for GTTRIG
                call    GTTRIG              ; A = $00 released / $FF pressed
                pop     de
                pop     hl
                or      a
                jr      nz,ep_strig_down
                res     6,(hl)              ; released -> the shadow follows the level
                jr      ep_strig_next       ; down, so the NEXT press is an edge
ep_strig_down:
                bit     6,(hl)
                jr      nz,ep_strig_next    ; still held since last frame -> no edge
                set     6,(hl)              ; 0->1 edge: latch the level...
                set     2,(hl)              ; ...and the entry's PENDING (ZTS_PENDING)
                call    trap_pend   ; wake the run-loop dispatcher
ep_strig_next:
                inc     hl
                inc     hl
                inc     hl                  ; next entry (3 B)
                inc     e
                ld      a,e
                cp      5                   ; STRIG 0..4
                jr      c,ep_strig_lp
                pop     iy
                pop     ix
                pop     bc
                pop     de
                pop     hl
ep_out:
                pop     af
                ret

; trap_init: reset the whole ZTRAP table + all bookkeeping to zero -- every trap
; OFF, no handler, no pending, counters/gates clear. Called at cold boot (before
; any statement runs) and at RUN, so garbage RAM can never look like a phantom
; armed trap. Zeroes ZTRAP..TRAPSVC ($FC4C..$FC87) in one fill. The edge shadow
; is bit 6 of each entry, so the same fill clears it. A second fill clears
; FNKFLG..ONGSBF (TRAPPEND is ONGSBF, $FBD8, just past FNKFLG, 10 B): every KEY(n)
; is OFF after RUN, so FNKFLG must not divert a key. Clobbers A, BC, DE, HL.
trap_init:
                ld      hl,FNKFLG
                ld      bc,TRAPPEND-FNKFLG  ; FNKFLG..ONGSBF (= TRAPPEND), 11 B
                call    ti_fill
                ld      hl,ZTRAP
                ld      bc,TRAPSVC-ZTRAP    ; ZTRAP..TRAPSVC ($FC88 is SUBSLOT_OK)
ti_fill:
                ld      (hl),0
                ld      d,h
                ld      e,l
                inc     de
                ldir
                ret
    IF TRAPPEND != FNKFLG+10
                db      TRAP_INIT_ASSUMES_ONGSBF_RIGHT_AFTER_FNKFLG
    ENDIF

; ===========================================================================
; The dispatch half (docs/spec-traps-t1-stop-reslice.md). Resident page-1, EI run
; loop, RAM-only. Reached from the run-loop TRAPPEND gate (check_traps) and the
; ex_return TRAPSVC gate (trap_return_check). The shared state helper set_state
; also arms STOP ON/OFF/STOP.
; ===========================================================================

; ztrap_entry: HL = &ZTRAP[A] (the state byte of entry index A).
;   IN: A = entry index (0..17).  OUT: HL = ZTRAP + A*ZTRAP_ENTSZ.
;   Clobbers DE. A preserved.
ztrap_entry:
                ld      l,a
                ld      h,0
                ld      e,l
                ld      d,h                 ; DE = A
                add     hl,hl               ; 2A
                add     hl,de               ; 3A   (ZTRAP_ENTSZ = 3)
                ld      de,ZTRAP
                add     hl,de               ; ZTRAP + 3A
                ret

; set_state: set a ZTRAP entry's tri-state, maintaining the TRAPENA (# ON) count.
;   IN: HL -> entry state byte;  A = new state (ZTS_OFF / ZTS_ON / ZTS_STOP).
;   OFF also clears PENDING (a disabled trap forgets its latched event); ON/STOP
;   preserve it. TRAPENA += 1 on (old!=ON -> new==ON), -= 1 on (old==ON -> new!=ON).
;   Clobbers A, B, C. Preserves HL, DE.
set_state:
                ld      c,a                 ; C = new state
                ld      a,(hl)
                ld      b,a                 ; B = old byte (holds PENDING)
                and     ZTS_STATE_MASK      ; A = old state
                cp      ZTS_ON
                jr      z,ss_wason
                ; old != ON: inc TRAPENA only if new == ON
                ld      a,c
                cp      ZTS_ON
                jr      nz,ss_write
                ld      a,(TRAPENA)         ; not `ld hl,TRAPENA / inc (hl)`: HL must
                inc     a                   ; survive, it is the entry byte ss_write
                ld      (TRAPENA),a         ; stores to.
                jr      ss_write
ss_wason:
                ; old == ON: dec TRAPENA unless new is still ON
                ld      a,c
                cp      ZTS_ON
                jr      z,ss_write
                ld      a,(TRAPENA)         ; not `ld hl,TRAPENA / dec (hl)`: as above
                dec     a
                ld      (TRAPENA),a
ss_write:
                ld      a,c
                or      a                   ; new == OFF?
                jr      z,ss_off
                ld      a,b
                and     ZTS_PENDING+ZTS_SHADOW  ; keep the latched PENDING bit AND the
                                            ; device edge shadow: `STRIG(n) ON` on an
                                            ; already-ON trap takes this path and does
                                            ; not re-seed, so clearing the shadow would
                                            ; let a trigger held across it fake a 0->1
                                            ; edge on the next frame.
                or      c                   ; | new state
                ld      (hl),a
                ret
ss_off:
                ; OFF keeps the edge shadow: a device held across the state change
                ; must not fake a 0->1 edge afterwards. Case: `ON STOP GOSUB` +
                ; `STOP ON`, handler runs, then `STOP OFF` with the key still down
                ; -- the VG-8020 answers `< 1 >`, because rp_break must re-read the
                ; level against a shadow that is still set. PENDING is still
                ; dropped, which is what OFF is for.
                ; Evidence: scratchpad/ctrlstop_probe.py.
                ld      a,b
                and     ZTS_SHADOW          ; OFF: state 0, PENDING cleared,
                ld      (hl),a              ; the device edge shadow KEPT
                ret

; ct_find: scan ZTRAP for the highest-priority firable entry.
;   OUT: CF=1 -> HL = &entry state byte, C = index, DE = handler link (all set);
;        CF=0 -> none firable.  Firable == state==ON && PENDING && handler!=0.
;   Clobbers A, B, C, DE, HL.
; The scan is descending over the reference's TRPTBL order -- KEY 3 -> 2 -> 1 in one
; frame, as measured (docs/concepts/interrupts-and-traps.md); the other families' relative
; order is unmeasured.
ct_find:
                ld      hl,ZTRAP+(ZTRAP_NENT-1)*ZTRAP_ENTSZ
                ld      bc,ZTRAP_NENT*256+ZTRAP_NENT-1  ; b = count, c = the last index
ctf_lp:
                ld      a,(hl)
                bit     2,a                 ; PENDING (ZTS_PENDING)?
                jr      z,ctf_next
                and     ZTS_STATE_MASK
                cp      ZTS_ON              ; state exactly ON?
                jr      nz,ctf_next
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = handler link
                dec     hl
                dec     hl                  ; HL -> state byte
                ld      a,d
                or      e
                scf
                ret     nz                  ; handler != 0 -> found
ctf_next:
                dec     hl
                dec     hl
                dec     hl                  ; the entry before (3 B)
                dec     c
                djnz    ctf_lp
                or      a                   ; CF = 0, none firable
                ret

; check_traps: fire the highest-priority armed+pending trap, if any.
;   IN:  HL = the statement pointer about to run (the RETURN resume point).
;   OUT: CF=1 -> fired: a GOSUB frame was pushed, the entry is SERVICING, a
;                service record is on the control pool, and CURLINE points at the
;                handler line's LINK (rp_lp then runs it fresh). HL consumed.
;        CF=0 -> nothing fired; HL/CURLINE unchanged, TRAPPEND cleared.
;   Called from rp_trapchk only when TRAPPEND!=0. Clobbers A, BC, DE.
check_traps:
                push    hl                  ; [S] = resume stmt ptr
                call    ct_find
                jr      nc,ct_none
                ; No separate depth guard: the service record comes out of the
                ; control pool, so "too many nested in-service traps" is the same
                ; overflow as any other and ctl_alloc below decides it.
                ; --- fire: HL=&state, C=idx, DE=handler ---
                ld      a,(hl)
                and     ZTS_SHADOW          ; KEEP the device edge shadow (bit 6) --
                or      ZTS_SERVICING       ; dropping it would let a trigger still held
                ld      (hl),a               ; when the handler RETURNs re-fire.
                                            ; PENDING (bit 7) is cleared, state = SERVICING.
                ld      hl,TRAPENA
                dec     (hl)
                pop     hl                  ; HL = resume ptr
                push    de                  ; save handler link across gosub_push
                call    gosub_push          ; push [CURLINE][resume=HL]; BC(idx) kept; CF=full
                jp      c,gosub_stk_over    ; ERR 7; the handler link stays pushed --
                                            ; raise_error re-bases SP (as ex_for's ef_over)
                ; The service record is pushed after the GOSUB frame, so it lands at
                ; a lower address (newer than the frame) and is freed by the one
                ; `CSP := GSP + GOSUB_FRAME` store in ret_frame. It sits
                ; immediately below its own frame, so "is this RETURN the trap's
                ; own?" is the pointer identity TSP + TRAP_FRAME == GSP.
                push    bc                  ; guard the trap index
                ld      hl,TRAP_FRAME
                call    ctl_alloc
                pop     bc
                jp      c,gosub_stk_over    ; pool full -> ERR 7 (one arm, not two)
                ld      de,(TSP)            ; HL = the record's base = CSP (ctl_alloc's out)
                push    hl
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; [0..1] prevTSP -- the record chain
                inc     hl
                ld      (hl),c              ; [2] the trap index
                pop     hl                  ; HL = the base again = the new TSP
                ld      (TSP),hl
                ; FSP moves with it: it is the FOR run's floor, and leaving it at the
                ; GOSUB frame's base would put this 3-byte record inside the run,
                ; where the next NEXT would read it as a FOR frame.
                ld      (FSP),hl
                ld      hl,TRAPSVC
                inc     (hl)
                ; The `and ZTS_SHADOW` above carries the entry's edge shadow into
                ; SERVICING, so the triggering Ctrl-STOP, still held when the handler
                ; is entered, is not a fresh edge and cannot re-latch.
                pop     hl                  ; HL = handler link
                ld      (CURLINE),hl        ; branch: rp_lp runs the handler line fresh
                scf                         ; (leave TRAPPEND set: a 2nd pending trap
                ret                         ;  fires next boundary; ct_none clears it)
ct_none:
                pop     hl                  ; restore resume ptr (unchanged)
                xor     a
                ld      (TRAPPEND),a        ; nothing firable -> drop the gate (CF=0)
                ret

; trap_return_check: on RETURN, re-enable the trap whose service record sits just
; below the current (pre-pop) GOSUB frame. Called from ex_return only when
; TRAPSVC!=0. The top record is at TSP: [prevTSP:2][idx:1]. If its end equals GSP
; this RETURN is the trap frame's own: pop the record, and iff the entry is still
; SERVICING (a handler X OFF/ON/STOP overrides) set it back to ON (+TRAPENA, and
; re-raise TRAPPEND if a fresh PENDING re-latched during the handler). No match ->
; a normal/nested RETURN, leave everything. Clobbers A, BC, DE, HL.
trap_return_check:
                ; The record is read first (TSP is valid: the caller tested
                ; TRAPSVC != 0), and its end is compared with GSP; on a match
                ; GSP-1 is the idx byte.
                ld      hl,(TSP)
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = prevTSP
                inc     hl                  ; (the idx byte)
                inc     hl                  ; HL = TSP + TRAP_FRAME
    IF TRAP_FRAME != 3
                db      TRAP_RETURN_CHECK_WALKS_A_3_BYTE_RECORD
    ENDIF
                ld      bc,(GSP)
                or      a
                sbc     hl,bc
                ret     nz                  ; a normal or nested RETURN -- leave all
                ld      (TSP),de            ; pop the record (its POOL space is
                                            ; reclaimed by ret_frame's single
                                            ; CSP := GSP + GOSUB_FRAME, below it)
                ld      hl,TRAPSVC
                dec     (hl)
                dec     bc                  ; BC = GSP-1 = the record's idx byte
                ld      a,(bc)
                call    ztrap_entry         ; HL = &ZTRAP[idx]
                ld      a,(hl)
                cpl                         ; state bits 11 (SERVICING) -> 00
                and     ZTS_STATE_MASK
                ret     nz                  ; handler changed the state -> leave it
                res     1,(hl)              ; SERVICING (3) -> ON (1); PENDING kept
    IF ZTS_SERVICING != 3 || ZTS_ON != 1
                db      TRAP_RETURN_CHECK_NEEDS_SERVICING_3_ON_1
    ENDIF
                ld      a,(hl)              ; PENDING, read before HL moves
                ld      hl,TRAPENA
                inc     (hl)                ; one more trap ON
                and     ZTS_PENDING         ; re-latched in the handler?
                ret     z
                jp      trap_pend           ; yes -> fire again at the next boundary
                ; No grace after RETURN, as on the VG-8020: a handler that outlasts
                ; a frame under ON INTERVAL=1 livelocks both.
                ; Evidence: scratchpad/trapstmt_slow.out.
