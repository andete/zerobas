; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; grpdev.asm -- a character for a GRP: file. Reached only by `jp` (pchar, by the file's device).
; Clean-room: own design; every behaviour here is a black-box measurement of the VG-8020 (evidence/opengrp*_probe.out,
; evidence/grpheader_probe.out). No disassembly, no reference ROM bytes read. See basic/PROVENANCE.md.

; pch_grp: C = the byte. SCREEN 0 and 1 are Illegal function call here, at PRINT #, not at the OPEN. Everything else is the
; BIOS's GRPPRT, as on the references, the CHR$(1) before a graphic character too.
pch_grp:
                ld      a,(SCRMOD)
                cp      2
                jp      c,err_illegal
                ld      a,c
                call    $008D               ; GRPPRT
                jp      pch_done
