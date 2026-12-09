; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-math.inc -- the bodies of MS-BASIC's math-pack entries a disk ROM calls directly
; A disk ROM runs in page 1 and calls these in page 0 with a plain `call`, so every body is page 0.
; CLEAN-ROOM: own code over basic/float-arith.asm's engine; each contract is measured black box on the
; reference (inputs in DAC / ARG / VALTYP / BC:DE, outputs read back; scratchpad/mathpack_bb.py,
; scratchpad/AE_nmscalbas_ref.out).

    IF BASICINT_PINS
; DADD ($269A; the jump there is in basic/islands.asm): DAC := DAC + ARG, both doubles; VALTYP 8.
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

; $3042: DAC becomes a double by zeroing its last four bytes; VALTYP 8, A = 8. Measured: a single,
; a double and an integer in DAC alike keep DAC+0..3 and lose DAC+4..7.
ms_todbl:
                ld      hl,0
                ld      (DAC+4),hl
                ld      (DAC+6),hl
                ld      a,8
                ld      (VALTYP_PUB),a
                ret
    ENDIF
