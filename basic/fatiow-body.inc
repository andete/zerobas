; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fatiow-body.inc -- fat_io_putbyte + fat_io_close, the write mirror of fatio-body.inc.
; ===========================================================================
; Assembled only under SUB_BUILD / DISK_BUILD (the IF below): in disk.rom through
; disk/kernel-hooks.asm. basic/fat.asm includes it too and assembles nothing there.
; fat_flush_data_sector binds to the real implementation beside it, a plain in-page
; call. Callers: basic/sv-bsvdisk.inc and basic/sv-diskwr.inc.
;
; CLEAN-ROOM: our own code, moved. FAT12 provenance unchanged
; (basic/PROVENANCE.md §disk DSKIO host engine).
; ===========================================================================

; fat_io_putbyte — append the byte in A to the open-for-write file.
;   in:  A = byte to write.
;   out: Cy = 0 ok; Cy = 1 = disk full / write error.
; Buffers the byte into FAT_DBUF at offset FWR_BUFLEN; when the buffer fills
; (512 bytes) it is flushed to the file's current data sector (allocating/extending
; the cluster chain as needed) and the buffer resets. FWR_BYTES accumulates the
; true byte count for fat_io_close to stamp into the directory entry. The flush's
; DSKIO clobbers all registers, so state is kept in RAM.
    IF SUB_BUILD + DISK_BUILD
fat_io_putbyte:
                ld      c, a                ; C = byte to store
                ; Flush first when the buffer is already full. A failed flush (full
                ; disk) returns before storing, so the buffer never overruns; every
                ; later call retries the flush and fails the same way.
                ld      hl, (FWR_BUFLEN)
                ld      a, h
                cp      2                   ; FWR_BUFLEN = 512 ($0200): full
                jr      c, fip_store
                push    bc                  ; the flush's DSKIO clobbers everything
                call    fat_flush_data_sector
                pop     bc
                ret     c                   ; disk full / write error: NOTHING stored
                ld      hl, 0
                ld      (FWR_BUFLEN), hl    ; buffer drained
fip_store:
                ; `FAT_DBUF`, never `FSECTOR_BUF`: in main and sub the two names are one
                ; address, but in disk.rom `FSECTOR_BUF` resolves to main's buffer while
                ; the flush writes FAT_DBUF.
    IF DISK_BUILD
                call    hl_plus_dbuf        ; HL = FAT_DBUF + FWR_BUFLEN (disk/pageenv.asm)
    ELSE
                ld      de, FAT_DBUF        ; per-ROM; see the note above
                add     hl, de              ; HL = FAT_DBUF + FWR_BUFLEN
    ENDIF
                ld      (hl), c             ; store the byte
                ; advance buffered length and total byte count by 1.
                ld      hl, (FWR_BUFLEN)
                inc     hl
                ld      (FWR_BUFLEN), hl
                ; FWR_BYTES += 1, 4-byte little-endian (inline)
                ld      hl, FWR_BYTES
    IF DISK_BUILD
                ; A carry ripples only while a byte wraps to 0. Cy is already 0 here and
                ; nothing below changes it: the `add hl, de` above made FAT_DBUF +
                ; FWR_BUFLEN with FWR_BUFLEN < 512 (asserted), and `inc (hl)` leaves Cy
                ; alone. A is no result (disk_putbyte tests Cy only).
      IF FAT_DBUF + $01FF > $FFFF
                db      FIP_STORE_NEEDS_THE_ADD_TO_LEAVE_CY_0
      ENDIF
                inc     (hl)
                ret     nz
                inc     hl
                inc     (hl)
                ret     nz
                inc     hl
                inc     (hl)
                ret     nz
                inc     hl
                inc     (hl)
                ret                         ; Cy = 0 success
    ELSE
                ld      a, (hl)
                add     a, 1
                ld      (hl), a
                inc     hl
                ld      a, (hl)
                adc     a, 0
                ld      (hl), a
                inc     hl
                ld      a, (hl)
                adc     a, 0
                ld      (hl), a
                inc     hl
                ld      a, (hl)
                adc     a, 0
                ld      (hl), a
                or      a                   ; Cy = 0 success
                ret
    ENDIF

; fat_io_close — finish a sequential-write file durably.
;   out: Cy = 0 ok; Cy = 1 = I/O error.
; Flushes a buffered partial final sector (FWR_BUFLEN > 0), then rewrites the
; directory entry with the true byte count and first cluster.
fat_io_close:
                ld      hl, (FWR_BUFLEN)
                ld      a, h
                or      l
                jr      z, fic_dir          ; nothing buffered
                call    fat_flush_data_sector
                ret     c
fic_dir:
                jp      fat_dir_update      ; tail: write true size + first cluster
    ENDIF
