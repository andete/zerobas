; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; OUTPUT and INPUT file channels.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== an OUTPUT channel is an MSX-DOS FCB, in this ROM ==
; spec-diskcode-eviction.md §6.6bc. The CF-3300's channel is a record-size-1 MSX-DOS FCB moved by
; 256 B block I/O: the FCB changes only at record boundaries, header +6 of the channel's 265 B
; block is the byte position, and the record is the block's +9. Ours is the same shape:
;   row  = DSK_ENGTAB + ch * FCH_STATESZ, main's per-channel engine row, which a DOUT_MODE
;          channel does not otherwise use. +0..36 the FCB (RS = 1, so the random record +33..35
;          is the committed byte count).
;   block+6 = the position in the record; block+9.. = the record.
; A full record is written at once, so the FCB's size -- LOF -- moves at byte 256, 512, ... as on
; the CF-3300, and a full disk fails PRINT# at the record that does not fit. The writer is main's
; own engine as this ROM assembles it (fat_flush_data_sector: allocate, link, write), with the
; channel's write cursor kept in the row between records -- not wrblk_body, whose re-mount /
; re-find / directory rewrite on every call made a one-record OPEN+PRINT#+CLOSE 17 sector
; operations against 7 (scratchpad/s10b_wip_measure.out). The directory is written once, at CLOSE.
; Main reaches this code at H_CHOUT / H_CHCLOSE (a byte / a CLOSE) and the H_FOPEN selector
; FOPEN_SEL_MAKE (OPEN); it guarantees the live channel is a DOUT_MODE one before it calls the
; first two.
; The clusters live in the fcb, where the CF-3300 keeps them while writing
; (scratchpad/AE_bfiles_fcb.out): +26 the first cluster, +28 the last (the one being filled), +30
; its index in the chain; the sector in it is derived from the random record (dwr_secidx).
DOUT_FIRST      equ     26              ; the file's first cluster (0 = none yet)
DOUT_CLUS       equ     28              ; the cluster being filled; +30 = its index in the chain
; Interrupts are on at entry (`ei`). A hook is entered with them off; the driver's fdc_di_save /
; fdc_io_done restore the caller's state around each sector op, so the keyboard is scanned between
; sector ops. Safe: the ISR is page 0's, and htimi_guard skips main's timer work while page 1 is
; not main.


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
; dout_blk -- HL = &block+0, the channel block's MODE byte (BASIC's: 2 OUTPUT, 4 RANDOM). IX = the row.
; The block is the word at FILTAB + 2*n (sub/strheap.asm sh_filtab_fill fills it, as the CF-3300's
; BASIC does), n the row's own channel -- not FCH_ACTIVE: FIELD / GET / PUT / the open check
; address other channels' rows. Clobbers A only: DE is saved, because dout_pos / rnd_rec are
; documented "Clobbers A" and callers keep DE across them (din_fetch's index).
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

; dout_open -- the FCB both OPENs build in the live channel's row: drive 0, the
; name, +12.. zero (block, size, random record, flags, cursor), RS = 1, the
; channel's block address (main's fch_ctx_addr) cached with position 0, then the
; disk mounted. IX = the row; CF = the mount failed.
dout_open:
                call    dout_live           ; IX = the row
                call    dop_fill            ; drive, name, +12.. zero, RS = 1
                call    dop_link            ; the block linked to the FCB, position 0
                jp      fat_mount
; dop_link -- the FCB's block (FILTAB's, dout_blk) gets +1..+2 := the FCB, the CF-3300's link, and
; the position (+6) 0. IX = the FCB. Also SAVE ,A's channel #0 (hk_asav). Clobbers A, DE, HL.
dop_link:
                call    dout_blk            ; HL = the 265 B block
                push    ix
                pop     de
                inc     hl
                call    st_de               ; block +1..+2 := the FCB
                call    dout_pos
                ld      (hl), 0             ; position 0
                ret

