; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; subromcall.asm -- the zerobas-sub dispatch helpers, in the page-0 low region (included
; by basic/main.asm). docs/spec-basic-subrom.md §3c/§3g.
;
; Contents: subrom_call and subrom_absent_error (the runtime dispatcher into a
; sub-ROM tenant, with sr_slot saving IY), the inline-byte call stubs sr_inl0 /
; sr_inl1 / sc_inl0 / sc_inl1 and sc_call (tenant call that raises when the sub-ROM
; is absent), deffn_subcall, st_play (the music start), htimi_guard (the H.TIMI hook,
; which includes basic/sprtrap-body.inc), zks_p2 (tail of the function-key repaint)
; and fch_park. The discovery recorder try_sub_slot is in basic/subrom-boot.asm.
;
; Why page 0: these bodies must stay below $4000. They are reached from contexts where
; main page 1 is switched out (a sub-ROM page-1 tenant) or from the interrupt. Callers
; elsewhere reach them with normal slot-0 mapping, so a page-1 to page-0 call is fine.
; subrom_call issuing a page-0 CALSLT from page-0 code is also fine: CALSLT restores
; page 0 to slot 0 before returning.
;
; Sources: CD sub-ROM signature + EXBRSA $FAF8 sub-ROM-slot work area -- MSX2
; Technical Handbook. The RDSLTs read only our own sub-ROM bytes; no C-BIOS code is
; read or relocated (firewall §3g).
;
; Clean-room: nothing here is derived from a disassembly or byte-copy of any
; reference BIOS/BASIC ROM. The CALSLT contract is a public MSX2 Technical Handbook
; ABI, and the dispatch glue is own-design. See basic/PROVENANCE.md.

; try_sub_slot lives in main page 1 (basic/subrom-boot.asm); it is boot-time-only, so
; neither a page-1 tenant nor the $0038 ISR can reach it. What is here is what must
; stay below $4000: the runtime dispatcher, the ISR guard, and the trampoline body.

; subrom_call: dispatch to a sub-ROM page-0 tenant. IX = entry address
; (SUBROM_ENTRY_BASE_P0 + 3*index); args/results marshalled in page-2/3 RAM by
; the caller. Returns CF=1 WITHOUT calling if the sub-ROM is absent (reduced
; builds); CF=0 after a completed call. The tenant runs with slot-0 page 0 (BIOS
; + $0038 ISR) switched out, so the whole call is under DI (§3b/§3d); CALSLT
; clobbers all registers EXCEPT IY, which sr_slot saves -- the caller guards
; anything else live (e.g. the text cursor).
; --- deffn_subcall: `ld ix,<the DEF FN tenant's entry>`, then falls through into
; subrom_call. Shared by the DEF FN dispatch sites (basic/deffn.asm,
; basic/interp.asm) so each needs only a 3-byte `call`.
; The fall-through is legal: subrom_call is the first code here, the include before
; it in basic/main.asm (basic/float-arith.asm) ends in `ret`, and no other label
; shares subrom_call's address, so this label is the only way in.
; `ld ix,nn` sets no flags and touches no other register, so L (the FNF_* op code),
; A, DE and HL reach the tenant intact; `call deffn_subcall` pushes the one return
; address `call subrom_call` would, so subrom_call's `ret` lands back at the site
; with CF (absent vs completed) intact. Other subrom_call callers load their own
; index and call the label below directly.
; Evidence: scratchpad/longrun_scout.py, scratchpad/pair_carve_scout.py.
deffn_subcall:
                ld      ix,SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_DEFFN

; as sc_call
; z80flow: inline
subrom_call:
                ld      a,(SUBSLOT_OK)
                or      a
                scf
                ret     z                   ; absent -> CF=1, no call (caller errors)
                ld      a,(SUBSLOT)
