; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; OUTPUT and INPUT file channels.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== an OUTPUT channel is an MSX-DOS FCB, in this ROM ==
; disk/docs/disk-code-home.md §3. The CF-3300's channel is a record-size-1 MSX-DOS FCB moved by
; 256 B block I/O: the FCB changes only at record boundaries, block+6 is the byte position and the
; record is at block+9. Ours has the same shape:
;   row  = DSK_ENGTAB + ch * FCH_STATESZ, a per-channel engine row a DOUT_MODE channel does not
;          otherwise use. +0..36 the FCB (RS = 1, so the random record +33..35 is the committed byte count).
;   block+6 = the position in the record; block+9.. = the record.
; A full record is written at once, so the FCB's size (LOF) moves at byte 256, 512, ... and a full
; disk fails PRINT# at the record that does not fit. The writer is the engine's
; fat_flush_data_sector (allocate, link, write), with the channel's write cursor kept in the row
; between records. The directory is written once, at CLOSE.
; Reached from MS-BASIC's H.NULO (OPEN, SAVE ,A), H.FILO (a byte) and H.NTFL (CLOSE), the block's FCB row
; found by ms_row.
; The clusters live in the FCB, as the CF-3300 keeps them while writing (measured): +26 the first
; cluster, +28 the last (the one being filled), +30 its index in the chain; the sector in it is
; derived from the random record (dwr_secidx).
; Evidence: scratchpad/AE_bfiles_fcb.out, scratchpad/s10b_wip_measure.out.
DOUT_FIRST      equ     26              ; the file's first cluster (0 = none yet)
DOUT_CLUS       equ     28              ; the cluster being filled; +30 = its index in the chain
; Interrupts are on at entry (`ei`). The driver restores the caller's state around each sector op,
; so the keyboard is scanned between sector ops. Safe: the ISR is page 0's, and htimi_guard skips
; the timer work while page 1 is not BASIC.


; dout_ix -- A = the channel: HL = IX = its row. Clobbers A, DE.
dout_ix:
                call    dout_row
                push    hl
                pop     ix
                ret

; dout_pos -- HL = &block+6, the record position. IX = the row. Clobbers A.
dout_pos:
                call    dout_blk
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ret
; dout_blk -- HL = &block+0, the channel block's MODE byte (2 OUTPUT, 4 RANDOM). IX = the row.
; The block is the word at FILTAB + 2*n, n the row's own channel (not FCH_ACTIVE: FIELD / GET / PUT
; / the open check address other channels' rows). Clobbers A only: DE is saved because callers
; (din_fetch) keep DE across dout_pos / rnd_rec.
dout_blk:
                push    de
                push    ix
                pop     hl
                ld      de, SLOT6_CTRL      ; CTRL's slot 6 (dout_row_b) is channel 6
                or      a
                sbc     hl, de
                ld      a, 6
                jr      z, dbk_have
                call    dout_slot0
                ex      de, hl              ; DE = slot 0
                push    ix
                pop     hl
                or      a
                sbc     hl, de              ; HL = the slot's offset from slot 0: channel x 37
                ld      de, 37
                xor     a                   ; (CF = 0 here and at every loop-back)
dbk_ch:
                sbc     hl, de
                inc     a
                jr      nc, dbk_ch          ; A = its channel + 1
                dec     a
dbk_have:
                add     a, a
                ld      e, a
                ld      d, 0
                ld      hl, (FILTAB)
                add     hl, de
                ld      a, (hl)
                inc     hl
                ld      h, (hl)
                ld      l, a
                pop     de
                ret

; dop_link -- link the FCB's block (dout_blk): +1..+2 := the FCB, as the CF-3300 does, and +5..+8 := 0
; (the position is +6). IX = the FCB. Clobbers A, B, DE, HL.
dop_link:
                call    dout_blk            ; HL = the 265 B block
                push    ix
                pop     de
                inc     hl
                call    st_de               ; block +1..+2 := the FCB
                call    dout_pos
                dec     hl                  ; +5 .. +8 := 0, the position (+6) among them: BASIC reads +8 for
                ld      b, 4                ; the file's column (PRINT #'s commas and TAB), and the reference's
dlk_z:                                      ; open clears all four in every mode
                ld      (hl), 0
                inc     hl
                djnz    dlk_z
                ret



