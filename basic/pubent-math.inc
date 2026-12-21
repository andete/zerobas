; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-math.inc -- the bodies of MS-BASIC's math-pack entries a disk ROM calls directly
; A disk ROM runs in page 1 and calls these in page 0 with a plain `call`, so every body is page 0.
; CLEAN-ROOM: own code over basic/float-arith.asm's engine; each contract is measured black box on the
; reference (inputs in DAC / ARG / VALTYP / BC:DE, outputs read back; evidence/mathpack_bb.py,
; evidence/AE_nmscalbas_ref.out).

    IF BASICINT_PINS
; DADD ($269A; the jump there is C-BIOS's dadd_slot, cbios/src/inlin.asm): DAC := DAC + ARG, both doubles; VALTYP 8.
; The NMS 1200's LOF and LOC call it.
ms_dadd:
                call    ms_ld_arg
                jp      fp_add              ; round_and_finalize: FAC double, FACTYP 8

; $325C: DAC (a single) times the single in BC:DE; DAC := the double product, VALTYP 8. The operand
; goes to ARG as the reference leaves it: C, B, E, D, then zeros (BC:DE widened to a double).
ms_smul:
                ld      (MSARG),bc
                ld      (MSARG+2),de
                ld      hl,0
                ld      (MSARG+4),hl
                ld      (MSARG+6),hl
                call    ms_ld_arg
                jp      fp_mul

; ARGB := ARG (a double), then ARGA := DAC by its own VALTYP. ARG first: widen_fac_to sets WSRC,
; which overlaps ARG+6.
ms_ld_arg:
                ld      hl,ARGB
                ld      de,MSARG
                ld      a,8
                call    wsrc_go_nows
                ld      hl,ARGA
                jp      widen_fac_to

; ms_todbl sits in basic/main.asm, before the $4000 header, for room.
    ELSE
; Without the pins there are no math-pack entries, but C-BIOS's dadd_slot ($269A, cbios/src/inlin.asm)
; still jumps here in the merged ROM: such a build is never shipped, so DADD resets.
ms_dadd         equ     $0000
    ENDIF