; The caller's IY survives the call: `pop iy` below leaves the slot id in IYh, and
; callers such as PLAY's pl_voice hold a pointer in IY across string-variable
; lookups that are tenant calls. Saved here because this is the one door every
; tenant call goes through.
; Evidence: scratchpad/blocker_watch.out, scratchpad/iyclobber.out.
sr_slot:                                    ; A = the slot id
                push    iy                  ; the caller's IY, back after
                push    de                  ; a tenant may take DE as an arg (crunch: dest)
                ld      d,a
                ld      e,0
                push    de
                pop     iy                  ; IYh = sub-ROM slot id (CALSLT ABI)
                pop     de                  ; restore the tenant's DE arg
                di
                call    CALSLT              ; HL/DE pass through; tenant runs under DI
                ei
                pop     iy                  ; the caller's IY again
                or      a                   ; CF=0: call completed (A = tenant's result)
                ret

; subrom_absent_error: defensive statement abort for a sub-ROM-backed statement in
; a build without the sub-ROM (never reached on the merged machine, which always
; ships it -- §3d). Mirrors fp_runtime_error's tail (zero PRDEST, print, ret to the
; statement driver's caller). Direct print, no " in <line>" suffix.
; err_subrom_absent aliases err_illegal_fn (basic/aliases-early.inc).
subrom_absent_error:
                xor     a
                ld      (PRDEST),a
                ld      hl,err_subrom_absent
                ; ends the statement: for detok_emit (6 bytes of its own frame pushed) and the
                ; routines it is inlined into, it never returns to their caller
                ; z80flow: abort in=detok_emit,detok,pu_emit_tail,key_drain
                jp      print_msg

; --- sc_inl0/sc_inl1/sr_inl0/sr_inl1: a tenant call with its entry INLINE -----
; Instead of `ld ix,BASE+3*idx` + `call sc_call` / `call subrom_call`, a site is
; `call <stub>` + `db low (BASE+3*idx)`. The stub reads the byte after the call,
; builds IX from it (the high byte is the table's: $00 for the page-0 table, $40 for
; the page-1 one), steps the return address past the byte, and either falls into
; sc_call below (sc_inl*: raise if the sub-ROM is absent) or jumps to the raw
; subrom_call (sr_inl*: CF=1 iff absent, the site decides). Mode in A: bit 7 = raw,
; bits 6..0 = high byte / 2, so one `add a,a` yields CF = raw and A = the high byte.
; Preserves BC/DE/HL (the tenants' argument registers); clobbers A, F and IX
; (subrom_call overwrites A before the CALSLT anyway). Documented opcodes only: the
; host core (tests/z80.py) runs a DD-prefixed reg/reg move on the plain register,
; so `ld ixh,a` / `ld ixl,a` would break host tests that cross the sub-ROM bridge.
; A site that forgets its `db` executes the next opcode as the index; `make
; stubinl-check` (tools/check_stub_inline.py) refuses a stub reached by anything but
; `call`, a `call` not followed by its `db low (...)`, a db naming the other table,
; a label on the db, and a stub used in a body that sub/ or disk/ also assembles.
; The stubs sit low, beside subrom_call: disk.rom and the sub-ROM's page-1 tenants
; call main's LOW routines while page 1 is THEIR ROM, so a low routine that called a
; page-1 stub would jump into the wrong ROM.
; About 130 cycles per tenant call, so the per-element / per-string-op paths
; (ary_engine_call, call_strheap, str_set_key) keep an open-coded `ld ix`.
STUBINL_P0H     equ     high SUBROM_ENTRY_BASE_P0
STUBINL_P1H     equ     high SUBROM_ENTRY_BASE_P1
                IF STUBINL_P1H & $81
                db      STUBINL_P1_HIGH_BYTE_NOT_ENCODABLE__FIX_THE_MODE_CONSTANTS
                ENDIF
                IF STUBINL_P0H
                db      STUBINL_P0_HIGH_BYTE_NOT_ZERO__sc_inl0_HARDCODES_IT
                ENDIF

; zks_p2 -- the low-region tail of the function-key repaint (basic/islands.asm
; zks_paint pushed BC DE HL IX): the keystr tenant's paint, then restore.
zks_p2:
                ld      a,KEYOP_FNKPAINT
                ld      (KEYARG),a
                call    sr_inl0
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_KEYSTR)
                pop     ix
                pop     hl
                pop     de
                pop     bc
                ret

; as sc_call
; z80flow: inline
sr_inl1:
                ld      a,$80 | STUBINL_P1H/2   ; raw call, page-1 table
                jr      inl_go
; as sc_call
; z80flow: inline
sr_inl0:
                ld      a,$80                   ; raw call, page-0 table
                jr      inl_go
; as sc_call
; z80flow: inline
sc_inl1:
                ld      a,STUBINL_P1H/2         ; raise if absent, page-1 table
                jr      inl_go
; as sc_call
; z80flow: inline
sc_inl0:
                xor     a                       ; raise if absent, page-0 table
inl_go:
                add     a,a                 ; CF = raw flag, A = the entry's high byte
                ex      (sp),hl             ; HL -> the inline byte; caller's HL parked
                push    hl
                ld      l,(hl)              ; L = the entry's low byte
                ld      h,a
                push    hl
                pop     ix                  ; IX = the tenant's entry
                pop     hl
                inc     hl                  ; past the byte
                ex      (sp),hl             ; caller's HL back; return address fixed
                jr      c,subrom_call       ; raw: subrom_call's CF returns to the site
                ; falls into sc_call
; --- sc_call: subrom_call, and raise if the sub-ROM is absent -------------
; Used by the inline stubs above (which fall into it) and directly by
; ary_engine_call, str_set_key and (by `jp`) call_strheap.
; It adds one stack frame while subrom_call runs its CALSLT. The absent path never
; returns (subrom_absent_error raises, and raise_error resets SP); the present path
; returns through this `ret` with subrom_call's registers and flags untouched.
; the sub-ROM call wrappers: analysed inside each caller, the tenant (IX
; or the inline byte) and the slot cell are constants at the CALSLT
; z80flow: inline
sc_call:
                call    subrom_call
                jr      c,subrom_absent_error   ; jr: both low, same file
                ret

; st_play: PLAY's start, after a window has published every voice (sub/playparse.asm,
; through st_go): music playing, or every ring empty -> nothing; else st_start
; (basic/biosfnk.asm). B, DE, HL clobbered; C kept.
st_play:
                ld      a,(MUSICF)
                or      a
                ret     nz
                ld      hl,QUETAB
                ld      b,3
