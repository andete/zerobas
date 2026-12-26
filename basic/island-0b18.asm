; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; island-0b18.asm -- island 3: BASIC code in C-BIOS's padding before its ISR tail pin at $0D01.
; CLEAN-ROOM: original code, placed in C-BIOS's padding (cbios/src/main_msx1_eu_basic.asm places it).

    IF DEFINED MSX2_BASIC                   ; C-BIOS's MSX2 code ends earlier
                include "basic/linefill.asm"
                include "basic/lineseg.asm"
    ENDIF
                ds      $0B18 - $          ; the island's start: the addresses the layout was measured on

; C-BIOS src/main.asm pads `ds $0D01 - $` from the end of debug.asm up to its
; pinned compat ISR-exit tail at $0D01 ("Hacker" jumps to $0D02, Star Force calls
; $0D0E). The island starts at $0B18, where the layout was measured; C-BIOS's code
; ends below it.
; The pad is C-BIOS's deliberate "wrong jumper" slide (src/main.asm, "put RET
; instruction there"): with the island filled, only a stray jump into the bytes
; after the table still slides to the RET at $0D01. No published contract names those addresses.

; ovf_isr_main -- the overflow ROM's page-0 interrupt target (ovf_isr in overflow/overflow.asm),
; reached through CLPRIM with main's page 0 mapped: the real ISR, then DI, so
; CLPRIM's switch back to the overflow ROM runs with interrupts off (the ISR ends
; EI / RET).
ovf_isr_main:
                call    $0038
                di
                ret


; A self-contained page-0 file, entered by `call` only and ending in a transfer.
                include "basic/varfind.asm"
                ds      $0C00 - $           ; a page of its own
                include "basic/math-coeffs.inc"
    IF $ > $0D01
                db      ISLAND3_OVERRAN_0D01__IT_WOULD_OVERWRITE_CBIOS
    ENDIF
