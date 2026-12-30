; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; An open file under MSX-BASIC: APPEND's resume point, EOF, LOC and LOF.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.


FAR_PART        defl    7
                include "far.asm"
; dout_part -- the FCB at IX's partial last record, if any, to the disk (dout_write; a failure raises).
dout_part:
                call    dout_pos
                ld      a,(hl)
                or      a
                ret     z                   ; the record ended exactly: nothing partial
                ld      l,a
                ld      h,0
                jp      dout_write
dxw_bad:
                pop     af
                jp      fsr_no
; ms_eof -- H.EOF. Contract: disk/docs/hooks/H.EOF.md. The integer goes through MAKINT ($2F99), as the NMS 1200's.
; ms_loc / ms_lof -- H.LOC / H.LOF. Contract: disk/docs/hooks/H.LOC.md, H.LOF.md. LOF reads the FCB's size
; (+16..19), LOC its random record (+33..35).
ms_eof:
                ei                          ; a refill is sector I/O
                ld      a,(hl)
                dec     a
                push    af                  ; [Z: an input file]
                call    ms_row
                pop     af
                call    z,din_peek          ; CF = the end
                sbc     a,a
                ld      l,a
                ld      h,a
                call    $2F99               ; MAKINT: DAC := HL, VALTYP 2
                jr      ms_iy2
; spc_a -- A := the mounted drive's sectors per cluster: its DPB's cluster mask (+6) + 1, where the CF-3300 keeps
; it (no cell of its own). Keeps BC, DE, HL; trashes F.
spc_a:
                push    de
                ld      e, DPB_CLUMSK
                call    dpb_w
                ld      a, e
                inc     a
                pop     de
                ret
; cf_frame -- A := the bytes CALLF leaves on the stack under a hook's handler: 3 words, 7 when this ROM's slot is
; expanded. Only A and F change.
cf_frame:
                ld      a,(HOOK_SLOT)
                rla                         ; Cy = expanded
                sbc     a,a
                and     8
                add     a,6
                ret
; bsv_arg -- Z: a `,` was there, HL on the argument's first character, in A. NZ: no `,`. BC, DE kept.
bsv_arg:
                call    skip_sp
                cp      ','
                ret     nz
                inc     hl
                call    skip_sp
                cp      a
                ret
; root_pos_ix -- where the entry of the FCB at IX is, from its root index (+25); root_pos: where entry A is.
; Out: DE = its sector, HL = its offset in it, NC. BC kept.
root_pos_ix:
                ld      a, (ix+25)
root_pos:
                push    af
                rrca
                rrca
                rrca
                rrca
                and     $0F                 ; A = index / 16
                ld      l, a
                ld      h, 0
                ld      e, DPB_FIRDIR
                call    dpb_w
                add     hl, de
                ex      de, hl              ; DE = the entry's sector
                pop     af
                and     $0F
                ld      l, a                ; (H = 0: the root begins below sector 256)
                jp      hl_x32            ; HL = (index mod 16) x 32 (tail call)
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