stp_lp:
                ld      a,(hl)              ; PUT ...
                inc     hl
                cp      (hl)                ; ... against GET
                jp      nz,st_start
                ld      de,QD_STRIDE-1
                add     hl,de
                djnz    stp_lp
                ret

; htimi_guard: page-1-safety gate for the H.TIMI hook. play_install points H.TIMI
; here instead of straight at play_service (docs/spec-traps-t1-htimi-page1-safety.md).
; play_service is main-ROM page-1 resident, but a VBLANK can land while page 1 is
; switched out to a sub-ROM page-1 tenant: the FATPRIM tenant's dskio_calslt CALSLTs
; DSKIO, which EIs, so tenants do not always run DI. Jumping to play_service then
; would execute sub-ROM bytes (docs/traps-t1-wiring-blocker.md). This guard is page-0 resident (page 0 is untouched
; during a page-1 tenant). It reads the page-1 primary-slot field and falls through
; to htimi_service only when main ROM is mapped there; otherwise it maps main ROM's
; page 1 in for the call and the tenant's page 1 back after, so the frame is served,
; not skipped (a skip on every frame starved PLAY while math_wrap runs EI).
; Register-transparent (only AF), DI.
;
; Main ROM = primary slot 0 (page-1 field bits 3-2 == 00) is a standing merged-machine
; invariant (C-BIOS boots our 32 KB ROM from slot 0; init_ext_roms relies on the same),
; so a zero field means main ROM is mapped and any nonzero value means a sub-ROM
; (slot 3-x) tenant owns page 1. Primary-only test suffices for the slot-0-main /
; slot-3-2-sub layout. Sources: port $A8 primary-slot field (MSX2 TH slot
; architecture); own-design gate. No reference-ROM disassembly.
htimi_guard:
                push    af
    IF TRAPS_T4
                ; SPRITE trap: sampled HERE, ahead of the slot test, because it must
                ; run on every frame, including the ones the guard would skip
                ; (spec-traps-t4-sprite.md §3.1); being
                ; low-region it cannot be hidden by a page-1 tenant window. Inlined
                ; (not called) because a call+ret costs 4 B of the low region.
                include "basic/sprtrap-body.inc"
    ENDIF
                in      a,(PSLTREG)         ; current slot config (page-1 = bits 3-2)
                and     %00001100           ; isolate the page-1 primary field
                jr      nz,htg_skip         ; nonzero -> a sub-ROM tenant owns page 1
                pop     af
                jp      htimi_service       ; main page 1 mapped -> safe: poll traps then
                                            ; fall into play_service; its ret -> ISR
htg_skip:
                ; This code is page 0, so it can map main ROM's page 1 back (primary
                ; slot 0, the invariant above) without paging itself out, run the
                ; traps poll + PLAY, and give page 1 back to the tenant.
                in      a,(PSLTREG)
                push    af                  ; the tenant's slot layout
                and     %11110011           ; page 1 -> primary slot 0: main ROM
                out     (PSLTREG),a
                call    htimi_service       ; traps poll, then PLAY; runs DI (ISR)
                pop     af
                out     (PSLTREG),a         ; page 1 back to the tenant
                pop     af
                ret                         ; -> ISR

; ===========================================================================
; The page-0 interrupt path (docs/spec-basic-subrom-trampoline.md): the sub ROM's own
; $0038 -> sub/sub.asm sub_isr -> the BIOS's CLPRIM ($F38C) -> basic/islands.asm
; sub_isr_main (the real ISR, then DI). The reference machine keeps PAINT / CIRCLE /
; SCANR scratch at $F92D-$F958, so no RAM stub is copied here at boot.

; --- fch_park: park the live file channel ------------------------------------
; FCH_ACTIVE := 0, "no channel live", for the verbs that stream a file of their
; own -- SAVE ,A (ascii_save), the BSAVE and BLOAD tenants. disk.rom's hk_fmake /
; hk_chout / hk_chclose read FCH_ACTIVE = 0 as SAVE ,A's stream, not an OPEN's, and
; the sub-ROM's ffds_full stamps a disk-full BSAVE only when no channel is live. The
; next statement that names a channel makes it live again (fch_select).
; Low because its three callers are page 1, which had no room.
; Evidence: scratchpad/asavechan_probe.py.
fch_park:
                xor     a
                jp      fch_select          ; FCH_ACTIVE := 0 (A := FCH_MODES[0],
                                            ; which no caller reads)
