; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sv-tne.inc -- tape_name_emit, the 6-byte cassette filename emitter.
; ===========================================================================
; Shared byte-identically by the resident main ROM (basic/save.asm) and the
; overflow ROM page-1 SAVE tenant (overflow/save.asm), which needs its own copy because
; the resident one is switched out while a page-1 tenant runs. Its resident
; caller cas_write_ea_header is reached from files.asm's OPEN"CAS:".
;
; CLEAN-ROOM: our own code, moved. See basic/PROVENANCE.md.
; ===========================================================================

; tape_name_emit — emit the 6 bytes of CAS_WANT via TAPOUT.
; in:  CAS_WANT[0..5] = the name to emit.
; out: CF = set if TAPOUT reported an error; else CF = clear.
; TAPOUT clobbers every register; the loop counter is kept in TSV_CNT.
tape_name_emit:
                ld      a,6
                ld      (TSV_CNT),a
                ld      hl,CAS_WANT
                ld      (TSV_PTR),hl        ; reuse TSV_PTR as walk pointer
tne_loop:
                ld      hl,(TSV_PTR)
                ld      a,(hl)
                call    TAPOUT
                ret     c                   ; propagate error
                ld      hl,(TSV_PTR)
                inc     hl
                ld      (TSV_PTR),hl
                ; HL is dead here (stored to TSV_PTR above, reloaded at the loop
                ; top), so the count uses `ld hl,nn / dec (hl)`, 4 B against 7 for
                ; `ld a,(nn) / dec a / ld (nn),a`. The 7-byte sites in
                ; basic/screen.asm, overflow/scrstmt.asm and basic/traps.asm have HL live.
                ; A and Z on return are whatever the last TAPOUT left; the callers
                ; (basic/save.asm caw_id, basic/sv-tsb.inc, basic/sv-bsvcas.inc) test CF
                ; alone, and `or a` below clears it.
                ld      hl,TSV_CNT
                dec     (hl)
                jr      nz,tne_loop
                or      a                   ; CF = 0 (success)
                ret
