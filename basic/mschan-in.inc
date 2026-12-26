; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; mschan-in.inc -- a byte from a disk's or a cartridge's file (file_unget, basic/fileitem.asm, gives one back). Included by basic/field.asm, in the pad
; in front of a pin.
; CLEAN-ROOM: own code; the hooks' registers and frames are this project's measurements
; (docs/archive/disk/disk-basic-hooks.md), the cells' addresses the MSX2 Technical Handbook's.

; fat_io_seqbyte -- the next byte of the file whose block is at HL: A, CF clear; at the end A = $1A, CF set. A disk's: H.INDS in
; BASIC's frame, HL = the block; BASIC's HL, DE and BC pushed, which the handler takes off when it returns past our call.
fat_io_seqbyte:
                ld      a,8
                call    blk_ext
                jp      c,ext_call
                call    din_inds
                ei                          ; a hook is a CALLF
                ret
din_inds:
                push    hl
                push    de
                push    bc
                call    H_INDS
                jp      err_illegal          ; nobody there
