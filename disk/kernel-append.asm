; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; An open file under MSX-BASIC: APPEND's resume point, EOF, LOC and LOF.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.

; msn_app -- APPEND's resume point. The FCB resumes at the last whole record: random record = the size
; rounded down to 256, and that record's bytes are re-loaded into the block. A size that is a whole number
; of records re-loads the last record entire at position 0, its offset one record back, so the next bytes
; overwrite it from its start. A trailing Ctrl-Z is stepped back onto, so the next byte overwrites it
; ("first\r\n\x1a" + APPEND "second" -> "first\r\nsecond\r\n\x1a"). The size field keeps the file's
; size (LOF). IX = the row, the file found (FAT_FIRSTCLUS / FAT_FILESIZE). Raises on a read failure.
; Evidence: evidence/AE_bfiles_u2.out, disk/docs/hooks/H.NULO.md (+6 = $28 for a 41 B file).
msn_app:
                call    set_first           ; the row's first cluster
                ld      hl,(FAT_FILESIZE)
                ld      a,(FAT_FILESIZE+2)
                ld      (ix+16),l
                ld      (ix+17),h
                ld      (ix+18),a           ; the size, 24 bits (a file may pass 64 KB)
                ld      e,a
                or      h
                or      l
                ret     z                   ; empty: nothing to resume
                ld      b,l                 ; B = bytes into the last record
                ld      l,0
                ld      a,b
                or      a
                jr      nz,mna_rr
                ld      a,h                 ; a whole last record: re-load it all
                or      a
                jr      nz,mna_dech
                dec     e
mna_dech:
                dec     h
mna_rr:
                call    set_rr              ; the random record: that record's start
                ld      (ix+35),e
                push    bc                  ; [B = the count, 0 = 256]
                ld      l,h
                ld      h,e
                call    hl_shr1             ; HL = the record's sector in the file
                call    spc_a
                dec     a
                and     l
                ld      (FWR_SECIDX),a      ; its sector in the cluster (a power-of-two count)
                call    spc_div             ; HL = its cluster's index in the chain
                ld      (ix+30),l
                ld      (ix+31),h
                ld      b,h
                ld      c,l
                ld      hl,(FAT_FIRSTCLUS)  ; = the row's DOUT_FIRST (set_first above)
mna_walk:
                ld      a,b
                or      c
                jr      z,mna_there
                call    fat_next_cluster    ; HL = the next cluster (BC kept)
                dec     bc
                jr      mna_walk
mna_there:
                call    set_c28
                ld      (FWR_CLUS),hl
                call    dout_secread        ; FAT_DBUF = the record's sector
                pop     bc
                jp      c,hkd_chk
                ld      hl,FAT_DBUF
                bit     0,(ix+34)           ; the sector's second half?
                jr      z,mna_src
                inc     h
mna_src:
                push    hl
                call    rnd_rec             ; dout_pos +3
                ex      de,hl               ; DE = the record
                pop     hl                  ; HL = its bytes on disk
                ld      c,b
                ld      b,0
                dec     c                   ; BC = B, or 256
                inc     bc                  ; for B = 0 (C $FF + 1 carries into B)
                push    bc
                ldir
                pop     bc
                dec     de
                ld      a,(de)              ; the last byte
                cp      $1A
                jr      nz,mna_pos
                dec     bc                  ; a Ctrl-Z: the next byte goes ON it
mna_pos:
                call    dout_pos
                ld      (hl),c              ; the position in the record (0 for a whole one)
                ret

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
                ds      $5183 - $, $00  ; entry at $5183
; k_5183 -- the kernel's CR LF entry: prints CR, then LF, through CONOUT. MSX-DOS's disk-error handler
; calls it straight after the answer key's echo, so the answer ends its row. Out: A = 10, F = $44
; (Z, P/V), as the CF-3300 leaves them; BC, DE, HL, IX, IY kept. Contract: disk/docs/fixed/5183.md.
; Evidence: evidence/CRLF5183_regs.out.
k_5183:
                push    de
                ld      de, $0A0D           ; E = CR, then D = LF
                call    conout_echo         ; the answer's echo ends: no console checks (runtime.asm)
                ld      e, d
                call    conout_echo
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
