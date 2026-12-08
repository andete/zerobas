; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sv-bsvdisk.inc -- BSAVE's DISK write engine (bsv_open .. bsv_data, disk_putword).
; ===========================================================================
; Included by disk.rom alone, reached through H_FOPEN with FOPEN_SEL_BSAVE ->
; hk_dpload -> hk_dpbsave, which shares hk_dpsave's prologue and unwind. The
; CF-3300's BSAVE enters $FE5D exactly once, never $FE71, and claims no cell per byte (measured), so the whole write
; (create, fit verdict, 7-byte header, data, close) is one crossing. Main keeps
; the parse (basic/save.asm do_bsave) and the diskless / device dispatch; every
; value crosses in its RAM home (DISK_FCB_NAME, CURPTR, DSV_END, EXECPTR,
; VRAM_FLAG).
;
; Uses disk.rom's own fat_io_create / fat_io_putbyte / fat_io_close and fat_fits,
; as hk_dpsave does. `sv_load_error` is disk.rom's: DISKOP_STATUS := 3 and an
; unwind to hk_dpsave's frame from any depth, so the first failure ends the write
; and main's disk_error raises the mapped code once. Why the SAVE-family write
; engines are not in main page 1: docs/decision-fund-time-and-t5.md.
;
; CLEAN-ROOM: our own code, moved. Cassette/disk format provenance unchanged
; (basic/PROVENANCE.md).
; ===========================================================================

; disk_putword -- write the 16-bit little-endian word stored at RAM address HL out
; through disk_putbyte (low byte then high byte). disk_putbyte clobbers HL, so the
; source address is kept in DSV_PTR (free during the BSAVE header) and reloaded for
; the high byte.
;   in:  HL = address of a 2-byte LE word in page-3 RAM.
;   out: both bytes appended to the write stream. Clobbers all (via disk_putbyte).
; Evidence: scratchpad/bsave_hook_run.out, tools/gen_resident_abi.py.
disk_putword:
                ld      (DSV_PTR),hl        ; remember the word's address
                ld      a,(hl)              ; low byte
                call    disk_putbyte
                ld      hl,(DSV_PTR)        ; reload (disk_putbyte clobbered HL)
                inc     hl
                ld      a,(hl)              ; high byte
                jp      disk_putbyte        ; tail call: its error path resets SP (sv_load_error)

bsv_open:
                ; --- create the file and set the DTA -----------------------
                call    disk_write_begin    ; require DISKSLOT_OK; Set-DTA; Create
                ; --- does the whole image fit? ----------------------------
                ; Measured on the CF-3300: when it does not, the header is written, the
                ; data block is refused whole (no partial data, no second cluster even
                ; with two free), and the file is closed -- a Ctrl-Z after the header,
                ; size 8, one cluster, then 66. Streaming on until the disk filled left a
                ; lost cluster (an allocated chain no entry points at), so count first
                ; (fat_fits, shared with tokenised SAVE).
                ; Evidence: scratchpad/bsvfull_stamp.out.
                ld      hl,(DSV_END)
                ld      de,(CURPTR)
                or      a
                sbc     hl,de               ; HL = length - 1
                ld      de,7
                add     hl,de               ; HL = header + length - 1, CF = bit 16
                call    fat_fits            ; A = 0 fits, $FF does not
                push    af                  ; the verdict, across the header writes
                ; --- 7-byte header: $FE start(LE) end(LE) exec(LE) ----------
                ; disk_putbyte clobbers all registers (its CALSLT may flush a record),
                ; so each 16-bit field goes via disk_putword, which reloads the word
                ; from its RAM home for the high byte.
                ld      a,BSAVE_DISK_ID     ; $FE
                call    disk_putbyte
                ld      hl,CURPTR           ; start (LE)
                call    disk_putword
                ld      hl,DSV_END          ; end (LE)
                call    disk_putword
                ld      hl,EXECPTR          ; exec (LE)
                call    disk_putword
                pop     af
                or      a
                jr      nz,bsv_full         ; the block cannot fit
                ; --- data bytes [start..end] inclusive, RAM or VRAM --------
                ; With ",S" (VRAM_FLAG) start/end are VRAM addresses and each byte is
                ; fetched via RDVRM ($004A) instead of a RAM read.
bsv_data:
                ld      hl,(CURPTR)
                ld      a,(VRAM_FLAG)
                or      a
                jr      z,bsv_data_ram
                call    RDVRM               ; HL=CURPTR (VRAM addr) -> A
                jr      bsv_data_put
bsv_data_ram:
                ld      a,(hl)              ; HL=CURPTR (RAM addr) -> A
bsv_data_put:
                call    disk_putbyte
                ld      hl,(CURPTR)
                ld      de,(DSV_END)
                or      a                   ; one 16-bit compare, HL kept for the advance
                sbc     hl,de               
                add     hl,de               ; (16-bit add: Z stays the sbc's)
                jp      z,disk_write_end    ; cur == end -> last byte written: flush +
                                            ; Close + back to the prompt
                inc     hl                  ; HL = CURPTR still
                ld      (CURPTR),hl
                jr      bsv_data
; bsv_full -- the CF-3300's refusal: close the file as it stands (its CLOSE adds
; the Ctrl-Z; the successful path does not -- a 263 B BSAVE is 263 B there), then
; 66. A close that cannot even place the header (no free cluster at all) fails
; with the allocator's own 66 pending.
bsv_full:
                ld      a,$1A
                call    disk_putbyte
; sav_full -- tokenised SAVE's Disk full (basic/sv-savdisk.inc) shares this tail:
; the marker alone closed, stamped, then 66.
sav_full:
                call    fat_io_close        ; header + Ctrl-Z, stamped
                jr      c,sf_x              ; its code is already pending
                ld      a,66                ; Disk full
                ld      (DISKOP_ERR),a
sf_x:
                jp      sv_load_error
