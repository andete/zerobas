; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fat-delete-body.inc — fat_delete (shared body), the last primitive-layer
; routine (docs/spec-evict-diskfile-cluster.md §11).
;
; Kept apart from basic/fat-prim-body.inc; disk/kernel.asm includes this file
; after it and uses its fat_find, fat_next_cluster and fat_write_fat_entry.
;
; Clean-room: our own code, extracted verbatim from basic/fat.asm (see that
; file's header for the full FAT12/DSKIO provenance / oracle citations).

; fat_delete — delete the file named in DISK_FCB_NAME: free its FAT cluster chain
; and mark its directory entry deleted ($E5). Mounts first. The frees dirty
; the image; the FAT goes out after the entry (img_flush).
;   out: Cy = 0 deleted; Cy = 1 not found / mount / I-O error.
; Composed from fat_find (records the entry location in FWR_DIRSEC /
; FWR_DIROFF), fat_next_cluster, and fat_write_fat_entry. Sources: Microsoft FAT
; spec — a deleted directory entry's first byte is $E5; freeing a chain writes 0
; to each of its FAT entries (in every FAT copy, done by fat_write_fat_entry).
fat_delete:
                call    fat_mount
                ret     c
                ld      hl, DISK_FCB_NAME
                call    fat_find            ; find it (FWR_DIRSEC/FWR_DIROFF)
                ret     c                   ; not found, or an I/O error
fdl_marked:
                ; --- mark the directory entry deleted ($E5) and write it back ---
                ld      de, (FWR_DIRSEC)
                push    de                  ; sector kept on the stack; the offset is added through BC
    IF DISK_BUILD
                call    rs_mbuf             ; the sector fat_find left in FAT_MBUF: no second read
    ELSE
                call    rs_dbuf             ; (fatprim_write_sector sets B / C itself)
    ENDIF
                pop     de
                ret     c
                ld      hl, (FWR_DIROFF)
    IF DISK_BUILD
                ld      bc, FAT_MBUF
                add     hl, bc
                ld      (hl), $E5           ; deleted-entry marker
                call    fws_mbuf            ; Cy from the write; a failed one leaves FAT_MBUF untagged
    ELSE
                ld      bc, FAT_DBUF
                add     hl, bc
                ld      (hl), $E5           ; deleted-entry marker
                ld      hl, FAT_DBUF
                call    fatprim_write_sector ; Cy from the write (fat-prim-body.inc)
    ENDIF
                call    nc, ffr_first       ; only then the chain freed: a refused directory write leaves
                jr      fdu_flush           ; the FAT image as it was; ret c / jp img_flush -- the freed
                                            ; chain goes out after the entry (the CF-3300's order)

; ff_free -- find the 8.3 name at HL (fat_find: FAT_FIRSTCLUS, FWR_DIRSEC / FWR_DIROFF) and free its cluster chain;
; FMAKE's over an existing file (disk/driver.asm). ffr_first frees the chain fat_find found (the deletes, after
; their directory write). Cy = 1: not found, or an I/O error. Falls into fat_free_chain.
ff_free:
                call    fat_find
                ret     c
ffr_first:                                  ; (fat_delete's and fdel_one's entry: the chain fat_find found)
                ld      hl, (FAT_FIRSTCLUS)

; fat_free_chain -- write 0 to every FAT entry of the chain from HL (in the image:
; written back by the caller's img_flush since the frees dirty the image), stopping at a
; non-data cluster. Cy = 1 on an I/O error (drive B's write-through). Separate
; from fat_delete so that disk.rom releases an OUTPUT
; channel's chain when its CLOSE fails, as the CF-3300 never commits it.
fat_free_chain:
fdl_free:
                ; stop on a non-data cluster (clus < 2, or >= $FF8 end-of-chain).
    IF DISK_BUILD
                push    hl
                call    hl_isdata           ; Cy: not 2 .. $0FF7 (disk/kernel.asm; clobbers DE)
                pop     hl
                jr      c, fdl_done
    ELSE
                ld      a, l
                and     $FE
                or      h
                jr      z, fdl_done         ; cluster 0/1 -> nothing more to free
                ld      a, h
                cp      $0F
                jr      c, fdl_isdata       ; high < $0F -> data (clus < $F00)
                ld      a, l
                cp      $F8
                jr      nc, fdl_done        ; clus >= $FF8 -> end-of-chain, stop
fdl_isdata:
    ENDIF
                push    hl                  ; save the current cluster
                call    fat_next_cluster    ; HL = next cluster (uses FSECTOR_BUF)
                ex      (sp), hl            ; [next]; HL = current cluster
                call    fwfe_zero ; FAT[current] = 0 in every FAT copy  ; free marker
                pop     hl                  ; HL = next cluster
                ret     c                   ; I/O error, CF = 1 (stack balanced)
                jr      fdl_free
fdl_done:
                or      a                   ; Cy = 0: the chain is free
                ret
