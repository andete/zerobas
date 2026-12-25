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
; RUN reset of the table), set_state (the ON / OFF / STOP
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
; work-area RAM (evidence/AE_trapref.out .. AE_trapref3.out); the TRAPPEND /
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
; Evidence: evidence/traplatchwhen_run.out.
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
; outside the string space alone; MID$ copies such a body out before writing
; (overflow/strheap.asm sh_mid_store); an edit, NEW or LOAD clears the variables, so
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
                ; unifier): HL = the entry; no room raises Out of memory.
                ld      a,DEFTBL_STR
                call    var_alloc_or_find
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
;        frame resumes at HL, and the run loop goes on at the handler's line.
;   HL ends on a separator, the frame's resume place. A line's end byte is a boundary like a `:`: the
;   trap fires there, before the next line is entered (and traced). Neither boundary is tested again at
;   the statement behind it. Direct mode never dispatches.
es_trap:
                call    skip_spaces
                ld      a,(TRAPPEND)
                cp      2                   ; 2 is trap_pend_late's countdown: one
                jr      nz,est_go           ; statement more, then 1 (the BIOS's own
                dec     a                   ; value) dispatches
                jr      tpd_set
est_go:
                call    is_direct
                ret     z
                push    bc
                push    de
                push    hl
                call    check_traps         ; if one fires, what is pushed here goes with the statement's stack
                pop     hl
                pop     de
                pop     bc
                ret

; ===========================================================================
; The dispatch half (docs/spec-traps-t1-stop-reslice.md). Resident page-1, EI run
; loop, RAM-only. Reached from the run-loop TRAPPEND gate (check_traps) and the
; RETURN of a trap's frame (trap_return_check). The shared state helper set_state
; also arms STOP ON/OFF/STOP.
; ===========================================================================

; set_state: a trap statement's ON / OFF / STOP on a ZTRAP entry, in the reference's
; bits (bit 0 on, bit 1 stopped or in the handler, bit 2 the event):
;   OFF  -> 00: the event is forgotten.
;   ON   -> 01, the event kept; a kept event wakes the dispatcher one statement on
;           (trap_pend_late): `INTERVAL ON:C=C+1:C=C+1` -> the handler sees C=1.
;   STOP -> bit 1 added, bit 0 and the event kept: from ON that is 03, so the
;           interrupt still records an event (07) and the next ON runs the handler.
;   IN: HL -> entry state byte;  A = ZTS_OFF / ZTS_ON / ZTS_STOP.
;   OUT: C = the new byte. Clobbers A, B. Preserves HL, DE.
; Evidence: evidence/AE_trapref2.out (INTERVAL STOP / OFF then ON),
; evidence/traplatchwhen_run.out (the statement of grace).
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
;   OUT: does not return if one fired: a GOSUB frame that names the entry was
;        pushed, the entry is SERVICING, and the run loop goes on at the handler's
;        line. Returns if nothing fired: HL/CURLIN unchanged,
;        TRAPPEND cleared.
;   Called from es_trap only when TRAPPEND!=0. Clobbers A, BC, DE.
check_traps:
                push    hl                  ; [S] = resume stmt ptr
                call    ct_find
                jr      nc,ct_none
                ld      (hl),ZTS_SERVICING  ; the event taken, the handler running (03)
                ld      b,d
                ld      c,e                 ; BC = the handler's line
                ex      de,hl               ; DE = the entry: RETURN knows the trap by it
                pop     hl                  ; HL = resume ptr
                call    gosub_push
                jp      c,out_of_memory    ; ERR 7
                ld      h,b
                ld      l,c
                jp      go_line             ; TRAPPEND stays set: a 2nd pending trap fires at the next boundary
ct_none:
                pop     hl                  ; restore resume ptr (unchanged)
                xor     a
                ld      (TRAPPEND),a        ; nothing firable -> drop the gate
                ret

; trap_return_check: RETURN from a trap's handler: HL = the entry its GOSUB frame names. If the entry is still 03 it is
; set back to ON (and TRAPPEND raised if an event came in during the handler). The handler's own OFF or ON stands; its
; STOP is the same 03, so RETURN clears it, as the bits leave no other reading. Clobbers A.
trap_return_check:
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
                ; Evidence: evidence/trapstmt_slow.out.
