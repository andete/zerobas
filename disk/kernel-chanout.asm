; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; OUTPUT and INPUT file channels: the channel is an MSX-DOS FCB.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== S10.B (2026-10-06): an OUTPUT channel is an MSX-DOS FCB, in this ROM ==
; spec-diskcode-eviction.md §6.6bc. The CF-3300's channel is a record-size-1
; MSX-DOS FCB moved by 256 B block I/O: the FCB changes only at record
; boundaries, header +6 of the channel's 265 B block is the byte position, and
; the record is the block's +9 (S10.0). Ours is the same shape:
;   row  = DSK_ENGTAB + ch * FCH_STATESZ, main's per-channel engine row, which a
;          DOUT_MODE channel does not otherwise use. +0..36 the FCB (RS = 1, so
;          the random record +33..35 is the committed byte count), +DOUT_BLK
;          the block's address (main's fch_ctx_addr, cached once by
;          dout_open: the block cannot move while the channel is open; the
;          sub-ROM's t_fch_load re-cached it on every switch until S10.E),
;          +DOUT_FLG the flags.
;   block+6 = the position in the record; block+9.. = the record.
; A full record is written AT ONCE, so the FCB's size -- LOF -- moves at byte
; 256, 512, ... as on the CF-3300 (S10.B DESIGN INPUT 2), and a full disk fails
; PRINT# at the record that does not fit. The writer is main's own engine as
; this ROM assembles it (fat_flush_data_sector: allocate, link, write), with the
; channel's write cursor kept in the row between records -- NOT wrblk_body,
; whose re-mount / re-find / directory rewrite on every call made a one-record
; OPEN+PRINT#+CLOSE 17 sector operations against the old engine's 7
; (scratchpad/s10b_wip_measure.out). The directory is written once, at CLOSE.
; Row fields past DOUT_FLG are this ROM's alone: Main reaches these at H_CHOUT / H_CHCLOSE (a byte / a CLOSE) and the
; H_FOPEN selector FOPEN_SEL_MAKE (OPEN); it guarantees the live channel is a
; DOUT_MODE one before it calls the first two.
; 🔁 D-COPYSLOW step 1a slice 5b (2026-11-28, scratchpad/AE_bfiles_fcb.out): the clusters live IN THE FCB, where
; the CF-3300 keeps them while writing -- +26 the first cluster, +28 the last (the one being filled), +30 its index
; in the chain; the sector in it is derived from the random record (dwr_secidx), no longer stored (DOUT_SECIDX).
DOUT_FIRST      equ     26              ; the file's first cluster (0 = none yet)
DOUT_CLUS       equ     28              ; the cluster being filled; +30 = its index in the chain
; 📍 In the $5602..$5FE4 fill, beside hk_ochk / close_read.
; ⏱ INTERRUPTS ON AT ENTRY (`ei`), which hk_kill's note said a long body here
; would need. A hook is entered with them OFF; the driver's fdc_di_save /
; fdc_io_done restore the CALLER's state around each sector op, so with this
; the keyboard is scanned between sector ops, as it was when main's engine ran
; each FAT primitive as its own `di / CALSLT / ei` sub-ROM call. Hygiene, NOT a
; measured fix: it was added for diskbasic-acceptance's lost keys in the first
; (wrblk_body) build and MEASURED not to cure them -- that build's 17 sector
; ops a statement were the cause (TODO S10.B). Safe: the ISR is page 0's, and
; htimi_guard skips main's timer work while page 1 is not main.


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
; 🔁 D-COPYSLOW step 1a (Joost 2026-11-28 "Fill FILTAB, read it"): the block comes from MS-BASIC's FILE TABLE,
; the word at FILTAB + 2*n (sub/strheap.asm sh_filtab_fill fills it, as the CF-3300's BASIC does), n the row's
; own channel -- not FCH_ACTIVE: FIELD / GET / PUT / the open check address other channels' rows. The row's
; DOUT_BLK pointer is gone. Clobbers A ONLY: DE is saved -- dout_pos / rnd_rec are documented "Clobbers A" and
; callers keep DE across them (din_fetch's index; the first build clobbered it and every suite that reads a file
; read the wrong bytes).
dout_blk:
                push    de
                push    ix
                pop     hl
                ld      de, SLOT6_CTRL      ; 🔨 D-COPYSLOW step 3 S4: CTRL's slot 6 (dout_row_b) is channel 6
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
                xor     a                   ; (CF = 0 here and at every loop-back: 1 B)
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
                call    dop_fill            ; drive, name, +12.. zero, RS = 1 (in front of $4E4B)
                call    dop_link            ; the block linked to the FCB, position 0
                jp      fat_mount
; dop_link -- the FCB's block (FILTAB's, dout_blk: D-COPYSLOW step 1a, no row pointer and no call into
; main) gets +1..+2 := the FCB, the CF-3300's link, and the position (+6) 0. IX = the FCB. Factored out of
; dout_open for SAVE ,A's channel #0 (D-COPYSLOW 2.4b-5 S6d). Clobbers A, DE, HL.
dop_link:
                call    dout_blk            ; HL = the 265 B block
                push    ix
                pop     de
                inc     hl
                call    st_de               ; block +1..+2 := the FCB
                call    dout_pos
                ld      (hl), 0             ; position 0
                ret

