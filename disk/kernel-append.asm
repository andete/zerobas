; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; An open file under MSX-BASIC: APPEND's resume point, EOF, LOC and LOF.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.

; msn_app -- where APPEND goes on: at the first Ctrl-Z in the file, which the next byte overwrites, else at its end. The
; file is read from its start, a record (256 bytes) at a time, as the originals do; what stands behind the Ctrl-Z stays on the
; disk, and the size field keeps the file's size (LOF). The random record := the start of the record it is in, whose bytes are in
; the block; the position (+6) := the place in it; the byte read ahead (+3) := the Ctrl-Z, found or not. A file of whole
; records without a Ctrl-Z: position 0 of its LAST record, so the next bytes overwrite that one from its start.
; IX = the row, opened (msn_fopen). Raises on a read failure.
; Evidence: evidence/append_probe.py (six machines).
msn_app:
                call    din_fill            ; the next record: HL = its bytes; the random record moves past them
                ld      b,h
                ld      c,(ix+33)           ; its low byte: the count's, and at the end the end's place in its record
                jr      c,mna_end
                call    rnd_rec
                ld      a,$1A
                cpir
                jr      nz,msn_app
                dec     hl
                ld      c,l
                call    rnd_rec
                ld      a,c
                sub     l
                ld      c,a                 ; C = the Ctrl-Z's place in the record
                jr      mna_back
mna_end:
                jp      nz,hkd_chk          ; a failed read (Cy)
mna_back:
                ld      l,(ix+34)
                ld      h,(ix+35)
                ld      a,(ix+33)
                or      a
                jr      nz,mna_set
                or      h
                or      l
                jr      z,mna_set           ; an empty file
                dec     hl                  ; it stood at the next record's start
mna_set:
                ld      (ix+35),h
                ld      h,l
                ld      l,0
                call    set_rr
                call    din_held
                ld      (hl),$1A
                call    hl_3
                ld      (hl),c
                ret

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
; bsv_num -- `,` and an address: DE. Syntax error without the `,`.
bsv_num:
                call    bsv_arg
                jp      nz,hkd_syn
; hkd_num -- FRMQNT ($542F, through CALBAS) at HL: the value as an integer in DE (-32768..65535, a fraction
; truncated; Overflow past it, Type mismatch for a string), HL past the expression. DSKI$ / DSKO$ convert both
; arguments this way on the CF-3300: 7.9 reads sector 7, 1E4 and 40000 are sectors, 70000 is Overflow.
; Evidence: evidence/dskiarg/ref.out.
hkd_num:
                ld      ix, $542F
                jp      hkd_calbas
; bsv_arg -- Z: a `,` was there, HL on the argument's first character, in A. NZ: no `,`. BC, DE kept.
bsv_arg:
                call    skip_sp
                cp      ','
                ret     nz
                inc     hl
                call    skip_sp
                cp      a
                ret
bsw_err:                                    ; BDOS SEQWRITE's failure (kernel-dirsearch.asm): A = $FF
                ld      a, $FF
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
