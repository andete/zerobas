; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; traps.asm -- the interrupt-trap machinery in main page 1.
; ===========================================================================
; docs/spec-basic-interrupt-traps.md. The interrupt-path code: the per-frame event
; poll (event_poll), reached from C-BIOS's $0038 timer ISR through the H.TIMI
; ($FD9F) hook, and htimi_service, which the hook's guard (htimi_guard,
; basic/subromcall.asm) enters; and trap_init
; (cold-boot / RUN reset of the ZTRAP table). The rest is the table and dispatch
; side, which runs in the EI run loop and touches only RAM: ztrap_entry and set_state
; (the ZTRAP table and its ON / OFF / STOP states), es_trap, ct_find, check_traps
; (fire the highest-priority armed and pending trap) and trap_return_check (the RETURN
; re-enable). check_traps is called only when the resident TRAPPEND byte, which
; event_poll raises, is non-zero, so the per-statement cost is one RAM load.
; trap_pend / trap_pend_late set that byte. The file also holds tgt_store_ref
; and its neighbours (the string target stores), which were moved here.
;
; INTERRUPT DISCIPLINE (inherited from play_service, playsvc.asm §): event_poll
; is entered DI (it's the ISR), stays DI, and is register-transparent — it saves
; every register it touches, and since T2's GTTRIG call is documented "Registers:
; All", that set is AF/BC/DE/HL/IX/IY (play_service's exact list). It never reads
; JIFFY and never touches the BIOS key buffer. It runs BEFORE the PLAY drain each
; frame, so it must leave every register exactly as found.
;
; Event sources so far: STOP (T1) is NOT polled here — it rides the run loop's
; existing BREAKX detection (spec-traps-t1-stop-reslice.md §6); STRIG 0..4 (T2)
; IS polled, via the published page-0 BIOS GTTRIG (a plain call, never CALSLT —
; the VBLANK ban stands). INTERVAL (T5) is polled here too — a pure frame
; down-counter, no I/O at all.
;
; ⚠️ THIS PARAGRAPH USED TO END "KEY/SPRITE sources arrive with T3/T4; event_poll
; grows one stanza per slice", and BOTH ARRIVED (corrected 2026-09-03,
; D-DEFERSWEEP) — but NOT as event_poll stanzas, which is why the stale line
; survived: KEY (T3) is a C-BIOS keyboard-scan hook in `basic/keytrap.asm`
; because no published ISR seam runs after the scan, and SPRITE (T4) is sampled
; in `basic/sprtrap-body.inc` from `basic/subromcall.asm` ahead of the slot test
; (D-T4-2). §"the shadow" below already named "T2 STRIG, T3 KEY and now T1 STOP"
; — two sections of one file disagreeing on the load-bearing list, which is a
; class this project has been bitten by before.
; [[two-sections-of-one-doc-disagreed]]
;
; ⚠️ This header used to say "INTERVAL's counter stanza is retained but inert on
; MSX1 (INTERVAL is an MSX2 statement — out of charter)". That was RETRACTED on
; 2026-07-26: INTERVAL is MSX1, it works on the VG-8020, and it is simply not a
; keyword — a reserved-word compound INT+"ER"+VAL, which is why a crunch-table
; probe could not see it. "Absent from the keyword table" ≠ "absent from the
; language" (docs/spec-basic-interrupt-traps.md §0).
;
; CLEAN-ROOM: own-design table + poll (docs §3, quarantined in PROVENANCE.md).
; The trap MODEL (types, ON/OFF/STOP tri-state + auto-suspend, RETURN re-enable)
; is the published MSX Technical Handbook contract; the RAM layout and the
; TRAPPEND/service-stack mechanism are own-design. No ROM bytes lifted.


; htimi_service: the H.TIMI seam target (installed by play_install, playsvc.asm):
; the traps poll. Until 2026-11-21 it fell into the PLAY drain too; the music is the
; BIOS interrupt's own now (isr_music, basic/subromcall.asm), so it plays whether or
; not BASIC set this hook up, and whoever owns H.TIMI.
htimi_service:
                jp      event_poll

