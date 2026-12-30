; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; An open file under MSX-BASIC: APPEND's resume point, EOF, LOC and LOF.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.


FAR_PART        defl    7
                include "far.asm"
; fdc_seekrdy -- seek, then the write path's NOT READY test: the write path's and Write Track's first two
; steps. Out: Cy and A = 2 when not ready, else NC.
fdc_seekrdy:
                call    fdc_seek
                ld      a, (FDC_STATUS)
                and     ST_NOTRDY
                ret     z
fsr_no:
                ld      a, 2
                scf
                ret
                ds      $5183 - $, $00  ; entry at $5183
; k_5183 -- the kernel's CR LF entry: prints CR, then LF, through CONOUT. MSX-DOS's disk-error handler
; calls it straight after the answer key's echo, so the answer ends its row. Out: A = 10, F = $44
; (Z, P/V), as the CF-3300 leaves them; BC, DE, HL, IX, IY kept. Contract: disk/docs/fixed/5183.md.
; Evidence: evidence/CRLF5183_regs.out.
k_5183:
                push    de
                ld      de, $0A0D           ; E = CR, then D = LF
                call    conout_body         ; the answer's echo ends: no console checks (runtime.asm)
                ld      e, d
                call    conout_body
                pop     de
                xor     a                   ; F = $44
                ld      a, 10
                ret
; fmt_tail: the fill after the ninth sector, to the index and past it (768 x $4E).
fmt_tail:
                db      0, $4E, 0, $4E, 0, $4E
; g_adr -- HL = our RAM: the copy of the driver's cells. Clobbers AF, BC.
g_adr:
                call    k402d_body          ; A = our slot
                call    sw_adr
                jp      hl_at
ms_loc:
                ld      a,33
                db      $01                 ; ld bc,nn: skips ms_lof's load (BC is dead on this path)
ms_lof:
                ld      a,16
                push    af
                call    ms_chn
                call    ms_blk              ; the file looked up again, as on the references
                call    ms_row
                pop     af
                push    ix
                pop     hl
                ld      e,a
                ld      d,0
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                call    str_at
                ex      de,hl               ; DE:HL = the value, all 32 bits (LOC after PUT #1,1E9: 999999999)
                call    u32_dbl
                ld      a,8
                ld      (FACTYP),a
ms_iy2:
                ld      iy,2                ; BASIC's return word
                jp      ch_drop

