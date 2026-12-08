; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sv-diskwr.inc -- the sequential DISK write helpers disk_write_begin and disk_write_end
; (included by disk/kernel.asm).
; ===========================================================================
; Clean-room: zerobas's own code, built on this project's own FAT12 engine over
; the STANDARD $4010 DSKIO entry -- the public FAT12 format, no disk-ROM
; internals. Nothing here is derived from a disassembly or byte-copy of any
; reference ROM. Basis: basic/PROVENANCE.md.
; ===========================================================================

; Sequential disk write helpers over the FAT12 engine and the standard $4010 DSKIO entry
; (basic/fat.asm); disk-ROM independent, not the private bdos_entry. disk_write_begin
; creates a fresh file, disk_putbyte appends one byte (the engine buffers 512-byte
; sectors and flushes whole ones), disk_write_end flushes the partial final sector and
; stamps the directory size. The engine tracks exact byte counts, so SAVE/BSAVE
; produce byte-exact images (no 128-byte record padding).

; disk_write_begin -- require a recorded disk-ROM slot, then create (truncate or make)
; the file named in DISK_FCB_NAME and arm the sequential-write iterator.
; On any failure jumps to sv_load_error (does not return).
;
; No write rollback: fat_io_create stamps the directory entry up front. If a later
; disk_putbyte/disk_write_end fails mid-stream (disk full / write error), the error
; path jumps to sv_load_error without fat_io_close, leaving a zero-length or partial
; file with an un-stamped size/first-cluster. A failed SAVE just needs re-issuing.
disk_write_begin:
                ld      a,(DISKSLOT_OK)
                or      a
                jr      z,sv_load_error
                call    fat_io_create       ; mount + dir-create + reset write state
                jr      c,sv_load_error     ; disk full / dir full / write protect / I-O
                jp      f0_fill             ; FCB #0, as the CF-3300 (disk/fat.asm)

; disk_putword (the BSAVE header's word writer) lives in basic/sv-bsvdisk.inc beside
; its only caller; only disk.rom includes sv-bsvdisk.inc (docs/spec-rom-region-rebalance-r1.md
; A3, docs/rom-region-structure-review.md §0.1, §4).

; disk_putbyte -- append the byte in A to the open-for-write file via the FAT12 engine.
; On a write error jumps to sv_load_error.
;   in:  A = byte to write.
;   out: byte appended. Clobbers all (CALSLT clobbers everything across a sector
;        flush's DSKIO; the engine keeps its state in RAM).
; (defined in disk/kernel.asm)

; disk_write_end -- flush the buffered partial final sector and stamp the directory
; entry with the true byte count + first cluster (fat_io_close). On a write error
; jumps to sv_load_error. Returns to the caller's caller (the REPL) on success.
disk_write_end:
                call    fat_io_close        ; the last sector, the entry, then the FAT
                jr      c,sv_load_error
                ret                         ; back to the prompt
