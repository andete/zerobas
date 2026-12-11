; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; traps.asm -- the interrupt-trap machinery in main page 1.
; ===========================================================================
; docs/spec-basic-interrupt-traps.md. The events come from the BIOS: C-BIOS's timer
; interrupt raises SPRITE, INTERVAL (INTCNT / INTVAL) and STRIG, and its keyboard
; scan KEY, each on its TRPTBL entry (ZTRAP here) by the reference's rule: an entry
; with bit 0 set gets bit 2 (the event), and ONGSBF (TRAPPEND) := 1 when bit 1 is
; clear. STOP is BASIC's: rp_break (basic/program.asm) turns the interrupt's
; INTFLG = 3 into the STOP entry's event. No hook is used.
;
; This file is the BASIC side, in the EI run loop, RAM only: trap_init (cold-boot /
; RUN reset of the table), ztrap_entry and set_state (the ON / OFF / STOP
; statements' states), es_trap, ct_find, check_traps (fire the highest-priority
; pending trap that is ON) and trap_return_check (the RETURN re-enable).
; check_traps is called only when TRAPPEND is non-zero, so the per-statement cost
; is one RAM load. trap_pend / trap_pend_late set that byte. The file also holds
; tgt_store_ref and its neighbours (the string target stores).
;
; INTERVAL is an MSX1 statement (it works on the VG-8020); it is not a keyword
; but a reserved-word compound INT+"ER"+VAL (docs/spec-basic-interrupt-traps.md
; §0).
;
; CLEAN-ROOM: own-design dispatch (docs §3, quarantined in PROVENANCE.md). The
; entry bits and which side raises each event are measured on the VG-8020's
; work-area RAM (scratchpad/AE_trapref.out .. AE_trapref3.out); the TRAPPEND /
; service-stack mechanism is own-design. No ROM bytes lifted.


; --- trap_pend: raise TRAPPEND ---------------------------------------------
; Flag-transparent (neither `ld` nor `ret` writes F); A is left holding 1.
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
                cp      2                   ; 2 is trap_pend_late's countdown: one
                jr      nz,est_go           ; statement more, then 1 (the BIOS's own
                dec     a                   ; value) dispatches
                jr      tpd_set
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

; set_state: a trap statement's ON / OFF / STOP on a ZTRAP entry, in the reference's
; bits (bit 0 on, bit 1 stopped or in the handler, bit 2 the event):
;   OFF  -> 00: the event is forgotten.
;   ON   -> 01, the event kept; a kept event wakes the dispatcher one statement on
;           (trap_pend_late): `INTERVAL ON:C=C+1:C=C+1` -> the handler sees C=1.
;   STOP -> bit 1 added, bit 0 and the event kept: from ON that is 03, so the
;           interrupt still records an event (07) and the next ON runs the handler.
;   IN: HL -> entry state byte;  A = ZTS_OFF / ZTS_ON / ZTS_STOP.
;   OUT: C = the new byte. Clobbers A, B. Preserves HL, DE.
; Evidence: scratchpad/AE_trapref2.out (INTERVAL STOP / OFF then ON),
; scratchpad/traplatchwhen_run.out (the statement of grace).
set_state:
                ld      b,(hl)              ; B = the old byte
                or      a
                jr      z,ss_put            ; OFF: 00
                cp      ZTS_STOP
                ld      a,b
                jr      z,ss_stop
                and     ZTS_PENDING         ; ON: the event kept, bit 1 dropped
                or      ZTS_ON
                ld      (hl),a
                ld      c,a
                bit     2,a                 ; an event kept across STOP?
                ret     z
                jp      trap_pend_late
ss_stop:        or      ZTS_STOP            ; STOP: bit 1 added
ss_put:         ld      (hl),a
                ld      c,a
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
                ld      (hl),ZTS_SERVICING  ; the event taken, the handler running (03)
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
; 03 set it back to ON (and re-raise TRAPPEND if an event came in during
; the handler). The handler's own OFF or ON stands; its STOP is the same 03, so
; RETURN clears it, as the bits leave no other reading. No match ->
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
                bit     2,(hl)              ; an event while the handler ran?
                ret     z
                jp      trap_pend           ; yes -> fire again at the next boundary
                ; No grace after RETURN, as on the VG-8020: a handler that outlasts
                ; a frame under ON INTERVAL=1 livelocks both.
                ; Evidence: scratchpad/trapstmt_slow.out.
