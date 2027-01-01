; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; island-0f36.asm -- BASIC code in C-BIOS's padding before the CAPS key's routine at $0F36.
; CLEAN-ROOM: original code, placed in C-BIOS's padding (cbios/src/main.asm places it).

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    9
                include "basic/mcl.asm"
MCL_PART        defl    1
                include "basic/mcl.asm"
MCL_PART        defl    2
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    2
                include "basic/circle.asm"
MCL_PART        defl    23
                include "basic/mcl.asm"
MCL_PART        defl    20
                include "basic/mcl.asm"
MCL_PART        defl    18
                include "basic/mcl.asm"
MCL_PART        defl    45
                include "basic/mcl.asm"
    ENDIF
                ds      $0F36 - $