; dout_dirpos -- the directory entry fat_dir_create / fat_find just located (FWR_DIRSEC/FWR_DIROFF)
; into the FCB's +25 as its root index, for CLOSE, where the CF-3300 keeps it
; (scratchpad/AE_bfiles_fcb.out: +25 = 2B after OPEN).
dout_dirpos:
                ld      de, (FWR_DIRSEC)
                ld      hl, (FWR_DIROFF)
                call    dir_index
                ld      (ix+25), a
                ret

; hk_fmake -- OPEN FOR OUTPUT (H_FOPEN, FOPEN_SEL_MAKE). FCH_ACTIVE is the channel being opened
; (OPEN stores it); DISK_FCB_NAME the parsed 8.3 name. Creates (or truncates) the file through
; fat_dir_create. Status 0 = open; otherwise the code is pending in DISKOP_ERR (main's oo_fail
; raises it).
hk_fmake:
                ei
                call    dsk_chan_ok         ; #7+: Bad file number (SAVE ,A's channel 0 passes)
                ld      a, (FCH_ACTIVE)
                or      a
                jr      z, hk_asav          ; no channel: SAVE"name",A (below)
                call    dout_open
                jp      c, hfm_fail
hfm_create:                                 ; (hk_frnd's create joins here)
                push    ix
                pop     hl
                inc     hl
                call    fat_dir_create      ; HL = the 8.3 name; make or truncate
                jp      c, hfm_fail
hfm_ok:
                call    dout_dirpos         ; LOF / LOC are read from the FCB (din_lofloc)
hfm_zero:                                   ; (hk_asav ends here)
                xor     a
                jp      hdl_answer          ; status 0, selector disarmed, claimed

; hkf_pat -- FILES's pattern, or NONE. A non-empty pattern holding only blanks and an optional
; `A:` / `B:` lists the whole disk on the CF-3300 -- `FILES " "`, `FILES "A:"`, `"a:"`, `"A: "` --
; where the shared name builder (pdfcb) answers Bad file name; the empty string `FILES ""` is 56
; there, and `"Q:"` is 62 (probes/disk/disk_probe_filesbare.py). The builder's own rejection
; stays right for KILL / LOAD / SAVE (m.drvkill / m.drvload / m.drvsave).
; in: STRSCR+1 = the staged pattern, '"'-ended.
; out: FILES_HASPAT 0 (list all) or 1 with DISK_FCB_NAME built.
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

; df_first -- FILES's second rule: the screen listing starts on a fresh row. After `PRINT "AB";`
; the CF-3300 puts the first name under AB, not beside it (probes/disk/disk_probe_filesnl.py
; `midline`). Only before the first entry (DISKOP_STATUS still 0): after each later one df_emit's
; own end-of-row test has left the cursor at column 0 or with room.
; Sets DISKOP_STATUS = 1 (at least one entry matched). HL (the entry) survives: df_out
; preserves it.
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

; hk_asav -- SAVE"name",A's create. It arrives as an OPEN FOR OUTPUT (FOPEN_SEL_MAKE) with NO
; channel live: main parked the live one (fch_park), and OPEN itself always claims its channel
; first, so FCH_ACTIVE = 0 at hk_fmake is SAVE ,A and nothing else. The listing then streams
; through H_CHOUT and ends at H_CHCLOSE, whose no-channel arms below write it as channel #0. The
; hook table enters through hk_chout_e / hk_chclose_e: a live channel goes on into the unchanged
; bodies.
hk_asav:
                call    fat_io_create       ; mount, make or truncate, reset the cursor
                jr      c, hfm_fail         ; status 1, the code pending
                call    f0_fill             ; FCB #0, as the CF-3300
                call    a0_ix               ; the listing is channel #0's, as on the
                call    dop_link            ; CF-3300 -- block #0 linked to FCB #0, position 0
                                            ; the FAT is written once, at the end (hcc_entry)
                jr      hfm_zero            ; status 0, selector disarmed, claimed
hk_chout_e:
                push    af
                ld      a, (FCH_ACTIVE)
                or      a
                jr      z, hco_asav         ; no channel: SAVE ,A's listing
                pop     af
                                            ; a channel: its 256 B record writer
; hk_chout -- PRINT# to an OUTPUT channel (H_CHOUT): A = the byte.
hk_chout:
                ei
                push    af
                call    dout_live
                pop     af
                call    dout_put
                scf                         ; claimed
                ret
hco_asav:
                pop     af
                ei                          ; as hk_chout's own entry
                or      a
                jr      nz, hco_byte        ; one byte
                ; A = 0 is main's print_dbwin handing over a whole 0-terminated window at HL (a listing never
                ; carries a $00). Each byte takes the one-byte path below, a 66 or a DSKIO fault raising from
                ; inside it -- the unwind discards the frame.