; hkf_pat -- FILES's pattern, or NONE. A pattern holding only blanks and an optional `A:` / `B:`
; lists the whole disk on the CF-3300 (`FILES " "`, `"A:"`, `"a:"`, `"A: "`), where the shared name
; builder (pdfcb) answers Bad file name; `FILES ""` is 56 there and `"Q:"` is 62. The builder's own
; rejection stays right for KILL / LOAD / SAVE.
; out: FILES_HASPAT 0 (list all) or 1 with DISK_FCB_NAME built.
; Evidence: probes/disk/disk_probe_filesbare.py.
hkf_pat:
                ld      a,(hl)              ; HL = the name in SECTOR_BUF, `"`-closed (fb_fstr)
                cp      '"'
                jr      z,hkp_name          ; "" -> the builder's 56, as there
                call    hkp_sp              ; leading blanks; A = (HL)
                and     $DF                 ; upper-case a letter
                cp      'A'
                jr      z,hkp_drv
                cp      'B'
                jr      nz,hkp_end
hkp_drv:
                sub     'A'-1               ; 1 A:, 2 B: (a name instead: pdfcb rewrites it)
                ld      (DK_FCB_DRV),a
                inc     hl
                ld      a,(hl)
                cp      ':'
                jr      nz,hkp_name         ; `AB.TXT`: a name, not a drive
                inc     hl
                call    hkp_sp
hkp_end:
                ld      a,(hl)
                cp      '"'
                ret     z                   ; nothing left: list it all (HASPAT 0)
hkp_name:
                ld      hl,SECTOR_BUF       ; the whole name again (the drive too)
                call    fb_parse            ; -> DISK_FCB_NAME (8.3 wildcard); CF = malformed
                jp      c,fbf_bad           ; 56
                ld      a,1
                ld      (FILES_HASPAT),a
                ret
; hkp_sp -- out: A = (HL), the first non-blank. An alias of skip_sp (disk/fat.asm), the same code.
hkp_sp          equ     skip_sp

; df_first -- FILES's screen listing starts on a fresh row: after `PRINT "AB";` the CF-3300 puts the
; first name under AB, not beside it. Only before the first entry (DISKOP_STATUS still 0); after
; each later one df_emit's end-of-row test has left the cursor at column 0 or with room. Sets
; DISKOP_STATUS = 1 (at least one entry matched). HL (the entry) survives: df_out preserves it.
; Evidence: probes/disk/disk_probe_filesnl.py.
df_first:
                ld      a,(DISKOP_STATUS)
                or      a
                ret     nz                  ; not the first entry
                inc     a
                ld      (DISKOP_STATUS),a   ; at least one entry matched
                call    op_lfiles
                ret     z                   ; the printer keeps its own head rule
                ld      a,(CSRX)
                dec     a                   ; 0-based column
                ret     z                   ; already at the start of a row
                jp      df_crlf             ; mid-row -> a new line first


; dout_put -- store A in the record at the position; write the record when it is full. The position has
; already wrapped to 0 when that write runs, so a full record whose write fails is dropped and the next
; PRINT# starts a fresh one, as the CF-3300. IX = the row. Raises on a failed write (never returns then).
dout_put:
                push    af
                call    dout_pos
                ld      e,(hl)              ; E = the position
                inc     (hl)                ; Z iff the record is now full
                pop     bc                  ; B = the byte
                push    af                  ; [the full flag]
                ld      d,0
                inc     hl
                inc     hl
                inc     hl                  ; HL = the record
                add     hl,de
                ld      (hl),b
                pop     af
                ret     nz
                ld      hl,256              ; falls into dout_write

; dout_write -- write the record, all 256 B of it, as the CF-3300 writes its record buffer; HL (1..256) is
; its fill, what the random record advances by. The record sits at the random record (FCB +33, a byte
; offset: RS = 1), a whole number of records, so it is one half of a 512 B sector: the first half when its
; bit 8 is 0. The write cursor (+28 the cluster, +26 the first) goes into FWR_* for fat_flush_data_sector,
; which allocates and links a cluster when one is needed and writes FAT_DBUF; a second half re-reads its
; sector first. On success: random record += HL, size := max(size, random record), the CF-3300's LOF; out
; A = 0, CF = 0. On failure raise what is pending (66 from fac_full, or a DSKIO code). IX = the row (kept).
dout_write:
                push    hl                  ; [the count]
                ld      l,(ix+DOUT_CLUS)
                ld      h,(ix+DOUT_CLUS+1)
                ld      (FWR_CLUS),hl
                call    ix_fwr_first
                call    dwr_secidx          ; A = the sector in the cluster, from the random record
                ld      (FWR_SECIDX),a
                ld      de,FAT_DBUF
                bit     0,(ix+34)           ; offset bit 8: the sector's second half?
                jr      z,dwr_copy
                call    dout_secread        ; its first half, as written
                jp      c,dwr_fail
                ld      de,FAT_DBUF+256