; dout_dirpos -- the directory entry fat_dir_create / fat_find just located
; (FWR_DIRSEC/FWR_DIROFF) into the FCB's +25 as its ROOT INDEX, for CLOSE -- where
; the CF-3300 keeps it (D-COPYSLOW step 1a slice 5a, scratchpad/AE_bfiles_fcb.out:
; +25 = 2B after OPEN); it was the row's DOUT_DIRSEC / DIROFF, 4 B past the FCB.
dout_dirpos:
                ld      de, (FWR_DIRSEC)
                ld      hl, (FWR_DIROFF)
                call    dir_index
                ld      (ix+25), a
                ret

; (dout_mirror -- GONE with S10.E, 2026-10-19. It copied the FCB's size (+16)
; and random record (+33) into main's FAT_FILESIZE / FWR_BYTES after every OPEN
; and record write, as the CF-3300's LOF and LOC read its FCB (scratchpad/
; applof_run.out: after OPEN FOR APPEND on a 6 B file LOF 6, LOC 0; once a record
; is written, 256 and 256). LOF and LOC now read the FCB itself, through H_CHIN
; ops 6 / 8 (disk/fat.asm din_lofloc), so nothing in main has to be kept current.)

; hk_fmake -- OPEN FOR OUTPUT (H_FOPEN, FOPEN_SEL_MAKE). FCH_ACTIVE is the
; channel being opened (OPEN stores it); DISK_FCB_NAME the parsed 8.3 name. Creates
; (or truncates) the file through the same fat_dir_create main's fat_io_create
; used. Status 0 = open; otherwise the code is pending in DISKOP_ERR (main's
; oo_fail raises it).
hk_fmake:
                ei
                call    dsk_chan_ok         ; #7+: Bad file number (step 1b; SAVE ,A's channel 0 passes)
                ld      a, (FCH_ACTIVE)
                or      a
                jr      z, hk_asav          ; no channel: SAVE"name",A (below)
                call    dout_open
                jr      c, hfm_fail
