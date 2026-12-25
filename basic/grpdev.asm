; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; grpdev.asm -- a character for a GRP: file. Reached only by `jp` (pchar, by the file's device).
; The drawing itself is grpprt_tenant, a zerobas-overflow page-1 tenant whose source is
; overflow/grpprt.asm.
; Clean-room: own design; every behaviour here is a black-box measurement of
; the VG-8020 (evidence/opengrp*_probe.out). No disassembly,
; no reference ROM bytes read. See basic/PROVENANCE.md.

; pch_grp -- one byte to the GRP: channel, byte in C. SCREEN 0 / 1 is `Illegal
; function call` here, at PRINT #, not at the OPEN -- measured on the VG-8020
; (rounds 1 and 5: SCREEN 0, SCREEN 1, and a SCREEN 2 -> SCREEN 0 switch after
; the OPEN). The drawing is the page-1 grpprt_tenant (overflow/grpprt.asm), byte in E.
; IX is saved because a CALSLT clobbers it and pchar's contract is every register.
; Without the overflow ROM (CF=1) nothing is drawn and no error is raised: both
; shipped machines carry it.
pch_grp:
                ld      a,(SCRMOD)
                cp      2
                jp      c,gfx_err5          ; SCREEN 0/1 -> ERR 5
                ld      e,c
                push    ix
                ld      ix,OVF_ENTRY_BASE_P1 + 3*OVF_IDX_GRPPRT
                call    ovf_call
                pop     ix
                jp      pch_done