dwr_copy:
                call    rnd_rec             ; HL = the record (dout_pos +3)
                ; the whole 256 B record goes to the sector, whatever its fill: the CF-3300 writes its
                ; record buffer entire (APPEND to an exact 256 multiple keeps the reloaded bytes past the
                ; new ones); the count moves the random record and the size only
                ld      bc,256
                ldir
                ld      hl,-FAT_DBUF
                add     hl,de               ; 256, or 512 with the first half
                ld      (FWR_BUFLEN),hl
                call    fat_flush_data_sector
                pop     bc                  ; BC = the count
                jp      c,dwr_fail
                ld      hl,(FWR_CLUS)
                ld      e,(ix+DOUT_CLUS)
                ld      d,(ix+DOUT_CLUS+1)
                ld      a,d
                or      e
                jr      z,dk_clus           ; the first cluster: its index stays 0 (CF = 0 from the or e)
                sbc     hl,de
                add     hl,de
                jr      z,dk_clus           ; the same cluster
                inc     (ix+30)             ; a new one: its index moves on (+30)
                jr      nz,dk_clus
                inc     (ix+31)
dk_clus:
                call    set_c28
                ld      hl,(FWR_FIRST)
                call    set_hl_first
                call    get_rr
                add     hl,bc
                call    set_rr              ; the random record (64 KB max: the size's high word stays 0)
dwr_szcmp:                                  ; (wrrnd_extend's compare too: HL = the new size)
                ld      e, (ix+16)
                ld      d, (ix+17)
                ex      de, hl
                or      a
                sbc     hl, de              ; size - random record
                jr      nc, dwr_lof         ; the size already reaches it
                ld      (ix+16), e
                ld      (ix+17), d          ; size := the random record
dwr_lof:
                xor     a                   ; A = 0, CF = 0
                ret

; dout_secread -- FAT_DBUF := the sector at (FWR_CLUS, FWR_SECIDX). Cy = I/O error. The address
; arithmetic is clus_sec, shared with the random record engine's chain walk (frnd_locate).
dout_secread:
                call    fwr_sec             ; DE = the sector
                jp      rs_dbuf
; fwr_sec -- DE = the absolute sector of the write cursor (FWR_CLUS / FWR_SECIDX); falls into
; clus_sec. Also entered by ffds_haveclus (basic/fat-prim-body.inc, disk.rom).
fwr_sec:
                ld      hl, (FWR_CLUS)
                ld      a, (FWR_SECIDX)
; clus_sec -- DE = the absolute sector of sector A of cluster HL:
; FIRSTDATA + (cluster - 2) * secPerClus + A. Clobbers A, B, HL.
clus_sec:
                dec     hl
                dec     hl
                ex      de, hl              ; DE = cluster - 2 (a data cluster is >= 2)
                ld      l, a
                ld      h, 0                ; HL = the sector in the cluster
                ld      a, (FAT_SECPERCLUS)
                ld      b, a
cs_mul:
                add     hl, de
                djnz    cs_mul              ; + (cluster - 2) * secPerClus
                ld      de, (FAT_FIRSTDATA)
                add     hl, de
                ex      de, hl
                ret


; wrblk_fcbstate -- WRBLK's per-call state from the FCB instead of a mount and a find. The geometry
; is mounted only when mnt_if says so (never read, or drive A's image invalidated since: img_inval);
; FAT_FIRSTCLUS from +26,
; FAT_FILESIZE from +16..19 (wrblk_fcb_keep writes both after every call); and the directory entry
; for fat_dir_update from +25, the root index -- sector FIRSTROOT + index / 16, offset (index mod
; 16) x 32.
;   in: IX = the FCB copy; out: CF = the mount failed
wrblk_fcbstate:
                call    mnt_if
                ret     c
                call    fcb_fatst           ; the chain and the size, from the FCB
                call    root_pos_ix         ; the entry's root index (ix+25)
                ld      (BDOS_DIRSEC), de
                ld      (BDOS_DIROFF), hl
                or      a                   ; CF clear
                ret
; dwr_fail -- a record write failed. SAVE ,A's file (FCB #0) on a full disk keeps what is already on it:
; the CF-3300 stamps the file with the records that fit (measured), from FCB #0, whose size is the records
; written. Any other failure raises with the chain kept: the file is still open.
; Evidence: scratchpad/savefull_run.out.
dwr_fail:
                ld      a,(DISKOP_ERR)
                cp      66
                jp      nz,ms_bl_io
                call    dout_slot0
                push    ix
                pop     de
                or      a
                sbc     hl,de
                jp      nz,ms_bl_io        ; a numbered file
                call    hcc_entry           ; its successful DSKIO cleared the code
                ld      a,66
                jp      hk_err_exit

; hcc_entry -- the directory entry of the file the FCB at IX holds: +25 the root index (dout_dirpos) ->
; FWR_DIRSEC / DIROFF, +26 the first cluster -> FWR_FIRST, then the size (+16..19) and fat_dir_update
; (close_size_upd; it dates the entry as the CF-3300 dates a written file). CF = a failed write, A $FF.
hcc_entry:
                call    root_pos_ix
                ld      (FWR_DIRSEC),de
                ld      (FWR_DIROFF),hl
                call    ix_fwr_first
                push    ix
                pop     hl
; close_size_upd -- HL = the channel (the size at +16..19 as in an FCB): out CF = fat_dir_update failed
; (A = $FF), else A = $00.
close_size_upd:
                ld      de,16
                add     hl,de
                call    to_wrbytes
                call    fat_dir_update      ; write true size + first cluster
                sbc     a,a                 ; A = $00 success / $FF failure
                ret

; ix_fwr_first -- FWR_FIRST := the row's DOUT_FIRST (HL = it).
ix_fwr_first:
                ld      l,(ix+DOUT_FIRST)
                ld      h,(ix+DOUT_FIRST+1)
                ld      (FWR_FIRST),hl
                ret
root_pos_ix:
                ld      a, (ix+25)
root_pos:
                push    af
                rrca
                rrca
                rrca
                rrca
                and     $0F                 ; A = index / 16
                ld      e, a
                ld      d, 0
                ld      hl, (FAT_FIRSTROOT)
                add     hl, de
                ex      de, hl              ; DE = the entry's sector
                pop     af
                and     $0F
                ld      l, a
                ld      h, 0
                jp      hl_x32            ; HL = (index mod 16) x 32 (tail call)
; dta_rec / dta_chunk -- SECTOR_BUF + HL := RECSIZE (dta_rec) or BC (dta_chunk) bytes from the DTA
; (BDOS_DTA). Out: HL / DE past the source / the destination, BC = 0.
; The copy goes through P1_BLIT (page 1 = RAM): a plain LDIR would read a DTA in $4000-$7FFF from
; this ROM in page 1, not the caller's bytes.
; CLEAN-ROOM: our own code and the typed COPY's disk image against the CF-3300's.
; Evidence: scratchpad/AE_bigcopy32_new.out.
dta_rec:
                ld      bc, RECSIZE
dta_chunk:
                call    hl_plus_dbuf        ; HL += SECTOR_BUF
                ex      de, hl              ; DE = SECTOR_BUF + HL
                ld      hl, (BDOS_DTA)      ; HL = the caller's bytes
                jp      P1_BLIT             ; LDIR with page 1 = RAM; HL / DE past, BC = 0

; ms_nulo -- H.NULO, an open: HL = the block, A = the device, E = the mode, FILNAM = the name. The block is
; filled as MS-BASIC's (+0 the mode, +1/+2 the FCB, +3 the byte read ahead, +4 the device, +6 the position) and
; PTRFIL := the block; back to BASIC with HL = the word BASIC pushed (its text). Mode 1 (OPEN FOR INPUT, LOAD,
; MERGE): the file read one byte ahead, B = that byte, DE = the length. Mode 2 (OPEN FOR OUTPUT, SAVE ,A) and
; $80 (SAVE): the file made or truncated. Mode 4 (random): the file kept, or made when missing; its record
; length is H.NOFO's LEN=. The record (+9) is not touched: the CF-3300 leaves it as RAM held. Mode 8 (APPEND): the file's last record re-loaded, the position on its Ctrl-Z; the
; block's mode is 2 after it, as on the reference. Other modes are not taken yet: a plain return leaves them to
; BASIC.
; Evidence: scratchpad/AE_filo_ref.out, scratchpad/AE_append_ref.out.
ms_nulo:
                ld      b,a
                ld      a,e
                cp      1
                jr      z,msn_go
                cp      2
                jr      z,msn_go
                cp      $80                 ; SAVE (tokenised), written by ms_bins
                jr      z,msn_go
                cp      4                   ; random
                jr      z,msn_go
                cp      8
                ret     nz
                ld      a,2
msn_go:
                call    msn_open
                ld      iy,6
                jp      ch_drophl
; msn_open -- ms_nulo's open, callable: HL = the block, B = the device, A = the mode it gets (1, 2, $80, 4),
; E = the mode asked (8 for APPEND). Out: PTRFIL = the block, IX = its FCB row; mode 1: B = the first byte,
; DE = the length. Raises on a failure.
msn_open:
                ei
                ld      (PTRFIL),hl
                ld      (hl),a              ; +0: the mode
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      (hl),b              ; +4: the device
                push    de                  ; [E = the mode asked]
                call    dc_ok               ; only this open's failure is pending
                ld      hl,FILNAM
                ld      de,DISK_FCB_NAME
                call    ldir_11
                ld      hl,(PTRFIL)
                call    ms_row              ; IX = the block's FCB row
                call    dop_fill            ; drive, name, +12.. zero, RS = 1
                call    dop_link            ; +1/+2 := the FCB, +5..+8 := 0
                call    fat_mount
                pop     de
                jp      c,ms_bl_io
                ld      a,e
                dec     a
                jr      z,msn_in
                cp      8-1
                jr      z,msn_ap
                cp      4-1
                jr      nz,msn_out          ; 2 or $80
                ld      hl,(PTRFIL)         ; random: the file's LEN (NOFO's) kept by file number
                call    ms_chn
                ld      de,FCH_RECLENS
                call    rnd_tab
                ld      de,(GP_RECLEN)
                ld      (hl),e
                inc     hl
                ld      (hl),d
                call    ff_name
                jr      c,msn_out           ; a new file: made as an output one; an old one is kept
                call    set_first
                call    hfr_copy            ; LOF
                jr      msn_made
msn_ap:
                call    ff_name             ; APPEND: the file must exist
                ld      a,53                ; File not found
                jp      c,hk_err_exit
                call    msn_app
                jr      msn_made
msn_out:
                push    ix
                pop     hl
                inc     hl
                call    fat_dir_create      ; HL = the 8.3 name; make or truncate
                jp      c,ms_bl_io
msn_made:
                jr      dout_dirpos         ; +25: the entry, for CLOSE's stamp
msn_in:
                call    ff_name
                ld      a,53                ; File not found
                jp      c,hk_err_exit
                call    din_open            ; +3 := the first byte
                call    din_held
                ld      b,(hl)
                ld      a,b
                inc     hl
                inc     hl
                inc     hl
                inc     hl                  ; +7
                inc     a                   ; a tokenised file's $FF marker:
                jr      nz,msn_txt
                ld      (hl),$80            ; +7 := $80, which sends BASIC's LOAD to H.BINL
msn_txt:
                ld      de,(FAT_FILESIZE)
                ret

; ms_filo -- H.FILO, one byte to an output file: HL = the block = PTRFIL; the byte is the high half of the
; word BASIC pushed with AF (slot 1). Out: A = the byte, BC / DE / HL as BASIC pushed them (slots 2..4).
; Raises on a failed record write.
; Evidence: scratchpad/AE_filo_ref.out.
ms_filo:
                ei                          ; a full record is sector I/O
                ld      iy,10
                call    chd_top             ; IX = past slot 4
                ld      a,(ix-7)            ; slot 1's high byte: the byte
                push    af
                call    ms_row
                pop     af
                push    af
                call    dout_put
                pop     af
                ld      iy,10
                jr      ch_dropall

; dout_dirpos -- the root index of the entry fat_dir_create / fat_find just located (FWR_DIRSEC/FWR_DIROFF)
; into the FCB's +25, for CLOSE, where the CF-3300 keeps it (measured).
dout_dirpos:
                call    dir_index_fwr
                ld      (ix+25),a
                ret

; ms_inds -- H.INDS: HL = the block. A = its next byte, CF clear; at the end (or a Ctrl-Z, which stays)
; A = $1A with CF set. BC, DE, HL go back as BASIC pushed them.
ms_inds:
                ei                          ; a refill is sector I/O
                call    ms_row
                call    din_peek
                call    nc,din_take
                jr      nc,msi_out
                ld      a,$1A
                scf
msi_out:
                ld      iy,8
                jr      ch_dropall

; ms_ntfl -- H.NTFL, a close: HL = the block = PTRFIL. An output file first gets its Ctrl-Z, its partial
; last record and its directory entry (size, first cluster, date), a random one its entry, as the CF-3300's
; CLOSE; a failure raises with the file still open. Out: the block free (+0 := 0), PTRFIL := 0, A = 0, HL = the word BASIC pushed.
ms_ntfl:
                ld      a,(hl)
                cp      2
                call    z,msc_out
                ld      hl,(PTRFIL)
                ld      a,(hl)
                cp      4
                call    z,msc_rnd
                call    ms_close
                ld      iy,6
                jr      ch_drophl
msc_out:
                ei
                call    ms_row
                ld      a,$1A               ; CP/M text EOF
                call    dout_put
msc_fin:
                call    dout_part           ; the partial last record (none: the Ctrl-Z filled it)
                jr      msc_ent
msc_rnd:
                ei
                call    ms_row              ; random: the entry only
msc_ent:
                call    hcc_entry           ; the directory entry, then the FAT
                ret     nc
                jp      ms_bl_io            ; raise the pending disk code

; ms_close -- the file at PTRFIL closed: its block's mode := 0, PTRFIL := 0. Out A = 0, HL = 0.
ms_close:
                ld      hl,(PTRFIL)
                xor     a
                ld      (hl),a
                ld      h,a
                ld      l,a
                ld      (PTRFIL),hl
                ret

; ms_row -- IX = the FCB row of the block at HL: its file number is its place in FILTAB's list, and
; file 0 (LOAD, SAVE) has FCB #0. Clobbers A, BC, DE, HL.
ms_row:
                call    ms_chn
                jp      z,a0_ix
                jp      dout_ix
; ch_dropall / ch_drophl -- ch_drop, with BC, DE and HL (ch_dropall) or HL alone (ch_drophl) := the
; words BASIC pushed under the ones IY drops past: the registers its own code for the device would have
; popped. AF goes back as it is.
ch_dropall:
                call    chd_top
                ld      c,(ix-6)
                ld      b,(ix-5)
                ld      e,(ix-4)
                ld      d,(ix-3)
                jr      chd_hl
ch_drophl:
                call    chd_top
chd_hl:
                ld      l,(ix-2)
                ld      h,(ix-1)
                jr      ch_drop
; chd_top -- IX = the address of the first word BASIC keeps: its entry SP + the frame + IY. AF, DE kept.
chd_top:
                push    af
                push    de
                ld      ix,6                ; DE, AF, our return
                add     ix,sp               ; the SP ch_drop is entered with
                push    iy
                pop     de
                add     ix,de
                ld      e,6                 ; the frame: 3 words (D = 0: IY < 256)
                ld      a,(HOOK_SLOT)
                rla                         ; CF = this ROM's slot is expanded
                jr      nc,cht_n
                ld      e,14                ; 7 words
cht_n:
                add     ix,de
                pop     de
                pop     af
                ret

; ch_drop -- a channel hook's return: IY = the bytes of BASIC's stack to drop under the inter-slot
; call's frame (3 words, 7 when this ROM's slot is expanded): BASIC's return word and the registers it
; pushed before the call, so the hook cell's `ret` lands on BASIC's next return. AF, BC, DE and HL reach
; BASIC as they are (BC, DE, HL wait in the alternate set). The frame slides up over the dropped bytes, so
; the call still returns through it.
; The drops and which pushed word each register is: disk/docs/disk-basic-hooks.md, "How a channel handler
; returns".
; Evidence: scratchpad/AE_chanret_ref.out.
ch_drop:
                exx
                push    af
                ld      bc,2+6              ; AF + the frame
                ld      a,(HOOK_SLOT)
                rla                         ; CF = this ROM's slot is expanded
                jr      nc,chd_n
                ld      c,2+14
chd_n:
                ld      hl,-1
                add     hl,sp
                add     hl,bc               ; HL = the top byte to move
                push    iy
                pop     de
                ex      de,hl
                add     hl,de
                ex      de,hl               ; DE = that byte's new place, IY bytes higher
                lddr                        ; DE ends one below the new SP
                ex      de,hl
                inc     hl
                ld      sp,hl
                pop     af
                exx
                ret
