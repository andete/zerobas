; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; BSAVE and BLOAD on a disk file, on any MS-BASIC.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.

; MS-BASIC has no hook for BSAVE / BLOAD's transfer: its own code knows only the cassette. As on the
; reference, H.PARD takes the statement over: when the name is a disk name (a drive prefix, or no device
; at all) and the word that returns from BASIC's parse of the name (BASIC's stack slot 3 at H.PARD) is
; BSAVE's or BLOAD's, that word is pointed at a CALLF stub in RAM (BSV_STUB), so the parse returns into
; this ROM's bsv_go with HL past the name. The two words are measured once on MSX BASIC 1.0 (HO_BSAVE_RET,
; HO_BLOAD_RET); deciding from the call, not the statement text, is what keeps a THEN clause and a name
; parsed by a nested call right. The reference's word is not a hook cell (H.PARD, NULO,
; GETP and $FEB7 measured unequal), so where it returns to is its own; then it fires NULO, GETP and NTFL.
; Evidence: disk/docs/hooks/H.PARD.md (only BSAVE and BLOAD have slot 3 changed by H.PARD),
; evidence/AE_bsload_ref.out, evidence/AE_pardtarget_ref.out, evidence/AE_nulodepth_ref.out.

; bsv_go -- the second entry, through BSV_STUB: HL = the text past the name (measured: on its `,`).
;   BSAVE name, start, end [, exec | , S]
;   BLOAD name [, R | , S] [, offset]
; A letter is an option in that one place only: `BSAVE "A",S,E` has two variables. An address is FRMQNT's (-32768..65535).
; The statement ends as bin_fin says (disk/kernel-chanrand.asm). Evidence: evidence/binform_probe.out (every form on five reference machines).
bsv_go:
                ei
                ld      a,(BSV_VERB)
                rla
                jp      nc,bld_go
                call    bsv_num
                ld      (SAVENT),de         ; the execution address is the start unless given
                push    de                  ; [the start]
                call    bsv_num
                ld      (SAVEND),de
                call    bsv_arg
                ld      c,0
                jr      nz,bsv_rng          ; no third argument
                ld      c,a
                cp      'S'
                inc     hl
                jr      z,bsv_rng
                dec     hl
                call    hkd_num
                ld      (SAVENT),de
                ld      c,0
bsv_rng:
                pop     de
                push    de
                push    hl
                ld      hl,(SAVEND)
                call    bsv_chk             ; may raise 5, before the file is made
                pop     hl
                call    bsv_end
                pop     de
                push    hl                  ; [the text] for the statement's end
                push    bc                  ; [the letter] C = `S` or 0
                push    de                  ; [the start]
                ld      a,2
                call    bin_open
                ld      a,$FE               ; the binary file's marker
                call    dout_put
                pop     de
                ld      hl,(SAVENT)
                push    hl
                ld      hl,(SAVEND)
                push    hl
                push    de                  ; the header's three words, as the file has them
                ld      hl,0
                add     hl,sp
                ld      b,6
bsv_hdr:
                ld      a,(hl)
; bsv_put -- BSAVE's byte A to the file (dout_put), HL and BC kept (disk/kernel-binio.asm).
                push    hl
                push    bc
                call    dout_put
                pop     bc
                pop     hl
                inc     hl
                djnz    bsv_hdr
                call    wr_head             ; the marker and the header, one WRBLK
                ld      a,$1A
                call    dout_put            ; kept in the record: written only when the disk is full (dwr_fail)
                pop     de                  ; the start
                pop     hl                  ; the end
                pop     bc
                pop     bc                  ; the letter
                ld      a,c
                call    bin_len             ; HL = the bytes, DE = the start
                jp      nz,bld_vram         ; ,S: through the free RAM, as BLOAD ,S
                xor     a
                ld      (FLBMEM),a
                call    wr_blk              ; the RAM, one WRBLK straight from the start (the CF-3300's last)
                jp      bin_end
; BLOAD's arguments; the rest is in disk/kernel-hooks.asm.
bld_go:
                ld      de,0                ; the offset, unless given
                ld      c,e
                call    bsv_arg
                jp      nz,bld_ofs
                cp      'R'
                jr      z,bld_ltr
                cp      'S'
                jr      nz,bld_num
bld_ltr:
                inc     hl
                ld      c,a
                call    bsv_arg
                jp      nz,bld_ofs
bld_num:
                push    bc
                call    hkd_num
                pop     bc
                jp      bld_ofs
; bsv_arg -- Z: a `,` was there, HL on the argument's first character, in A. NZ: no `,`. BC, DE kept.
bsv_arg:
                call    skip_sp
                cp      ','
                ret     nz
                inc     hl
                call    skip_sp
                cp      a
                ret