hfm_create:                                 ; (hk_frnd's create joins here: D-DISKREREAD)
                push    ix
                pop     hl
                inc     hl
                call    fat_dir_create      ; HL = the 8.3 name; make or truncate
                jr      c, hfm_fail
hfm_ok:
                call    dout_dirpos         ; (S10.E: no LOF / LOC mirror -- they
hfm_zero:                                   ; (hk_asav ends here: D-DISKREREAD)
                xor     a                   ; read the FCB, din_lofloc)
                jp      hdl_answer          ; status 0, selector disarmed, claimed
hfm_fail:
                xor     a
                ld      (FOPEN_SEL), a      ; disarm, as hdl_answer does
                inc     a
                jp      hk_claim_status     ; status 1, the code pending

; hk_asav -- SAVE"name",A's create, S10 increment 3 (D-ASAVEDOUT). It arrives
; as an OPEN FOR OUTPUT (FOPEN_SEL_MAKE) with NO channel live: main parked the
; live one (fch_park), and OPEN itself always claims its channel first, so
; FCH_ACTIVE = 0 at hk_fmake is SAVE ,A and nothing else. The listing then
; streams through H_CHOUT and ends at H_CHCLOSE, whose no-channel arms below
; feed THIS ROM's sequential writer -- the fat_io_create / fat_io_putbyte /
; fat_io_close bodies hk_dpsave's engine already includes, buffering into
; FAT_DBUF a sector at a time exactly as main's resident copy did. So the file
; is the one main wrote, byte for byte (asavedev-acceptance), and main's
; write engine can go.
; 📍 NO SELECTOR OF ITS OWN, BECAUSE THERE WAS NO BYTE FOR ONE: the first cut
; added `cp FOPEN_SEL_ASAV / jp z,hk_asav` to hk_dpload's chain, and the
; region that chain sits in ($607B..$75A5) had 0 B free -- disk.rom assembled
; EMPTY. This fill had 752. The hook table enters through hk_chout_e /
; hk_chclose_e for the same reason: a live channel goes on into the
; unchanged bodies.
; ⚠️ NOT dout_open's 256 B record writer: that needs a channel row and a
; 265 B block, and SAVE ,A has neither -- the reference's #0 buffer would cost
; 267 B of FRE(0) here. The sequential writer needs no RAM of its own.
; hkf_pat -- D-FILESBARE (2026-10-09): FILES's pattern, or NONE. A non-empty
; pattern holding only blanks and an optional `A:` / `B:` lists the WHOLE disk on
; the CF-3300 -- `FILES " "`, `FILES "A:"`, `"a:"`, `"A: "` -- where the shared
; name builder (pdfcb) answered Bad file name; the empty string `FILES ""` IS 56
; there, and `"Q:"` is 62 (probes/disk/disk_probe_filesbare.py). Found 2026-09-05
; (namspc m.blank / m.drvbare) and deferred for MAIN bytes; FILES has lived in
; this ROM since D-DISKVERB4, and the builder's own rejection stays right for
; KILL / LOAD / SAVE (m.drvkill / m.drvload / m.drvsave). Sited in the fill: the
; FILES region is pinned full. in: STRSCR+1 = the staged pattern, '"'-ended.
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
                sub     'A'-1               ; D-DSKIB: 1 A:, 2 B: (a name instead: pdfcb rewrites it)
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
; hkp_sp -- out: A = (HL), the first non-blank. 💰 D-FOREIGNBASIC step 1a (2026-12-04): skip_sp (disk/fat.asm)
; is the same 7 bytes, so the name is an alias -- 7 B out of the $5C11 pin's region.
hkp_sp          equ     skip_sp

; df_first -- D-FILESNL (2026-10-09), the second rule: the SCREEN listing
; STARTS on a fresh row. After `PRINT "AB";` the CF-3300 puts the first name
; under AB, not beside it; zerobas fitted it on the row
; (probes/disk/disk_probe_filesnl.py `midline`). Only before the FIRST entry
; (DISKOP_STATUS still 0): after each later one df_emit's own end-of-row test
; has left the cursor at column 0 or with room. Sited here, in the fill, because
; the FILES walk sits in a region pinned full (disk.rom assembled EMPTY inline).
; Sets DISKOP_STATUS = 1 (at least one entry matched). HL (the entry) survives:
; df_out preserves it.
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

hk_asav:
                call    fat_io_create       ; mount, make or truncate, reset the cursor
                jr      c, hfm_fail         ; status 1, the code pending
                call    f0_fill             ; FCB #0, as the CF-3300 (S6b)
                call    a0_ix               ; 🔨 S6d: the listing is CHANNEL #0's, as on the
                call    dop_link            ; CF-3300 -- block #0 linked to FCB #0, position 0
                                            ; (D-ASAVEFAT's FAT hold, FAT_DEFER := 4, is gone: D-COPYSLOW
                                            ; step 3 S3 -- the FAT is written once at the end, hcc_entry's)
                jr      hfm_zero            ; status 0, selector disarmed, claimed (D-DISKREREAD
                                            ; 2026-11-26: hfm_ok's `xor a / jp hdl_answer`; 2 B)
hk_chout_e:
                push    af
                ld      a, (FCH_ACTIVE)
                or      a
                jr      z, hco_asav         ; no channel: SAVE ,A's listing
                pop     af
                jp      hk_chout            ; a channel: its 256 B record writer
hco_asav:
                pop     af
                ei                          ; as hk_chout's own entry
                or      a
                jr      nz, hco_byte        ; one byte
                ; D-ASAVELINE: A = 0 is main's print_dbwin handing over a whole
                ; 0-terminated window at HL (a listing never carries a $00). Each
                ; byte takes the one-byte path below, a 66 or a DSKIO fault raising
                ; from inside it exactly as before -- the unwind discards the frame.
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
                ; 🔨 D-COPYSLOW 2.4b-5 S6d (2026-12-01; Joost "Channel #0, measure FDC"): the byte goes
                ; into channel #0's record -- block #0, written 256 B at a time by dout_write at FCB #0's
                ; random record, the OUTPUT channel's own writer -- as the CF-3300 writes SAVE ,A
                ; (scratchpad/AE_bfiles_kind3.out: block #0 fills; AE_fdcchan.out: its FDC commands are
                ; exactly PRINT#'s). It was fat_io_putbyte through the FWR_* cells. A failed record write
                ; raises from dout_write (never returns); its disk-full stamp is dwr_fail's (D-ASAVEFULLSTAMP).
                push    af
                call    a0_ix
                pop     af
                call    dout_put
                or      a                   ; NC: stored (claimed below)
hco_tail:
                jp      c, dwr_raise        ; 66 (full) or a DSKIO code, pending
                scf                         ; claimed
                ret
; SAVE ,A's end: the partial sector, then the directory entry (size, first
; cluster). The Ctrl-Z is main's -- the listing's last byte, as before.
hk_chclose_e:
                ld      b, a                ; S10.D: the caller's mode -- main's fdcc_disk
                                            ; crosses with A = FCH_MODE (3 or 4; S10.C: 1 too)
                ld      a, (FCH_ACTIVE)
                or      a
                jp      nz, hk_chclose      ; a channel: Ctrl-Z, record, entry
                ei
                ; 🔨 S6d: channel #0's close -- the partial last record (dout_write), THEN the entry
                ; from FCB #0, THEN the FAT (hcc_entry -> fat_dir_update -> img_flush: the CF-3300's
                ; order, D-COPYSLOW step 3 S3 -- it was the held FAT sector first, D-ASAVEEND's)
                call    a0_ix
                call    dout_part           ; the partial record; raises on a failure (dwr_fail)
                call    hcc_entry           ; the entry (first cluster, size, the date), then the FAT;
                jr      hco_tail            ; CF: a write failed, its code pending

; hk_fapp -- OPEN FOR APPEND (H_FOPEN, FOPEN_SEL_APND), S10.B increment 2. A
; MISSING file is refused, as main's own APPEND open refused it (D-APPMISS). The
; FCB resumes at the last WHOLE record: random record = the size rounded down to
; 256, and that record's bytes are re-loaded into the block -- a size that is a
; whole number of records re-loads the last record entire at position 0, its
; offset one record back, so the next bytes OVERWRITE it from its start: 256 B
; + APPEND "X" is 256 B, "X" CR LF ^Z over its first four, as on the CF-3300
; (D-COPYSLOW step 1, scratchpad/AE_bfiles_u2.out; Joost "Copy the CF exactly" --
; zerobas used to rewrite it and append, DOUT_RFULL). A trailing Ctrl-Z is
; stepped back onto, so the next byte overwrites it: "first\r\n\x1a" + APPEND
; "second" -> "first\r\nsecond\r\n\x1a" (disk_probe_append.py, the CF-3300).
; The size field keeps the file's size (LOF), the random record is LOC: 6 and 0
; after OPEN FOR APPEND on a 6 B file, as on the CF-3300 (applof_run.out).
hk_fapp:
                call    hk_openfind         ; FAT_FIRSTCLUS / FAT_FILESIZE / the entry
                jr      nc, hfa_found
hfa_nf:                                     ; S10.C: hk_finp's refusal too (disk/fat.asm)
                ld      a, 53               ; not found: refused, `File not found`, as
                ld      (DISKOP_ERR), a     ; main's own APPEND open raised it (its
                jp      hfm_fail            ; df_or_loaderr keyed on fat_find's OP)
hfa_found:
                call    set_first           ; the row's first cluster (D-DISKREREAD)
                ld      hl, (FAT_FILESIZE)
                ld      (ix+16), l
                ld      (ix+17), h          ; the size (a 64 KB file at most, as
                                            ; main's engine took it)
                ld      a, h
                or      l
                jp      z, hfm_ok           ; empty: nothing to resume (jp: hk_asav's
                                            ; block now sits between)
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
                ld      (ix+30), c          ; the cluster's index in the chain (+30, the CF's)
                ld      (ix+31), 0
                ld      (FWR_SECIDX), a
                ld      hl, (FAT_FIRSTCLUS) ; = the row's DOUT_FIRST (set_first above; 3 B)
                ld      b, c                ; C clusters on (C <= 127: inc b cannot wrap; 3 B)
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
                jp      c, hfm_fail
                ld      hl, FAT_DBUF
                bit     0, (ix+34)          ; the sector's second half?
                jr      z, hfa_src
                inc     h
hfa_src:
                push    hl
                call    rnd_rec             ; D-DISKREREAD (2026-11-26): dout_pos +3
                ex      de, hl              ; DE = the record
                pop     hl                  ; HL = its bytes on disk
                ld      c, b
                ld      b, 0
                dec     c                   ; D-DISKREREAD (2026-11-26): BC = B, or 256
                inc     bc                  ; for B = 0 (C $FF + 1 carries into B); 3 B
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
                                            ; the next bytes go OVER it, as the CF-3300's)
                jp      hfm_ok


; dout_put -- store A in the record at the position; write the record when it
; is full. The position has already wrapped to 0 when that write runs, so a full
; record whose write FAILS is DROPPED and the next PRINT# starts a fresh one --
; the CF-3300's face (D-COPYSLOW step 1, Joost "Copy the CF exactly"; it used to
; be retried, DOUT_RFULL). IX = the row. Raises on a failed write (never returns then).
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
                ld      hl, 256             ; FALLS INTO dout_write

; dout_write -- write the record -- all 256 B of it, as the CF-3300 writes its record
; buffer; HL (1..256) is its FILL, what the random record advances by -- at the random record
; (FCB +33, a byte offset: RS = 1), which is a whole number of records, so the
; record is one HALF of a 512 B sector -- the first half when its bit 8 is 0. The
; engine's write cursor (DOUT_CLUS/FIRST/SECIDX) goes into this ROM's FWR_*
; for fat_flush_data_sector, which allocates and links a cluster when one is
; needed and writes FAT_DBUF; a first half is written padded and the cursor
; stepped BACK onto its sector (as fat_detach_channel does), so the second
; half re-reads it and completes it. On success: random record += HL, size :=
; max(size, random record) -- WRBLK's own rule, and the CF-3300's LOF, which
; H_CHIN op 6 reads from here (S10.E: no mirror in main any more); out A = 0,
; CF = 0. On failure raise what is pending --
; 66 from fac_full, or a DSKIO code -- through main's disk_error, the row as
; it was. IX = the row (kept).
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
                call    rnd_rec             ; HL = the record (D-DISKREREAD 2026-11-26:
                                            ; dout_pos +3, spelled out here and at hfa_src; 6 B)
                ; the WHOLE 256 B record goes to the sector, whatever its fill: the CF-3300 writes
                ; its record buffer entire (APPEND to an exact 256 multiple keeps the reloaded bytes
                ; past the new ones -- D-COPYSLOW step 1, closefail app256); the count (still on
                ; the stack) moves the random record and the size only
                ld      bc, 256
                ldir
                ld      hl, -FAT_DBUF
                add     hl, de              ; 256, or 512 with the first half (DE = FAT_DBUF(+256) + 256; 6 B)
                ld      (FWR_BUFLEN), hl
                call    fat_flush_data_sector
                pop     bc                  ; BC = the count
                jr      c, dwr_fail
                                            ; (no step back onto a half-written sector any more:
                                            ; the next write derives its sector from the random
                                            ; record -- dwr_secidx, D-COPYSLOW step 1a slice 5b)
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
                inc     (ix+30)             ; a new one: its index moves on (+30, the CF's)
                jr      nz, dk_clus
                inc     (ix+31)
dk_clus:
                call    set_c28
                ld      hl, (FWR_FIRST)
                call    set_hl_first        ; (3 B)
                call    get_rr
                add     hl, bc
                call      set_rr          ; the random record (64 KB: the size
                                            ; field's high word stays 0, as below)
dwr_szcmp:                                  ; (wrrnd_extend's compare too, D-P1NONEXP's room: HL = the new size)
                ld      e, (ix+16)
                ld      d, (ix+17)
                ex      de, hl
                or      a
                sbc     hl, de              ; size - random record
                jr      nc, dwr_lof         ; the size already reaches it
                ld      (ix+16), e
                ld      (ix+17), d          ; size := the random record
dwr_lof:
                xor     a                   ; A = 0, CF = 0: dout_mirror's old exit
                ret                         ; (S10.E), which no caller reads

; dout_secread -- FAT_DBUF := the sector at (FWR_CLUS, FWR_SECIDX). Cy = I/O.
; S10.D: its address arithmetic is clus_sec now, shared with the RANDOM record
; engine's chain walk (frnd_locate), which carried a second copy of it.
dout_secread:
                call    fwr_sec             ; DE = the sector
                jp      rs_dbuf
; fwr_sec -- DE = the absolute sector of the write cursor (FWR_CLUS / FWR_SECIDX); falls into clus_sec. Also
; ffds_haveclus's (basic/fat-prim-body.inc, disk.rom) -- 💰 D-FOREIGNBASIC step 1a (2026-12-04): 6 B, and 0 here.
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
                ; 🔁 D-COPYSLOW step 1 (2026-11-28): a FAILING CLOSE is recognised by the
                ; CF-3300's own mark, not by a flag of ours -- hk_chclose sets the block's
                ; +0 mode to 4 (RANDOM) before its writes, so +0 = 4 while FCH_MODES is
                ; not yet 4 is that close (a RANDOM channel's own failure has both = 4 and
                ; only raises; a PRINT#'s has +0 = 2). FCH_MODES then becomes 4 too, so the
                ; NEXT CLOSE is a random-mode close -- the entry only: it succeeds on a full
                ; disk and fails again on a write-protected one, the CF's two measured faces
                ; (scratchpad/AE_bfiles_u2.out; the DOUT_DEAD bit that used to do this freed
                ; the channel silently on BOTH).
                ; 🔨 D-COPYSLOW step 3 S3 (2026-12-01): the allocator commits NOTHING to disk now (the image is
                ; dirty until a write-back), so up to here the disk's FAT has none of this chain -- the CF's own
                ; state -- unless an operation in between wrote the image back; the release below is in the image,
                ; and the next write-back (this channel's random-mode CLOSE: hcc_entry) writes it. No write-back
                ; here: this close writes no entry, so entry (0/0) and disk FAT cannot disagree.
                ; 🔴 D-PRINTFULLSTAMP (2026-10-06): a FAILING CLOSE commits nothing, as the CF-3300's: MSX-DOS 1
                ; writes the FAT at close, so a close that fails leaves the entry
                ; 0/0 AND the clusters free (scratchpad/savefull_run.out: FAT[714]
                ; 000 there, FFF here). Our allocator commits each cluster as it
                ; takes it, so the chain is released here; the entry was never
                ; updated (the directory is written only by a CLOSE that succeeds).
                ; A PRINT# failure keeps the chain: the channel is still open, and
                ; a later CLOSE retries. The pending code (66 / a DSKIO one) is held
                ; across the freeing, whose successful reads clear DISKOP_ERR.
                ; 🔨 D-COPYSLOW 2.4b-5 S6d: CHANNEL #0 (SAVE ,A) on a FULL disk keeps what is
                ; already on it -- the CF-3300 stamps SA.BAS with the 1024 B that fit
                ; (D-ASAVEFULLSTAMP, scratchpad/savefull_run.out; diskfull-acceptance `astamp`):
                ; the entry from FCB #0, whose size is the records written. Only for 66; an I/O
                ; fault leaves the entry. hcc_entry's own failure changes the code: no loop.
                ld      a, (FCH_ACTIVE)
                or      a
                jr      nz, dwf_ch
                ld      a, (DISKOP_ERR)
                cp      66
                jr      nz, dwr_raise
                call    hcc_entry           ; (its successful DSKIO cleared the code)
                ld      a, 66
                jr      dwr_seterr
dwf_ch:
                call    dout_blk
                ld      a, (hl)
                cp      4
                jr      nz, dwr_raise       ; not a closing channel (a PRINT#'s failure keeps the chain)
                ld      a, (FCH_ACTIVE)
                add     a, low FCH_MODES    ; FCH_MODES[0..15] share a page (💰 FB-ROOM (2026-12-03), 2 B)
                ld      l, a
                ld      h, high FCH_MODES
                ld      a, (hl)
                cp      4
                jr      z, dwr_raise        ; a RANDOM channel's own close: raise only
                ld      (hl), 4             ; the channel is RANDOM now, as the CF-3300's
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

; hk_chclose -- CLOSE of a disk channel (H_CHCLOSE), B = its mode. OUTPUT /
; APPEND: Ctrl-Z, the last record, the directory entry; RANDOM (S10.D): the entry
; only; INPUT (S10.C): nothing. A failing OUTPUT / APPEND close leaves the channel
; OPEN in RANDOM mode, as the CF-3300's (its block +0 goes 2 -> 4; D-COPYSLOW step 1,
; scratchpad/AE_bfiles_u2.out): a re-OPEN is 54 and the NEXT CLOSE is a random
; close, the entry only -- it frees the channel on a full disk (D-DISKFULL's face)
; and fails again on a write-protected one.
hk_chclose:
                ei
                call    dout_live
                ld      a, b
                cp      4
                jr      z, hcc_stamp        ; S10.D: RANDOM -- the entry only, once
                                            ; (D-PUTDIR); a failure raises through
                                            ; dwr_fail, DOUT_DEAD clear, the channel
                                            ; still open -- fdcc_rnd's old face
                dec     a
                jr      z, hcc_done         ; S10.C: INPUT (1) -- nothing to write; the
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
                jr      c, dwr_fail         ; (in reach again: scratchpad/jr_mapper_disk.py, D-DISKCARVE 2026-12-02)
hcc_done:
                call    dout_blk
                ld      (hl), 0             ; a CLOSE that succeeds leaves the block's +0 mode 00, as the
                                            ; CF-3300's (D-COPYSLOW step 1, scratchpad/AE_bfiles_u2.out)
                scf                         ; claimed; main frees the channel
                ret
; dout_part -- the FCB at IX's partial last record, if any, to the disk (dout_write; a failure raises through
; dwr_fail, an unwind -- the extra return address is dropped with the rest). Its two callers' common
; middle (💰 FB-ROOM (2026-12-03): hk_chclose_e and hk_chclose, 8 B).
dout_part:
                call    dout_pos
                ld      a, (hl)
                or      a
                ret     z                   ; the record ended exactly: nothing partial
                ld      l, a
                ld      h, 0
                jp      dout_write
; hcc_entry -- the directory entry of the file the FCB at IX holds, once: +25 the root index (dout_dirpos)
; -> FWR_DIRSEC / DIROFF, +26 the first cluster -> FWR_FIRST, then the size (+16..19) and fat_dir_update
; (close_size_upd; it dates the entry as the CF-3300 dates a written file). CF = a failed write, A $FF.
; Factored out of hk_chclose's hcc_stamp (D-COPYSLOW 2.4b-5 S6d): SAVE ,A's close and its disk-full stamp.
hcc_entry:
                call    root_pos_ix
                ld      (FWR_DIRSEC), de
                ld      (FWR_DIROFF), hl
                call    ix_fwr_first
                push    ix
                pop     hl
                jp      close_size_upd

; wrblk_fcbstate -- D-BLKIOPERCALL (2026-10-08): WRBLK's per-call state from the
; FCB instead of a mount and a find. The geometry is mounted only when it has
; never been read (RDBLK's own rule, k47b2_seek); M30's allocation hint gets the
; per-operation reset fat_mount gave it; FAT_FIRSTCLUS from +26, FAT_FILESIZE
; from +16..19 (wrblk_fcb_keep writes both after every call, FOPEN / FMAKE before
; the first); and the directory entry for fat_dir_update from +25, the root
; index FOPEN / FMAKE filled -- sector FIRSTROOT + index / 16, offset (index mod
; 16) x 32, close_read's arithmetic.
;   in: IX = the FCB copy; out: CF = the mount failed
; 🔨 D-COPYSLOW step 3 S2 (2026-12-01): the "never mounted" test is mnt_if's, which also mounts when drive A's
; image has been invalidated (img_inval) since.
wrblk_fcbstate:
                call    mnt_if
                ret     c
                call    fcb_fatst           ; the chain and the size, from the FCB
                call    root_pos_ix         ; the entry's root index (ix+25)
                ld      (BDOS_DIRSEC), de
                ld      (BDOS_DIROFF), hl
                or      a                   ; CF clear
                ret
; root_pos -- A = a root entry's index -> DE = its sector (FAT_FIRSTROOT + index / 16),
; HL = its offset in that sector ((index mod 16) x 32). Clobbers A. 💰 D-DSKFMT carve 20
; (2026-11-10): the same arithmetic stood inline in close_read and wfs_geom.
; root_pos_ix / ix_fwr_first -- 2026-12-03 (3 + 2 B): A := the FCB row's +25 (its root index) first; FWR_FIRST := the
; row's DOUT_FIRST (HL = it). The code above ends in `ret`: nothing falls in.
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
                jp      hl_x32            ; HL = (index mod 16) x 32 (tail call:
                                          ; D-DISKREREAD 2026-11-26, 1 B)
; dta_rec / dta_chunk -- SECTOR_BUF + HL := RECSIZE (dta_rec) or BC (dta_chunk) bytes
; from the DTA (BDOS_DTA). Out: HL / DE past the source / the destination, BC = 0.
; 💰 D-DSKFMT carve 22 (2026-11-10): it stood inline in bsw_m34_buffer, wrrnd_body and
; wrblk's chunk copy.
; 🔴 D-P1WRITE (2026-11-27): THE COPY GOES THROUGH P1_BLIT (page 1 = RAM), as the read side's
; does (bsr_have, dta_put). A plain LDIR read a DTA in $4000-$7FFF with THIS ROM in page 1, so
; an MSX-DOS program writing from page 1 wrote the disk ROM's bytes: COPY of a 32 KB file put
; 16 KB of our ROM image into the copy and said "1 file copied" (scratchpad/AE_bigcopy32_new.out:
; 16320 of the 16384 bytes = build/disk.rom). Same size: `jp P1_BLIT` for `ldir` + `ret`.
; CLEAN-ROOM: our own code and the typed COPY's disk image against the CF-3300's.
dta_rec:
                ld      bc, RECSIZE
dta_chunk:
                call    hl_plus_dbuf        ; HL += SECTOR_BUF
                ex      de, hl              ; DE = SECTOR_BUF + HL
                ld      hl, (BDOS_DTA)      ; HL = the caller's bytes
                jp      P1_BLIT             ; LDIR with page 1 = RAM; HL / DE past, BC = 0



