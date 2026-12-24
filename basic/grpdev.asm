; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; grpdev.asm -- the main-side leaf of OPEN "GRP:": pchar's GRP: sink. (OPEN "GRP:"'s
; arm and its FOR-INPUT reject are sub/filestmt.asm's.)
; A file of its own, included right after files.asm: inside files.asm these arms
; pushed the device and cassette arms' `jr`s to oo_fail_* out of range. Reached
; only by `jp` (pchar, by the file's device); nothing page-0-side calls it.
; The drawing itself is grpprt_tenant, a zerobas-sub page-1 tenant whose source is
; sub/grpprt.asm.
; Clean-room: own design; every behaviour here is a black-box measurement of
; the VG-8020 (evidence/opengrp*_probe.out). No disassembly,
; no reference ROM bytes read. See basic/PROVENANCE.md.

; oo_dev_grp -- OPEN "GRP:"'s arm: lives in sub/filestmt.asm (fo_dev_grp). Its
; measured rules (one GRP: channel at a time, 52; no SCREEN check at the OPEN)
; are there too.

; pch_grp -- one byte to the GRP: channel, byte in C. SCREEN 0 / 1 is `Illegal
; function call` here, at PRINT #, not at the OPEN -- measured on the VG-8020
; (rounds 1 and 5: SCREEN 0, SCREEN 1, and a SCREEN 2 -> SCREEN 0 switch after
; the OPEN). The drawing is the page-1 grpprt_tenant (sub/grpprt.asm), byte in E.
; IX is saved because a CALSLT clobbers it and pchar's contract is every register.
; Without the sub-ROM (CF=1) nothing is drawn and no error is raised: both
; shipped machines carry it.
pch_grp:
                ld      a,(SCRMOD)
                cp      2
                jp      c,gfx_err5          ; SCREEN 0/1 -> ERR 5
                ld      e,c
                push    ix
                ld      ix,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_GRPPRT
                call    subrom_call
                pop     ix
                jp      pch_done
