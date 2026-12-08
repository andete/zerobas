; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-sub — save.asm  (the SAVE / BSAVE / CSAVE TAPE write-engine tenant)
; ===========================================================================
; The tape write engines of the save family, in sub-ROM page 1
; (docs/decision-fund-time-and-t5.md). The disk engines live in disk.rom, which
; keeps a real MSX's disk BASIC: tokenised SAVE through hk_dpsave, BSAVE through
; hk_dpbsave (H_FOPEN selector FOPEN_SEL_BSAVE; the CF-3300's BSAVE enters $FE5D
; exactly once). What is here is BSAVE "CAS:" and the shared cassette tokenised
; writer that SAVE"CAS:" and CSAVE end in, shared through basic/sv-*.inc.
;
; A page-1 tenant runs with main page 1 switched out and the BIOS in page 0, so
; the tape engines call TAPOON / TAPOUT / TAPOOF directly.
;
; Resident, and why:
;   * The whole parse. Every save verb evaluates its arguments with `eval`, which
;     is main page 1 (switched out while this tenant runs). The BSAVE / SAVE /
;     CSAVE statements and their argument parsers are in sub/loadsave.asm, which
;     reaches main's eval through p0cb. So this tenant needs no cursor and no
;     argument marshalling: every value is already in its RAM home (TSV_NAME,
;     CURPTR, TSV_END, EXECPTR). Only SV_OP in and SV_STAT out ride.
;   * The `,A` ASCII-listing path (cas_ascii_save). It drives list_walk/pchar,
;     the page-0 detokeniser tenant, which a page-1 tenant cannot reach.
;   * cas_wbyte / cas_flush_block (pch_file's sink), tape_parse_name
;     (oo_dev_cas), cas_write_ea_header (oocas_do_out), cas_ascii_finish
;     (fdcc_cas_out), tape_name_emit (cas_write_ea_header's callee): all have
;     callers outside save.asm.
;
; Error path. A TAPOON / TAPOUT failure (Ctrl-STOP in the write) jumps to
; `sv_tape_err`: SV_STAT 19, TAPIOF, ERRMARK, then an abort to save_tenant from
; whatever depth (`svt_go` notes SP at dispatch and sv_fail restores it). The
; resident stub sees SV_STAT and raises it once as `Device I/O error`, as the
; VG-8020 does.
;
; Interrupts. The cassette engines hold the CPU for the length of a tape write.
; subrom_call enters DI, so this tenant re-enables interrupts at entry and
; disables them before returning. An IRQ vectors to $0038 in main page 0, which
; stays mapped throughout a page-1 tenant, and htimi_guard (basic/subromcall.asm)
; sees that page 1 is not main-ROM and skips the PLAY/trap seam for that frame.
;
; Marshalling: SV_OP in (the engine selector), SV_STAT out (0 = written,
; 19 = the tape write broke). subrom_call clobbers every register and forces CF=0
; on return, so nothing rides in registers.
;
; CLEAN-ROOM: original code, extracted verbatim from our own basic/save.asm.
; Provenance for the BSAVE/BASIC tape format is unchanged (basic/PROVENANCE.md).
; The dispatch glue is own-design. No reference-ROM disassembly. See
; sub/PROVENANCE.md.
; ===========================================================================

; --- save_tenant: the SUBROM_IDX_SAVE entry --------------------------------
; Each engine is `call`ed rather than jumped to, so sv_fail's `ret` from any
; depth inside it lands back here and the DI/return discipline below still runs.
; The engines' own `ret` tails reach the same place on success.
; Evidence: scratchpad/bsave_hook_run.out, scratchpad/bsvfull_probe.py.
save_tenant:
                xor     a
                ld      (DISKOP_ERR),a      ; no DSKIO failure pending
                ld      (SV_STAT),a         ; assume success; sv_tape_err flips it
                ei                          ; the tape engines need a live ISR;
                                            ; htimi_guard makes that safe while
                                            ; page 1 is ours
                call    svt_go              ; every engine, and sv_fail's
                                            ; abort, returns HERE
                di                          ; subrom_call's CALSLT returns under DI
                ret
; svt_go -- note SP (= the return address into save_tenant) and jump to the
; engine; sv_fail unwinds to that SP.
svt_go:
                ld      (SVT_SP),sp
                ld      a,(SV_OP)
                ; only the two tape selectors (1, 3) arrive
                dec     a
                jr      z,bsv_cas_open      ; SV_OP_BSV_CAS
                jp      tape_save_basic     ; SV_OP_SAV_CAS

; sv_fail -- record the SV_STAT code in A and abort to save_tenant, whatever depth
; it is reached from.
sv_fail:                                    ; A = the SV_STAT code
                ld      (SV_STAT),a
                call    TAPIOF
                ld      a,$EE
                ld      (ERRMARK),a
                ld      sp,(SVT_SP)         ; abort, from any depth
                ret                         ; -> save_tenant, after `call svt_go`
; sv_tape_err -- a tape engine's TAPOON/TAPOUT failed (Ctrl-STOP in the write).
; SV_STAT 19, which the resident stub raises as `Device I/O error`, as the
; VG-8020 does. Not through DISKOP_ERR: a stale 19 there would outlive this.
sv_tape_err:
                ld      a,19
                jr      sv_fail

; sv_hdr -- both tape engines' header block and the data block's leader:
; TAPOON(long) + 10x the id in A + the 6-char name + TAPOOF, then TAPOON(short).
; The id rides on the stack (TAPOUT clobbers every register). A failure jumps to
; sv_tape_err, whose sv_fail unwinds to SVT_SP from any depth, so the pushed id
; and this call's own return address need no unwinding.
sv_hdr:                                     ; A = the file-type id
                push    af
                ld      a,$FF               ; non-zero -> long header
                call    TAPOON
                jr      c,sv_tape_err
                ld      a,10
                ld      (TSV_CNT),a
svh_id:
                pop     af
                push    af
                call    TAPOUT
                jr      c,sv_tape_err
                ld      hl,TSV_CNT
                dec     (hl)
                jr      nz,svh_id
                pop     af
                call    tape_name_emit      ; the 6-char name from TSV_NAME
                jr      c,sv_tape_err
                call    TAPOOF              ; end of header block
                xor     a                   ; zero -> short header
                call    TAPOON
                jr      c,sv_tape_err
                ret

; --- sub-local copy of the resident helper the engines call -----------------
; tape_name_emit keeps a resident caller too (header, "Resident"); this is a
; duplicate from shared source, so they cannot drift.
                include "basic/sv-tne.inc"           ; tape_name_emit

; --- the two tape engines, shared through basic/sv-*.inc ---------------------
                include "basic/sv-bsvcas.inc"        ; bsv_cas_open .. bsv_cas_fin
                include "basic/sv-tsb.inc"           ; tape_save_basic .. tsb_fin
                include "basic/sv-tputw.inc"         ; tape_putword (BSAVE tape header)
