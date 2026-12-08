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
; Reached from the BASIC side at H_CHOUT / H_CHCLOSE (a byte / a CLOSE) and the H_FOPEN selector
; FOPEN_SEL_MAKE (OPEN); the live channel is a DOUT_MODE one for the first two.
; The clusters live in the FCB, as the CF-3300 keeps them while writing (measured): +26 the first
; cluster, +28 the last (the one being filled), +30 its index in the chain; the sector in it is
; derived from the random record (dwr_secidx).
; Evidence: scratchpad/AE_bfiles_fcb.out, scratchpad/s10b_wip_measure.out.
DOUT_FIRST      equ     26              ; the file's first cluster (0 = none yet)
; Interrupts are on at entry (`ei`). The driver restores the caller's state around each sector op,
; so the keyboard is scanned between sector ops. Safe: the ISR is page 0's, and htimi_guard skips
; the timer work while page 1 is not BASIC.


; dout_live -- IX = the live channel's row. Clobbers A, DE, HL.
dout_live:
                ld      a, (FCH_ACTIVE)
dout_ix:                                    ; (A = the channel: HL = IX = its row)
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

; dop_link -- link the FCB's block (dout_blk): +1..+2 := the FCB, as the CF-3300 does, and the
; position (+6) := 0. IX = the FCB. Also SAVE ,A's channel #0 (hk_asav). Clobbers A, DE, HL.
dop_link:
                call    dout_blk            ; HL = the 265 B block
                push    ix
                pop     de
                inc     hl
                call    st_de               ; block +1..+2 := the FCB
                call    dout_pos
                ld      (hl), 0             ; position 0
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

; ms_nulo -- H.NULO, an open: HL = the block, A = the device, E = the mode, FILNAM = the name. Mode 1
; (OPEN FOR INPUT, LOAD, MERGE): the file found and read one byte ahead into the block's FCB row, the block
; filled as MS-BASIC's (+0 the mode, +1/+2 the FCB, +3 the byte read ahead, +4 the device), PTRFIL := the
; block. Back to BASIC: B = the byte read ahead, DE = the length, HL = the word BASIC pushed (its text).
; The other modes are not taken yet: a plain return leaves them to BASIC.
ms_nulo:
                dec     e
                jr      z,msn_in
                inc     e
                ret
msn_in:
                ei
                ld      (PTRFIL),hl
                ld      (hl),1              ; +0: the mode
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      (hl),a              ; +4: the device
                call    dc_ok               ; only this open's failure is pending
                ld      hl,FILNAM
                ld      de,DISK_FCB_NAME
                call    ldir_11
                ld      hl,(PTRFIL)
                call    ms_row              ; IX = the block's FCB row
                call    dop_fill            ; drive, name, +12.. zero, RS = 1
                call    dop_link            ; +1/+2 := the FCB, +6 := 0
                call    fat_mount
                ld      a,(DISKOP_ERR)
                jp      c,hk_err_exit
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
                ld      iy,6
                jr      ch_drophl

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

; ms_ntfl -- H.NTFL, a close: HL = the block = PTRFIL. Out: the block free (+0 := 0), PTRFIL := 0, A = 0,
; HL = the word BASIC pushed.
ms_ntfl:
                call    ms_close
                ld      iy,6
                jr      ch_drophl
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
                ex      de,hl
                ld      hl,(FILTAB)
                ld      b,0
msr_lp:
                ld      a,(hl)
                inc     hl
                cp      e
                ld      a,(hl)
                inc     hl
                jr      nz,msr_nx
                cp      d
                jr      z,msr_have
msr_nx:
                inc     b
                jr      msr_lp
msr_have:
                ld      a,b
                or      a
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
