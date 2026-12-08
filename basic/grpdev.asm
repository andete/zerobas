; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; grpdev.asm -- the main-side leaf of OPEN "GRP:": pchar's GRP: sink. (OPEN "GRP:"'s
; arm and its FOR-INPUT reject are sub/filestmt.asm's.)
; A FILE OF ITS OWN, included right after files.asm: inside files.asm the arms
; sat between oo_fail_* and the many `jr`s the device and cassette arms aimed at
; them, and pushed those out of range one after another. It is reached only by
; `jp` (pchar's PRDEV dispatch).
; It was included in the LOW region at first, only because page 1 had 49 B
; against the ~79 B the device costs; page 1 later got 284 B back and the low
; bytes were needed elsewhere, so it lives here.
; Nothing page-0-side calls it, so its region is free to choose.
; The drawing itself is grpprt_tenant, a zerobas-sub page-1 tenant whose source is
; sub/grpprt.asm.
; Clean-room: own design; every behaviour here is a black-box measurement of
; the VG-8020 (scratchpad/opengrp*_probe.out). No disassembly,
; no reference ROM bytes read. See basic/PROVENANCE.md.

; oo_dev_grp -- OPEN "GRP:"'s arm: moved to sub/filestmt.asm (fo_dev_grp) with
; the rest of OPEN. Its measured rules (one GRP:
; channel at a time, 52; no SCREEN check at the OPEN) travelled with it.

; pch_grp -- one byte to the GRP: channel. SCREEN 0 / 1 is `Illegal
; function call` HERE, at PRINT #, not at the OPEN -- measured on the VG-8020
; (rounds 1 and 5: SCREEN 0, SCREEN 1, and a SCREEN 2 -> SCREEN 0 switch after
; the OPEN). The drawing is zerobas-sub's page-1 grpprt_tenant (sub/grpprt.asm),
; byte in E. IX is guarded as pch_disk guards it (a CALSLT clobbers it, and
; pchar's contract is every register). Without the sub-ROM (CF=1) nothing is drawn:
; both shipped machines carry it, and 3 B of `jp c` buys only a third-party
; machine config an error message.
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