; event_poll: one frame of trap event detection. Called from htimi_service every
; VBLANK, DI, register-transparent. Fast-out when no trap is ON (the common case).
; For each armed event source, set the entry's PENDING bit + raise TRAPPEND so the
; run-loop dispatcher wakes. T2: STRIG 0..4 (the only polled source on MSX1).
; --- trap_pend: raise TRAPPEND, at five sites ------------------------------
; `ld a,1` + `ld (TRAPPEND),a` stood at five sites, 5 B each -- the three event
; sources, rp_break's STOP latch and ei_set. Flag-transparent (neither `ld` nor
; `ret` writes F), so every site keeps whatever flags it had, and A is left
; holding 1 exactly as before.
; ⚠️ TWO OF THE FIVE ARE INSIDE `event_poll`, i.e. the H.TIMI ISR path, whose
; contract is REGISTER TRANSPARENCY -- satisfied here because the helper touches
; only A, which event_poll's own entry `push af` has already saved.
trap_pend:
                ld      a,1
tpd_set:
                ld      (TRAPPEND),a
                ret
; trap_pend_late: TRAPPEND := 2, one statement of grace (D-TRAPLATCHWHEN,
; 2026-11-05). On the VG-8020 an event held back by `INTERVAL STOP` fires after
; the statement that FOLLOWS `INTERVAL ON`: `INTERVAL ON:C=C+1:C=C+1` -> the
; handler sees C=1; `INTERVAL ON:GOTO 50` / `:REM` -> 0, that statement being
; the one (scratchpad/traplatchwhen_run.out, _run2.out). es_trap counts it down.
trap_pend_late:
                ld      a,2
                jr      tpd_set

; 📍 D-TRAPSTMT (2026-11-05): tgt_store_ref .. tsr_put (basic/vars.asm's string
; target stores) live here, past the $4EF8 pin: they left the span in front of
; the $475A pin so exec_stmt's trap hook fits, and the span behind it is full.
; --- tgt_store_ref: a READ string, BY REFERENCE (D-READREF, 2026-10-07) -----
; in:  BC = key (scalar targets only), DE = the item's first byte IN THE PROGRAM
;      TEXT, STRSCR[0] = its length, (TGT_ADDR).
; The descriptor [len][ptr] is written straight into the target: no heap body.
; Both references charge a READ string nothing -- 9 x 40-char DATA rows READ into
; A$() leave FRE("") at 200 on the VG-8020, and ran out of string space at the
; fifth here (probes/basic/basic_probe_readref.py; Vleermuis, a 1989 type-in,
; died on it). Joost's ruling 2026-09-27: point at the program text. The heap's
; GC already leaves a descriptor that points outside [FRETOP,C) alone; MID$
; copies such a body out before writing (sub/strheap.asm sh_mid_store); an edit,
; NEW or LOAD clears the variables (row `edit`), so none can dangle.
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
tgt_store_desc:                             ; D-LITREF: RVDESC already filled
                ld      de,(TGT_ADDR)
                ld      a,d
                or      e
                jr      nz,tsr_put          ; an array element: DE = its descriptor
                ; D-NGRAM (2026-10-10): the scalar's slot through var_alloc_or_find
                ; (type 1, the `$` unifier) instead of its open-coded twin -- 15 B.
                ; Its contract is CF + HL = the entry / NC on OOM with FPERR set; no
                ; caller of tgt_store_desc / _ref reads the flags (FPERR is the
                ; signal: str-engine's `xor a`, ex_read's check_expr_errors).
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

