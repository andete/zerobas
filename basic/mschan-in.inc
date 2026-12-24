; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; mschan-in.inc -- a disk input file's byte, look-ahead, EOF, LOF and LOC on MS-BASIC's channel hooks, for the
; live channel (FCH_ACTIVE). Included by basic/field.asm, in the pad in front of a pin.
; CLEAN-ROOM: own code; the hooks' registers and frames are this project's measurements
; (docs/archive/disk/disk-basic-hooks.md), the cells' addresses the MSX2 Technical Handbook's.

; fat_io_seqbyte is the ARL_GETBYTE source for a disk file open FOR INPUT (INPUT #, LINE INPUT #, INPUT$);
; fat_io_eof is EOF()'s answer. All guard IX: EOF() and INPUT$ run inside the evaluator, whose token cursor it
; is, and a hook is a CALLF (which also returns DI).
; din_call, by the op in A:
;   0, 1  the next byte, H.INDS in BASIC's frame (HL = the block; BASIC's HL, DE, BC pushed, which the handler
;         returns): A = the byte, CF clear; at the end A = $1A, CF set.
;   2     the next byte, not taken: INDS, then H.BAKU gives it back (C = the byte, HL = the block). BAKU returns
;         8 bytes past its return address, where BASIC's code for other devices is; the 8 NOPs make the claimed
;         and the unclaimed return the same. The NMS 1200's handler drops the return word and jumps to
;         MS-BASIC's own address past its BAKU call, $6E41 (evidence/AE_nmscalbas_ref.out): main pins a
;         `jp din_bk` there.
;   4, 6, 8  EOF, LOF, LOC: H.EOF / H.LOF / H.LOC with HL = the block. The handler drops its return word and
;         returns to the next: DAC = the value (EOF -1 or 0, VALTYP 2; LOF and LOC doubles, VALTYP 8).
; Evidence: docs/archive/disk/disk-basic-hooks.md, "How a channel handler returns"; evidence/AE_bakuexit_ref.out.
fat_io_seqbyte:
                xor     a                   ; op 0: the next byte
din_call:
                push    ix
                push    af                  ; [the op]
                ld      a,(FCH_ACTIVE)
                call    ms_blk              ; HL = the file's block
                pop     af
                ld      b,a
                call    blk_ext
                jp      c,ext_in
                cp      4
                jr      nc,din_len
                push    af                  ; [the op]
                ld      bc,din_byte
                push    bc                  ; where INDS returns
                push    hl                  ; BASIC's HL, DE, BC: HL comes back as the block
                push    de
                push    bc
                call    H_INDS              ; A = the byte, CF = the end
din_byte:
                pop     bc                  ; B = the op (pop keeps the flags)
                jr      c,din_out           ; the end: nothing to give back
                bit     1,b
                jr      z,din_out           ; 0 / 1: the byte is taken
                ld      c,a
                call    H_BAKU
                ds      8, $00              ; NOPs: the handler returns past them
din_bk:                                     ; ...or, the NMS 1200's, to $6E41, which jumps here
                ld      a,c
                or      a                   ; CF clear
                jr      din_out
