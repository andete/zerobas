; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fatiocreate-body.inc -- fat_io_create (the sequential FAT12 WRITE open).
; ===========================================================================
; Only disk.rom assembles this body. It is the write mirror of fatio-body.inc
; (the read cursor; sub/bload.asm no longer includes either), extracted verbatim from
; basic/fat.asm; fat.asm still includes it at its original position.
;
; The body assembles only under SUB_BUILD / DISK_BUILD; in main, fat_io_create
; is a stub in basic/fat.asm's shim block (DISKOP_SEL_FAT_IO_CREATE, fatprim
; row 23, served by sub/save.asm's t_fat_io_create). Here fat_mount and
; fat_dir_create bind to the real implementations in sub/fatprim.asm, so the
; calls are plain in-page calls.
;
; CLEAN-ROOM: our own code, moved. FAT12 provenance unchanged
; (basic/PROVENANCE.md §disk DSKIO host engine).
; ===========================================================================

; fat_io_create — create (truncate-or-make) the file named in DISK_FCB_NAME for
; sequential WRITE from offset 0.
;   out: Cy = 0 created (stream ready); Cy = 1 = mount / dir-full / I/O error.
; Mounts, makes/reuses a root-dir slot (fat_dir_create), and resets the write
; iterator: no cluster yet, empty buffer, zero bytes. The first cluster is
; allocated lazily on the first flush.
    IF SUB_BUILD + DISK_BUILD
fat_io_create:
                ; Reset the write state before the mount and the directory
                ; entry, so a failed create (empty drive, write-protected disk)
                ; leaves no stale cells for a caller whose error path resumes.
                ; Neither fat_mount nor fat_dir_create touches these cells.
                call    wr_reset            ; (disk/kernel.asm; the disk build's FWR_* = BDOS_WR*)
                ; The LOF field too (docs/spec-basic-lof-size-field.md §4a).
                ; FAT_FILESIZE is written only by fat_find, when a file is
                ; found, so a created channel would report the previous
                ; tenant's leftovers (measured at 26 and at 2048,
                ; docs/lof-cf3300-characterization.md §2). A created file is 0
                ; bytes until CLOSE stamps the directory, and the reference agrees
                ; (0, and still 0 after a PRINT #). All four bytes are cleared.
                ld      (FAT_FILESIZE), hl
                ld      (FAT_FILESIZE + 2), hl
                call    fat_mount
                ret     c
                ld      hl, DISK_FCB_NAME
                jp      fat_dir_create      ; tail: Cy = 0 created, 1 = dir full / I-O
    ENDIF