; es_trap: exec_stmt's statement-boundary trap test (D-TRAPSTMT, 2026-11-05).
;   IN:  TRAPPEND != 0, HL = the statement about to run (spaces not yet skipped;
;        exec_stmt skips them next anyway, so HL may come back past them).
;   OUT: returns -- nothing fired (BC, DE kept: a handler's entry contract; A, F
;        free: exec_stmt reloads A); or does NOT return: a trap fired, its GOSUB
;        frame resumes at HL, and exec leaves as a GOTO to the handler line
;        (GOTOTGT / GOTOFLAG, which rp_run hands to rp_goto) -- the run loop's
;        own `call exec` return is the word under es_trap's.
;   An end of line is not a statement: the next line's first statement comes back
;   here. A `:` IS a boundary since D-SEPONCE (2026-11-14): exec_stmt no longer re-
;   runs this test past it, so a trap fires AT the `:` -- its GOSUB frame resumes
;   there, and the `:` then dispatches the same statement. Direct mode never
;   dispatches (rp_trapchk's rule, moved with it).
es_trap:
                call    skipsp_test         ; A = the first non-space, Z = end of line
                ret     z
                ld      a,(TRAPPEND)
                cp      2                   ; ONLY 2 is trap_pend_late's countdown: the
                jr      nz,est_go           ; sprite source writes $20 (sprtrap-body.inc),
                dec     a                   ; which a `dec` / `jr nz` read as one more
                jr      tpd_set             ; deferral, every frame -- it never fired
est_go:                                     ; (sprite-trap-acceptance, 2026-11-05)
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
                                            ; H.TIMI contract) — the fast-out MUST NOT
                                            ; leak the TRAPENA test into A/flags, or it
                                            ; corrupts the timer ISR that called us.
                ; (The STOPGRACE clear that used to sit here is GONE, spec §12.3. The
                ; STOP entry's edge shadow subsumed it: check_traps preserves ZTS_SHADOW
                ; across a fire, so the still-held triggering key cannot re-latch, which
                ; is what the one-VBLANK grace was approximating. Nothing here samples
                ; Ctrl-STOP — STOP still rides the run loop's BREAKX seam, rp_break.)
                ld      a,(TRAPENA)
                or      a
                jr      nz,ep_live
                ; TRAPENA counts only ON traps, and check_traps DECREMENTS it on fire --
                ; so with a single armed trap it is 0 for the whole time that trap's
                ; handler runs. Gating on it alone would switch the device poll off
                ; exactly during SERVICING, and a press inside the handler (which must
                ; latch and fire after RETURN -- oracle case I) would be dropped. So a
                ; live service stack keeps the poll running too. The gate stays two RAM
                ; loads on the common no-trap path.
                ld      a,(TRAPSVC)
                or      a
    IF TRAPS_T5
                jr      nz,ep_live
                ; ...AND a third term, because TRAPENA counts only ON traps.
                ; MEASURED (docs/spec-traps-t5-interval.md §1.4, P_on_reloads):
                ; with INTERVAL the sole trap and it STOPped, TRAPENA and TRAPSVC
                ; are both 0 -- so without this the poll fast-outs, the counter
                ; FREEZES while suspended, and the case reads 1 fire where the
                ; reference gives 2. D-T5-2, signed off: the suspend semantics are
                ; worth one more test per frame on the common no-trap path.
                ;
                ; ⚠️ A-ONLY, DELIBERATELY. The obvious `ld hl,(ZINTVAL) / ld a,h /
                ; or l` is three bytes shorter and BREAKS THE H.TIMI CONTRACT: this
                ; is ahead of ep_live's `push hl`, so it would clobber HL on both
                ; paths -- including the fast-out, which restores only AF. That is
                ; the exact register-transparency hazard the entry comment above
                ; warns about, one instruction after the warning. A is already
                ; saved by the entry `push af`, so testing the two bytes through it
                ; costs a few T-states and cannot leak.
                ld      a,(ZINTVAL)         ; armed at all? (0 = disarmed; ON INTERVAL=0
                or      a                   ; is ERR 5, so an armed ZINTVAL is never 0)
                jr      nz,ep_live
                ld      a,(ZINTVAL+1)
                or      a
    ENDIF
                jp      z,ep_out            ; nothing ON, nothing servicing, no INTERVAL
                                            ; (`jp`: D-STOPTAP's schedule pushed ep_out
                                            ; out of `jr` reach)
ep_live:
                push    hl
                push    de
                ; --- STOP's edge shadow is RELEASED ONCE PER FRAME -------------
                ; D-STOPRELATCH (2026-09-20, scratchpad/stoprelatch_probe.py;
                ; docs/spec-traps-t1-stop-reslice.md). The reference RE-FIRES a
                ; STOP handler under a held Ctrl-STOP -- 121-122 times in the
                ; same run where this tree fired ONCE -- and the reason this
                ; file used to give for that number was wrong. It was attributed
                ; to `STOP OFF:STOP ON` re-arming ("a transition into ON does not
                ; seed the shadow"); measured, the re-arm is IRRELEVANT. A
                ; handler that only increments and RETURNs re-fires 121 times
                ; too. The rule is: while the entry is ON and the key is down,
                ; the trap fires once per frame. That is the INTFLG model -- the
                ; ISR re-raises the event every VBLANK and the interpreter
                ; consumes it at a statement boundary.
                ;
                ; ⚠️ THIS IS NOT STOPGRACE COMING BACK, AND THE DIFFERENCE IS THE
                ; WHOLE POINT. STOPGRACE was a one-VBLANK window that EXPIRED and
                ; then ABORTED a running handler (spec §12.3). This releases a
                ; LEVEL observation and can abort nothing: rp_break latches, it
                ; never breaks while the entry is sampled.
                ;
                ; 🔴 ON **ONLY**, NOT ON-OR-SERVICING, AND THAT IS LOAD-BEARING.
                ; Clearing during SERVICING would regress D-STOPEDGE
                ; (basic/program.asm rp_real_break): its case is a handler
                ; running, then `STOP OFF` with the key STILL DOWN, where the
                ; reference answers `< 1 >` because the trap already consumed
                ; that press. rp_real_break proves that by finding bit 6 SET. A
                ; per-frame clear during SERVICING would wipe the evidence and
                ; bring `Break in 50` back -- and only racily, between a frame
                ; and the next statement boundary, which is worse than a plain
                ; regression. `cp ZTS_ON` excludes SERVICING (3) and both
                ; unsampled states, so every D-STOPEDGE case is untouched by
                ; construction rather than by luck.
                ; 🔴 D-STOPTAP (2026-09-25, scratchpad/stoptap_probe.py): "once per
                ; frame" was RIGHT ON LONG HOLDS AND WRONG ON A TAP. Swept by hold
                ; length the VG-8020 fires once per press, then re-fires only after
                ; ~41 frames held and every ~3 after (0 1 1 1 1 4 21 for 1..100
                ; frames; the fine sweep pins the 41 and the 3) -- the keyboard
                ; AUTO-REPEAT schedule. zerobas fired once per frame from the first
                ; (1 3 5 10 25 50 100), so a 100 ms tap ran a handler ~5 times.
                ; So the release is SCHEDULED: STOPHOLD counts the frames Ctrl-STOP
                ; is down (read off the NEWKEY snapshot the BIOS interrupt keeps --
                ; row 7 bit 4 STOP, row 6 bit 1 CTRL, 0 = down); at 41 it releases
                ; the shadow and drops to 38, so the next release is 3 frames on.
                ; 🎯 THE CONSTANT IS 39, NOT THE 41 SEEN FROM OUTSIDE: this count only
                ; starts once the interrupt's key scan has put the press in NEWKEY, and
                ; at 41 the fine sweep read zerobas EXACTLY 2 frames late at every step
                ; (44/48/50/54/56/60 against the reference's 42/46/48/52/54/58/60).
                ; Released only when exactly ON, as before -- D-STOPEDGE's SERVICING
                ; cases are untouched; the counter keeps the rhythm regardless.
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
                ; docs/spec-traps-t5-interval.md §2.1. This stanza was written for
                ; INTERVAL as the ORIGINAL slice T1 (7a91fd1), then deleted in
                ; 00a593a as "provably dead" on the strength of the
                ; "INTERVAL is MSX2" finding -- which was RETRACTED (arc spec §0).
                ; It is restored here, and it is NOT the same code: running it
                ; against the VG-8020 falsified BOTH of its state tests.
                ;
                ; ⚠️ CORRECTION 1 -- the original gated on `cp ZTS_ON` and that is
                ; WRONG. The counter must keep ticking while the trap is STOPped
                ; (P_on_reloads: n=300 over ON 200 fr / STOP 200 fr / ON 200 fr
                ; reads 2 fires; tick-only-while-ON predicts 1) AND while its
                ; handler runs (S3: with a 47-frame handler and n=100 the gap is
                ; exactly 100, not 147 -- the period is counted from the FIRE, not
                ; from RETURN). So: tick whenever armed, and latch PENDING unless
                ; the state is OFF. ZTS_OFF is 0, so the latch guard is one `and`.
                ; That is also one comparison CHEAPER than the version it replaces.
                ;
                ; Latching-but-not-firing while STOPped is what makes STOP remember
                ; exactly ONE elapsed period (G2_stop_release: three periods pass
                ; suspended, one fires on re-enable) while OFF forgets (H2: zero) --
                ; the same family answer as T1-T4, reached with no INTERVAL-specific
                ; state. There is no edge shadow: the event is GENERATED, not
                ; sampled, so there is no level to de-bounce.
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
                ld      hl,(ZINTVAL)        ; reload AT THE FIRE (not at RETURN)
                ld      (ZINTCNT),hl
                ld      hl,ZTRAP+ZTI_INTERVAL*ZTRAP_ENTSZ  ; the INTERVAL state byte
                bit     6,(hl)              ; D-TRAPNEVERON: running (ON since the last
                jr      z,ep_ivl_done       ; OFF)? Not -> elapse silently, do not latch
                set     2,(hl)              ; PENDING (ZTS_PENDING)
                call    trap_pend   ; wake the run-loop dispatcher
ep_ivl_done:
    ENDIF
                ; --- STRIG 0..4 (entries ZTI_STRIG0..+4): joystick trigger edges ---
                ; docs/spec-traps-t2-strig.md §4. A trigger is sampled while its entry
                ; is ON *or* SERVICING, and not while it is OFF or STOP. Both sampled
                ; states have bit 0 set (ON=01, SERVICING=11) and neither unsampled one
                ; does (OFF=00, STOP=10), so the whole test is one `bit 0`.
                ; WHY SERVICING COUNTS (VG-8020-measured, §1.1 case I): a press while
                ; the handler runs is LATCHED -- it cannot fire then (state != ON), but
                ; trap_return_check re-raises TRAPPEND when RETURN restores ON, so it
                ; fires exactly once afterwards. Sampling only ON would silently drop it.
                ; Not sampling while OFF/STOP is what makes a press during those windows
                ; forgotten (§1.2, G/H); a press predating an ENABLE is handled instead
                ; by the arming statement seeding the shadow.
                ; GTTRIG is a PUBLISHED page-0 BIOS entry, so this is a plain `call`,
                ; NOT a CALSLT -- the VBLANK CALSLT ban stands. It is documented
                ; "Registers: All", so BC/IX/IY join the saved set (AF/DE/HL are
                ; already guarded above); the H.TIMI contract is total transparency.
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

; trap_init: reset the whole ZTRAP table + all bookkeeping to zero — every trap
; OFF, no handler, no pending, counters/gates clear. Called at cold boot (before
; any statement runs) and at RUN (re-arm), so garbage RAM can never look like a
; phantom armed trap. Zeroes ZTRAP..TRAPSVC ($FC4C..$FC87, in TRPTBL since D-WSZERO) in one fill. The edge
; shadow needs no byte of its own -- it is bit 6 of each entry (T2 STRIG, T3 KEY and
; now T1 STOP), so this same fill clears it. Clobbers A, BC, DE, HL.
; D-KEYTRAPREF (2026-11-22): TRAPPEND is ONGSBF ($FBD8) now, just past FNKFLG ($FBCE, 10 B), so a
; second fill clears both -- every KEY(n) is OFF after RUN, so FNKFLG must not divert a key.
trap_init:
                ld      hl,FNKFLG
                ld      bc,TRAPPEND-FNKFLG  ; FNKFLG..ONGSBF (= TRAPPEND), 11 B
                call    ti_fill
                ld      hl,ZTRAP
                ld      bc,TRAPSVC-ZTRAP    ; ZTRAP..TRAPSVC: $FC88 is SUBSLOT_OK now (D-BOOTCELLS)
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
; THE DISPATCH HALF (slice T1 = STOP; docs/spec-traps-t1-stop-reslice.md).
; Resident page-1, EI run loop, RAM-only. Reached from the run-loop TRAPPEND gate
; (check_traps) and the ex_return TRAPSVC gate (trap_return_check); both are
; affordable resident here (155 B page-1 free after the build_83_name carve,
; D-T-8c). The shared state helper set_state also arms STOP ON/OFF/STOP.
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
                ld      a,(TRAPENA)         ; 🔴 NOT `ld hl,TRAPENA / inc (hl)`
                inc     a                   ; (D-PEEPHOLE): set_state's header
                ld      (TRAPENA),a         ; promises it PRESERVES HL, and HL
                jr      ss_write            ; is the entry byte ss_write stores to.
ss_wason:
                ; old == ON: dec TRAPENA unless new is still ON
                ld      a,c
                cp      ZTS_ON
                jr      z,ss_write
                ld      a,(TRAPENA)         ; 🔴 NOT `ld hl,TRAPENA / dec (hl)`
                dec     a                   ; (D-PEEPHOLE): set_state PRESERVES HL
                ld      (TRAPENA),a         ; -- see the arm above.
ss_write:
                ld      a,c
                or      a                   ; new == OFF?
                jr      z,ss_off
                ld      a,b
                and     ZTS_PENDING+ZTS_SHADOW  ; keep the latched PENDING bit AND the T2
                                            ; device edge shadow. Preserving bit 6 here is
                                            ; load-bearing: `STRIG(n) ON` on an ALREADY-ON
                                            ; trap takes this path and does not re-seed, so
                                            ; clearing the shadow would let a trigger held
                                            ; across it fake a 0->1 edge on the next frame.
                or      c                   ; | new state
                ld      (hl),a
                ret
ss_off:
                ; 🔴 D-STOPEDGE (2026-09-16): OFF KEEPS THE EDGE SHADOW. This wrote
                ; the WHOLE byte -- `ld (hl),ZTS_OFF` -- so turning a trap off also
                ; wiped bit 6, and the arm above says in its own words why that bit
                ; matters: without it a device held ACROSS the state change fakes a
                ; 0->1 edge afterwards. OFF had exactly that hole.
                ; MEASURED (scratchpad/ctrlstop_probe.py, 2 s hold vs the VG-8020):
                ; `ON STOP GOSUB` + `STOP ON`, handler runs, then `STOP OFF` with
                ; the key STILL DOWN -- reference `< 1 >`, this tree `Break in 50`,
                ; because rp_break then re-read the LEVEL against a shadow that
                ; `STOP OFF` had just cleared.
                ; ⚠️ PENDING IS STILL DROPPED, which is what OFF is for; only the
                ; SHADOW survives, and it is a fact about the DEVICE rather than
                ; about the trap's state.
                ld      a,b
                and     ZTS_SHADOW          ; OFF: state 0, PENDING cleared,
                ld      (hl),a              ; the device edge shadow KEPT
                ret

; ct_find: scan ZTRAP for the highest-priority firable entry.
;   OUT: CF=1 -> HL = &entry state byte, C = index, DE = handler link (all set);
;        CF=0 -> none firable.  Firable == state==ON && PENDING && handler!=0.
;   Clobbers A, B, C, DE, HL.
; D-KEYTRAPREF: DESCENDING over the reference's TRPTBL order -- KEY 3 -> 2 -> 1 in one frame,
; as measured (spec-traps-t3-key.md §1.3 V2); the other families' relative order is unmeasured.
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
;                [GSP][idx] service record is on TRAPSTK, and CURLINE points at the
;                handler line's LINK (rp_lp then runs it fresh). HL consumed.
;        CF=0 -> nothing fired; HL/CURLINE unchanged, TRAPPEND cleared.
;   Called from rp_trapchk only when TRAPPEND!=0. Clobbers A, BC, DE.
check_traps:
                push    hl                  ; [S] = resume stmt ptr
                call    ct_find
                jr      nc,ct_none
                ; D-CTLPOOL: the TRAPSTK_MAX depth guard is GONE. The service
                ; record comes out of the control pool now, so "too many nested
                ; in-service traps" is the same condition as every other
                ; overflow -- the pool met the variable area -- and ctl_alloc
                ; below is the one place that decides it.
                ; --- fire: HL=&state, C=idx, DE=handler ---
                ld      a,(hl)
                and     ZTS_SHADOW          ; KEEP the T2 device edge shadow (bit 6) --
                or      ZTS_SERVICING       ; dropping it would let a trigger still held
                ld      (hl),a               ; when the handler RETURNs re-fire (oracle Q2).
                                            ; PENDING (bit 7) is cleared, state = SERVICING.
                ld      hl,TRAPENA
                dec     (hl)                ; D-PEEPHOLE: -3 B (7 B -> 4 B)
                pop     hl                  ; HL = resume ptr
                push    de                  ; save handler link across gosub_push
                call    gosub_push          ; push [CURLINE][resume=HL]; BC(idx) kept; CF=full
                jp      c,gosub_stk_over    ; ERR 7; the handler link stays pushed --
                                            ; raise_error re-bases SP (as ex_for's ef_over)
                ; D-CTLPOOL: the service record goes on the pool, pushed AFTER the
                ; GOSUB frame so it lands at a LOWER address -- newer than the
                ; frame, and therefore freed by the one `CSP := GSP + GOSUB_FRAME`
                ; store in ret_frame. 🎯 AND THE `gsp` KEY IS GONE WITH THE ARRAY:
                ; the record sits immediately below its own frame, so "is this
                ; RETURN the trap's own?" is the pointer identity
                ; TSP + TRAP_FRAME == GSP -- no stored key and no search.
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
                ; ⚠️ AND FSP MOVES WITH IT. FSP is the FOR run's floor; leaving it
                ; at the GOSUB frame's base would put this 3-byte record INSIDE the
                ; run, where the next NEXT would read it as a FOR frame.
                ld      (FSP),hl
                ld      hl,TRAPSVC
                inc     (hl)
                ; (The STOP-trap STOPGRACE set that used to sit here is GONE, spec §12.3.
                ; The `and ZTS_SHADOW` above already carries the entry's edge shadow into
                ; SERVICING, so the triggering Ctrl-STOP — still held when the handler is
                ; entered — is not a fresh edge and cannot re-latch. That is the whole job
                ; the grace was doing, without its one-frame expiry, which was aborting
                ; handlers the reference never aborts.)
                pop     hl                  ; HL = handler link
                ld      (CURLINE),hl        ; branch: rp_lp runs the handler line fresh
                scf                         ; (leave TRAPPEND set: a 2nd pending trap
                ret                         ;  fires next boundary; ct_none clears it)
ct_none:
                pop     hl                  ; restore resume ptr (unchanged)
                xor     a
                ld      (TRAPPEND),a        ; nothing firable -> drop the gate (CF=0)
                ret

; trap_return_check: on RETURN, re-enable the trap whose service record's gsp
; matches the current (pre-pop) GSP. Called from ex_return only when TRAPSVC!=0.
; The top record is at TRAPSTK+(TRAPSVC-1)*3 = [gsp:2][idx:1]. On a gsp match this
; RETURN is the trap frame's own: pop the record, and iff the entry is still
; SERVICING (a handler X OFF/ON/STOP overrides) set it back to ON (+TRAPENA, and
; re-raise TRAPPEND if a fresh PENDING re-latched during the handler). No match ->
; a normal/nested RETURN, leave everything. Clobbers A, BC, DE, HL.
trap_return_check:
                ; D-CTLPOOL: the top record is at TSP, and it is the CURRENT
                ; RETURN's own iff it sits immediately below that RETURN's GOSUB
                ; frame. No stored gsp key, no multiply, no array base.
                ; 💰 D-REREAD batch 2 (2026-10-31, -15 B): the record is read
                ; first (TSP is valid: the caller tested TRAPSVC != 0), and its end
                ; is compared with GSP; on a match GSP-1 IS the idx byte.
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
                ld      a,(hl)              ; PENDING, read BEFORE HL moves (the
                                            ; D-PEEPHOLE hazard: the old `inc (hl)` would
                                            ; have hit the wrong byte)
                ld      hl,TRAPENA
                inc     (hl)                ; one more trap ON
                and     ZTS_PENDING         ; re-latched in the handler? (bit 2 since
                ret     z                   ; D-KEYTRAPREF; an `rla` read bit 7 before)
                jp      trap_pend           ; yes -> fire again at the next boundary
                ; 🟢 NO GRACE AFTER RETURN, AS ON THE VG-8020 (D-TRAPSTMT, 2026-11-05):
                ; a handler that outlasts a frame under ON INTERVAL=1 livelocks both
                ; (scratchpad/trapstmt_slow.out, trapstmt3_slow.out: no output in
                ; 60 s). The first build needed a one-statement grace here because an
                ; ordinary `H(M)=H(M)+1:RETURN` took 0.96 frames against the
                ; reference's 0.39; D-TRAPCOST brought it to 0.66 and the round-1
                ; program reads the same with or without it (trapstmt3_nograce.out).