hco_blk:
                ld      a, (hl)
                or      a
                jr      z, hco_tail         ; NC: the window drained, claimed
                inc     hl
                push    hl
                call    hco_byte            ; returns only on success (CY, claimed)
                pop     hl
                jr      hco_blk
hco_byte:
                ; the byte goes into channel #0's record -- block #0, written 256 B at a time by dout_write at FCB
                ; #0's random record, the OUTPUT channel's own writer -- as the CF-3300 writes SAVE ,A
                ; (scratchpad/AE_bfiles_kind3.out: block #0 fills; AE_fdcchan.out: its FDC commands are exactly
                ; PRINT#'s). A failed record write raises from dout_write (never returns); its disk-full stamp is
                ; dwr_fail's.
                push    af
                call    a0_ix
                pop     af
                call    dout_put
                or      a                   ; NC: stored (claimed below)
hco_tail:
                jp      c, dwr_raise        ; 66 (full) or a DSKIO code, pending
                scf                         ; claimed
                ret
; SAVE ,A's end: the partial sector, then the directory entry (size, first cluster). The Ctrl-Z
; is main's: the listing's last byte.
hk_chclose_e:
                ld      b, a                ; the caller's mode: main's fdcc_disk
                                            ; crosses with A = FCH_MODE (1, 3 or 4)
                ld      a, (FCH_ACTIVE)
                or      a
                jp      nz, hk_chclose      ; a channel: Ctrl-Z, record, entry
                ei
                ; channel #0's close: the partial last record (dout_write), then the entry from FCB #0, then the
                ; FAT (hcc_entry -> fat_dir_update -> img_flush), the CF-3300's order
                call    a0_ix
                call    dout_part           ; the partial record; raises on a failure (dwr_fail)
                call    hcc_entry           ; the entry (first cluster, size, the date), then the FAT;
                jr      hco_tail            ; CF: a write failed, its code pending

; hk_fapp -- OPEN FOR APPEND (H_FOPEN, FOPEN_SEL_APND). A missing file is refused. The FCB resumes
; at the last whole record: random record = the size rounded down to 256, and that record's bytes
; are re-loaded into the block -- a size that is a whole number of records re-loads the last
; record entire at position 0, its offset one record back, so the next bytes overwrite it from its
; start: 256 B + APPEND "X" is 256 B, "X" CR LF ^Z over its first four, as on the CF-3300
; (scratchpad/AE_bfiles_u2.out). A trailing Ctrl-Z is stepped back onto, so the next byte
; overwrites it: "first\r\n\x1a" + APPEND "second" -> "first\r\nsecond\r\n\x1a"
; (disk_probe_append.py, the CF-3300). The size field keeps the file's size (LOF), the random
; record is LOC: 6 and 0 after OPEN FOR APPEND on a 6 B file, as on the CF-3300 (applof_run.out).
hk_fapp:
                call    hk_openfind         ; FAT_FIRSTCLUS / FAT_FILESIZE / the entry
                jr      nc, hfa_found
hfa_nf:                                     ; hk_finp's refusal too (disk/fat.asm)
                ld      a, 53               ; not found: refused, `File not found`
                ld      (DISKOP_ERR), a
hfm_fail:
                xor     a
                ld      (FOPEN_SEL), a      ; disarm, as hdl_answer does
                inc     a
                jp      hk_claim_status     ; status 1, the code pending
hfa_found:
                call    set_first           ; the row's first cluster
                ld      hl, (FAT_FILESIZE)
                ld      (ix+16), l
                ld      (ix+17), h          ; the size (a 64 KB file at most)
                ld      a, h
                or      l
                jp      z, hfm_ok           ; empty: nothing to resume (jp: out of jr range)
                ld      b, l                ; B = bytes into the last record
                ld      l, 0
                ld      a, b
                or      a
                jr      nz, hfa_rr
                dec     h                   ; a whole last record: re-load it all
hfa_rr:
                call      set_rr          ; the random record: that record's start
                push    bc                  ; [B = the count, 0 = 256]
                ld      a, h
                srl     a                   ; A = the record's sector in the file
                ld      c, 0                ; C = its cluster's index in the chain
                ld      hl, FAT_SECPERCLUS
hfa_div:
                cp      (hl)
                jr      c, hfa_divd
                sub     (hl)
                inc     c
                jr      hfa_div
hfa_divd:
                ld      (ix+30), c          ; the cluster's index in the chain (+30)
                ld      (ix+31), 0
                ld      (FWR_SECIDX), a
                ld      hl, (FAT_FIRSTCLUS) ; = the row's DOUT_FIRST (set_first above)
                ld      b, c                ; C clusters on (C <= 127: inc b cannot wrap)
                inc     b
                jr      hfa_wn
hfa_walk:
                call    fat_next_cluster    ; HL = the next cluster (BC kept)
hfa_wn:
                djnz    hfa_walk
hfa_clus:
                call    set_c28
                ld      (FWR_CLUS), hl
                call    dout_secread        ; FAT_DBUF = the record's sector
                pop     bc
                jr      c, hfm_fail
                ld      hl, FAT_DBUF
                bit     0, (ix+34)          ; the sector's second half?
                jr      z, hfa_src
                inc     h
hfa_src:
                push    hl
                call    rnd_rec             ; dout_pos +3
                ex      de, hl              ; DE = the record
                pop     hl                  ; HL = its bytes on disk
                ld      c, b
                ld      b, 0
                dec     c                   ; BC = B, or 256
                inc     bc                  ; for B = 0 (C $FF + 1 carries into B)
                push    bc
                ldir
                pop     bc
                dec     de
                ld      a, (de)             ; the last byte
                cp      $1A
                jr      nz, hfa_pos
                dec     bc                  ; a Ctrl-Z: the next byte goes ON it
hfa_pos:
                call    dout_pos
                ld      (hl), c             ; the position in the record (0 for a whole one:
                                            ; the next bytes go OVER it, as the CF-3300's
                jp      hfm_ok


; dout_put -- store A in the record at the position; write the record when it is full. The
; position has already wrapped to 0 when that write runs, so a full record whose write fails is
; dropped and the next PRINT# starts a fresh one, as the CF-3300. IX = the row. Raises on a failed
; write (never returns then).
dout_put:
                push    af
                call    dout_pos
                ld      e, (hl)             ; E = the position
                inc     (hl)                ; Z iff the record is now full
                pop     bc                  ; B = the byte
                push    af                  ; [the full flag]
                ld      d, 0
                inc     hl
                inc     hl
                inc     hl                  ; HL = the record
                add     hl, de
                ld      (hl), b
                pop     af
                ret     nz
                ld      hl, 256             ; falls into dout_write

; dout_write -- write the record, all 256 B of it, as the CF-3300 writes its record buffer; HL
; (1..256) is its fill, what the random record advances by. The record sits at the random record
; (FCB +33, a byte offset: RS = 1), a whole number of records, so it is one half of a 512 B
; sector: the first half when its bit 8 is 0. The engine's write cursor (DOUT_CLUS/FIRST/SECIDX)
; goes into this ROM's FWR_* for fat_flush_data_sector, which allocates and links a cluster when
; one is needed and writes FAT_DBUF; a second half re-reads its sector first. On success: random
; record += HL, size := max(size, random record) -- WRBLK's own rule, and the CF-3300's LOF, which
; H_CHIN op 6 reads from here; out A = 0, CF = 0. On failure raise what is pending -- 66 from
; fac_full, or a DSKIO code -- through main's disk_error, the row as it was. IX = the row (kept).
dout_write:
                push    hl                  ; [the count]
                ld      l, (ix+DOUT_CLUS)
                ld      h, (ix+DOUT_CLUS+1)
                ld      (FWR_CLUS), hl
                call    ix_fwr_first
                call    dwr_secidx          ; A = the sector in the cluster, from the random record
                ld      (FWR_SECIDX), a
                ld      de, FAT_DBUF
                bit     0, (ix+34)          ; offset bit 8: the sector's second half?
                jr      z, dwr_copy
                call    dout_secread        ; its first half, as written
                jr      c, dwr_fail
                ld      de, FAT_DBUF+256
dwr_copy:
                call    rnd_rec             ; HL = the record (dout_pos +3)
                ; the whole 256 B record goes to the sector, whatever its fill: the CF-3300 writes its record
                ; buffer entire (APPEND to an exact 256 multiple keeps the reloaded bytes past the new ones,
                ; closefail app256); the count (still on the stack) moves the random record and the size only
                ld      bc, 256
                ldir
                ld      hl, -FAT_DBUF
                add     hl, de              ; 256, or 512 with the first half (DE = FAT_DBUF(+256) + 256)
                ld      (FWR_BUFLEN), hl
                call    fat_flush_data_sector
                pop     bc                  ; BC = the count
                jr      c, dwr_fail
dwr_keep:
                ld      hl, (FWR_CLUS)
                ld      e, (ix+DOUT_CLUS)
                ld      d, (ix+DOUT_CLUS+1)
                ld      a, d
                or      e
                jr      z, dk_clus          ; the first cluster: its index stays 0 (CF = 0 from the or e)
                sbc     hl, de
                add     hl, de
                jr      z, dk_clus          ; the same cluster
                inc     (ix+30)             ; a new one: its index moves on (+30)
                jr      nz, dk_clus
                inc     (ix+31)
dk_clus:
                call    set_c28
                ld      hl, (FWR_FIRST)
                call    set_hl_first
                call    get_rr
                add     hl, bc
                call      set_rr          ; the random record (64 KB: the size
                                            ; field's high word stays 0, as below)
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

; dout_secread -- FAT_DBUF := the sector at (FWR_CLUS, FWR_SECIDX). Cy = I/O. Its address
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
dwr_fail:
                ; A failing CLOSE is recognised by the CF-3300's own mark, not by a flag of ours: hk_chclose sets
                ; the block's +0 mode to 4 (random) before its writes, so +0 = 4 while FCH_MODES is not yet 4 is
                ; that close (a random channel's own failure has both = 4 and only raises; a PRINT#'s has +0 = 2).
                ; FCH_MODES then becomes 4 too, so the NEXT CLOSE is a random-mode close -- the entry only: it
                ; succeeds on a full disk and fails again on a write-protected one, the CF-3300's two measured
                ; faces (scratchpad/AE_bfiles_u2.out).
                ; A failing CLOSE commits nothing, as the CF-3300's: the allocator only dirties the FAT image, so
                ; the disk's FAT has none of this chain unless an operation in between wrote the image back (the
                ; entry stays 0/0, scratchpad/savefull_run.out: FAT[714] 000 there). The release below is in the
                ; image, and the next write-back (this channel's random-mode CLOSE: hcc_entry) writes it. No
                ; write-back here: this close writes no entry, so entry (0/0) and disk FAT cannot disagree. A
                ; PRINT# failure keeps the chain: the channel is still open, and a later CLOSE retries. The
                ; pending code (66 / a DSKIO one) is held across the freeing, whose successful reads clear
                ; DISKOP_ERR.
                ; channel #0 (SAVE ,A) on a full disk keeps what is already on it: the CF-3300 stamps SA.BAS with
                ; the 1024 B that fit (scratchpad/savefull_run.out; diskfull-acceptance `astamp`): the entry from
                ; FCB #0, whose size is the records written. Only for 66; an I/O fault leaves the entry.
                ; hcc_entry's own failure changes the code: no loop.
                ld      a, (FCH_ACTIVE)
                or      a
                jr      nz, dwf_ch
                ld      a, (DISKOP_ERR)
                cp      66
                jr      nz, dwr_raise
                call    hcc_entry           ; its successful DSKIO cleared the code
                ld      a, 66
                jr      dwr_seterr
dwf_ch:
                call    dout_blk
                ld      a, (hl)
                cp      4
                jr      nz, dwr_raise       ; not a closing channel (a PRINT#'s failure keeps the chain)
                ld      a, (FCH_ACTIVE)
                add     a, low FCH_MODES    ; FCH_MODES[0..15] share a page
                ld      l, a
                ld      h, high FCH_MODES
                ld      a, (hl)
                cp      4
                jr      z, dwr_raise        ; a random channel's own close: raise only
                ld      (hl), 4             ; the channel is random now, as the CF-3300's
                ld      a, (DISKOP_ERR)
                push    af
                ld      l, (ix+DOUT_FIRST)
                ld      h, (ix+DOUT_FIRST+1)
                call    fat_free_chain      ; (its own I/O failure: nothing more to do)
                xor     a
                ld      (ix+DOUT_FIRST), a
                ld      (ix+DOUT_FIRST+1), a
                ld      (ix+DOUT_CLUS), a
                ld      (ix+DOUT_CLUS+1), a
                pop     af
dwr_seterr:
                ld      (DISKOP_ERR), a
dwr_raise:
                ld      ix, disk_error
                ; the code was just stored in DISKOP_ERR, so main's disk_error raises:
                ; an unwind (raise_error), never a return
                ; z80flow: abort unwind
                jp      calbak              ; raises; does not return

; hk_chclose -- CLOSE of a disk channel (H_CHCLOSE), B = its mode. OUTPUT / APPEND: Ctrl-Z, the
; last record, the directory entry; random: the entry only; INPUT: nothing. A failing OUTPUT /
; APPEND close leaves the channel OPEN in random mode, as the CF-3300's (its block +0 goes 2 -> 4;
; scratchpad/AE_bfiles_u2.out): a re-OPEN is 54 and the NEXT CLOSE is a random close, the entry
; only -- it frees the channel on a full disk and fails again on a write-protected one.
hk_chclose:
                ei
                call    dout_live
                ld      a, b
                cp      4
                jr      z, hcc_stamp        ; random: the entry only, once;
                                            ; a failure raises through dwr_fail, the channel still open
                dec     a
                jr      z, hcc_done         ; INPUT (1): nothing to write; the
                                            ; CF-3300 enters $FE62 here too
                                            ; (s10c_hook_run.out), main frees the row
                call    dout_blk
                ld      (hl), 4             ; the CF-3300's failing-close mark, set before the
                                            ; writes; dwr_fail reads it (a success frees the row)
                ld      a, $1A              ; CP/M text EOF, as the CF-3300's CLOSE
                call    dout_put
                call    dout_part           ; the partial last record (none: the Ctrl-Z filled it)
hcc_stamp:
                call    hcc_entry           ; the directory entry, once
                jr      c, dwr_fail
hcc_done:
                call    dout_blk
                ld      (hl), 0             ; a CLOSE that succeeds leaves the block's +0 mode 00, as the
                                            ; CF-3300's (scratchpad/AE_bfiles_u2.out)
                scf                         ; claimed; main frees the channel
                ret
; dout_part -- the FCB at IX's partial last record, if any, to the disk (dout_write; a failure
; raises through dwr_fail, an unwind -- the extra return address is dropped with the rest). Shared
; by hk_chclose_e and hk_chclose.
dout_part:
                call    dout_pos
                ld      a, (hl)
                or      a
                ret     z                   ; the record ended exactly: nothing partial
                ld      l, a
                ld      h, 0
                jp      dout_write
; hcc_entry -- the directory entry of the file the FCB at IX holds, once: +25 the root index
; (dout_dirpos) -> FWR_DIRSEC / DIROFF, +26 the first cluster -> FWR_FIRST, then the size
; (+16..19) and fat_dir_update (close_size_upd; it dates the entry as the CF-3300 dates a written
; file). CF = a failed write, A $FF. Also SAVE ,A's close and its disk-full stamp.
hcc_entry:
                call    root_pos_ix
                ld      (FWR_DIRSEC), de
                ld      (FWR_DIROFF), hl
                call    ix_fwr_first
                push    ix
                pop     hl
; (bdos_close_write, the globals-path FCLOSE, retired by D-SEQMIX 2026-11-14; its
; D-BDOSSEQ lesson -- the size comes from the FCB, a WRRND / WRBLK past the end grows
; +16..19, never BDOS_WRBYTES -- is now the only close rule: close_read / cr_dir.)
; 💰 D-DSKFMT carve 18: BASIC's CLOSE (kernel-chanout.asm hcc_stamp) calls in here with HL = its
; channel (the size at +16..19 as in an FCB): out CF = fat_dir_update failed (A = $FF), else
; A = $00.
close_size_upd:
                ld      de, 16
                add     hl, de
                call    to_wrbytes
                call    fat_dir_update      ; write true size + first cluster
                sbc     a, a                ; A = $00 success / $FF (CF kept) --
                ret                         ; D-DISKREREAD (2026-11-26): 5 B

; wrblk_fcbstate -- WRBLK's per-call state from the FCB instead of a mount and a find. The geometry
; is mounted only when mnt_if says so (never read, as RDBLK's own rule k47b2_seek, or drive A's
; image invalidated since: img_inval); the allocation hint gets the per-operation reset fat_mount
; gave it; FAT_FIRSTCLUS from +26, FAT_FILESIZE from +16..19 (wrblk_fcb_keep writes both after
; every call, FOPEN / FMAKE before the first); and the directory entry for fat_dir_update from
; +25, the root index FOPEN / FMAKE filled -- sector FIRSTROOT + index / 16, offset (index mod 16)
; x 32, close_read's arithmetic.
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
; root_pos -- A = a root entry's index -> DE = its sector (FAT_FIRSTROOT + index / 16), HL = its
; offset in that sector ((index mod 16) x 32). Clobbers A.
; root_pos_ix -- A := the FCB row's +25 (its root index), then root_pos. ix_fwr_first -- FWR_FIRST
; := the row's DOUT_FIRST (HL = it).
ix_fwr_first:
                ld      l, (ix+DOUT_FIRST)
                ld      h, (ix+DOUT_FIRST+1)
                ld      (FWR_FIRST), hl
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
; The copy goes through P1_BLIT (page 1 = RAM), as the read side's does (bsr_have, dta_put): a
; plain LDIR read a DTA in $4000-$7FFF with this rom in page 1, so an MSX-DOS program writing from
; page 1 wrote the disk ROM's bytes (scratchpad/AE_bigcopy32_new.out: 16320 of the 16384 bytes =
; build/disk.rom).
; CLEAN-ROOM: our own code and the typed COPY's disk image against the CF-3300's.
dta_rec:
                ld      bc, RECSIZE
dta_chunk:
                call    hl_plus_dbuf        ; HL += SECTOR_BUF
                ex      de, hl              ; DE = SECTOR_BUF + HL
                ld      hl, (BDOS_DTA)      ; HL = the caller's bytes
                jp      P1_BLIT             ; LDIR with page 1 = RAM; HL / DE past, BC = 0



