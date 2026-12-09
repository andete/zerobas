; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-readyr.inc -- ms_filnam, which fills the pad in front of READYR ($409B)
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code.

; ms_filnam -- FILNAM := DISK_FCB_NAME, the 8.3 name where NULO and the disk ROM's BSAVE / BLOAD read it.
; (It belongs with basic/mschan.inc; it sits here for room.)
ms_filnam:
                ld      hl,DISK_FCB_NAME
                ld      de,FILNAM
                ld      bc,11
                ldir
                ret
