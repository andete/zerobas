; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sv-tsb.inc -- the shared cassette tokenised-BASIC writer (tape_save_basic .. tsb_fin).
; ===========================================================================
; Clean-room: own code. The cassette container format (the $D3 leader, the
; 6-character name field, the header-then-data block pair) is from the public
; MSX2 Technical Handbook cassette chapter and round-trip validated against our
; own encoder; nothing here is derived from a disassembly or byte-copy of any
; reference ROM. Basis: basic/PROVENANCE.md.
; ===========================================================================

; tape_save_basic -- shared cassette tokenised-BASIC save path.
; Writes a two-block file: header block ($D3 x10 + 6-char name in CAS_WANT), then
; data block (program image TXTTAB..VARTAB-1 inclusive).
; In: CAS_WANT filled, HL past the opening quote. Clobbers everything (TAPOUT does).
; Jumps to sv_tape_err (overflow/save.asm) on TAPOON/TAPOUT failure, else returns.
; Format source: MSX2 TH cassette chapter; cas_encode.py build_cas_basic().
tape_save_basic:
                ; --- header block: TAPOON(long) + 10x$D3 + 6-char name + TAPOOF,
                ; then the data block's TAPOON(short): overflow/save.asm sv_hdr ---
                ld      a,BASIC_ID          ; $D3
                call    sv_hdr
                ; --- data block: program image + TAPOOF ------
                ; TSV_PTR = TXTTAB, TSV_END = VARTAB-1
                ld      hl,(TXTTAB)  ; program start (a cartridge program sits at TEXT+1)
                ld      (TSV_PTR),hl
                ld      hl,(VARTAB)
                dec     hl
                ld      (TSV_END),hl
tsb_data:
                ld      hl,(TSV_PTR)
                ld      a,(hl)
                call    TAPOUT
                jp      c,sv_tape_err
                ld      hl,(TSV_PTR)
                ld      de,(TSV_END)
                or      a
                sbc     hl,de
                add     hl,de               ; HL = TSV_PTR again (Z kept from sbc)
                jr      z,tsb_fin           ; cur == end -> done
                inc     hl
                ld      (TSV_PTR),hl
                jr      tsb_data
tsb_fin:
                ; A BASIC data block ends with seven $00 bytes. Measured: the reference
                ; machine's own CSAVE of the same program has 7 trailing zeros past the
                ; image (evidence/kwdrain_casbytes.out). The reference's CLOAD reads past
                ; the image for that terminator; without it the load hangs, which looks
                ; like a timing failure.
                ld      a,7
                ld      (TSV_CNT),a
tsb_tail:
                xor     a
                call    TAPOUT
                jp      c,sv_tape_err
                ld      hl,TSV_CNT
                dec     (hl)                ; TAPOUT clobbers all; reload each pass
                jr      nz,tsb_tail
                jp      TAPOOF              ; end of data block; motor off; its ret
                                            ; goes back to the REPL
