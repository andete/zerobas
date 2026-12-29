; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; island-0f36.asm -- BASIC code in C-BIOS's padding before the CAPS key's routine at $0F36.
; CLEAN-ROOM: original code, placed in C-BIOS's padding (cbios/src/main.asm places it).

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    47
                include "basic/mcl.asm"
MCL_PART        defl    4
                include "basic/mcl.asm"
MCL_PART        defl    36
                include "basic/mcl.asm"
MCL_PART        defl    18
                include "basic/mcl.asm"
MCL_PART        defl    22
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    8
                include "basic/circle.asm"
CIRCLE_PART     defl    5
                include "basic/circle.asm"
MCL_PART        defl    17
                include "basic/mcl.asm"
MCL_PART        defl    44
                include "basic/mcl.asm"
CIRCLE_PART     defl    6
                include "basic/circle.asm"
    ENDIF
                ds      $0F36 - $
