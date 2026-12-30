; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; Directory search (SFIRST / SNEXT), GETALLOC and the FCB-close bodies.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.

; ===== runtime directory search (BDOS SFIRST $11 / SNEXT $12) =============
; sfirst_body / snext_body / dirscan_match: the bodies behind the $4FB8 (SFIRST) / $5006 (SNEXT) page-1 kernel
; entries. They walk our own root directory (fat_mount, then the same sector / entry loops as fat_find), match
; each 8.3 name against the search-FCB pattern (`?` = any one character), copy the found entry (drive byte +
; 32-byte image) to the runtime DTA, and keep the scan position in BDOS_SRCHIDX so SNEXT resumes where the
; prior call stopped. Return A=$00 found / A=$FF exhausted (flags irrelevant to the caller;
; tier2-m19-spec.md §2.4).
;
; Black-box contract (tier2-m19-spec.md §2/§4, call-sequence captures):
;   - entry DE -> the kernel's search-FCB copy: drive byte at +0, 11-byte 8.3 name pattern at +1..+11
;     (DIR issues all-? and lists every entry) (§2.3/§4.5).
;   - the runtime DTA base is the kernel's current-DTA pointer, the work-area word DOS_DTAPTR ($F23D),
;     read fresh each call (§4.1). It receives one drive byte (current drive + 1) then the entry (§4.4).
;   - which entries are seen by their attribute: attr_hl's rule. COMMAND.COM's formatter does the
;     "nn files" count (§4.4/§7).
; CLEAN-ROOM: our own dir walk over our own fat_* layer and the published FCB / directory-entry /
; SFIRST-SNEXT contract; the stock routine's internals were never decoded, only entry/exit registers, call
; counts and one-sided DATA reads of our own memory. See docs/tier2-m19-spec.md.

; setdta_cache_body: the $5058 kernel SETDTA-time entry. Stores the new DTA pointer into DOS_DTAPTR ($F23D),
; so the SFIRST/SNEXT bodies read the runtime DTA from a fixed cell. Reached from the fixed $5058 veneer
; (jp setdta_cache_body).
; CLEAN-ROOM: our own DE->$F23D store plus the observed entry DE=DTA / write-$F23D contract; no stock
; routine internals decoded. See docs/tier2-m19-spec.md.
;   in:  DE = new DTA pointer ; out: ($F23D) := DE ; all registers preserved


; sf_dev -- SFIRST's first act: the scan starts at entry 0. A device name (dev_name: CON, AUX, NUL, LST, PRN,
; whatever the extension) is found here, as the CF-3300 finds it: A 0 and the DTA from a made-up entry -- the
; name, a blank extension, the device code where the attribute goes (the DTA's +13), today's date, zeros --
; through dsm_found, with the index 0, so SNEXT goes on past it. The search FCB is not written.
; Evidence: evidence/DEVNX3_run1.out (COMMAND.COM's COPY CON X searches its source first:
; evidence/COPYCON_bdoswatch.out).
sf_dev:
                ld      a, $FF
                ld      (BDOS_SRCHIDX), a
                call    dev_name            ; Z: a device; HL = its row's end in dev_tab, C
                ret     nz
                pop     af                  ; the body's return: answered here
                ld      a, c
                add     a, $FA
                push    af                  ; the device code
                push    hl
                call    dtag_clr            ; the entry is built over FAT_MBUF
                ld      hl, FAT_MBUF
                ld      bc, 31
                xor     a
                ld      (BDOS_SRCHIDX), a
                call    fill                ; the entry := 32 zeros
                ld      hl, FAT_MBUF + 3
                ld      b, 8
sfd_sp:
                ld      (hl), ' '
                inc     hl
                djnz    sfd_sp              ; +3..10 blanks; HL = +11
                pop     de                  ; DE = the row's end
                pop     af
                ld      (hl), a             ; +11 the device code
                ex      de, hl
                dec     hl
                dec     hl
                dec     hl
                ld      de, FAT_MBUF
                ld      c, 3                ; (B = 0)
                ldir                        ; +0..2 the name
                call    date_fat_word
                ld      (FAT_MBUF + 24), de ; +24..25 the date
                ld      hl, FAT_MBUF
dsm_found:
                ld      de, (DOS_DTAPTR)    ; DE = runtime DTA base
                ld      a, d
                and     $C0
                cp      $40
                jr      nz, dsm_fcb
                ; Into page 1, the RAM under this ROM, the CF-3300 writes the raw directory entry at DTA+1, +0 untouched.
                ; Evidence: evidence/srchfcb_ref.out.
                inc     de
                ld      bc, 32
                call    P1_BLIT
                jr      dsm_done
dsm_fcb:
                ; HL = matched 32-byte directory entry. Build the runtime DTA as the MSX-DOS SFIRST/SNEXT
                ; "found FCB" (drive + unopened FCB), matching stock in every field COMMAND.COM's DIR reads
                ; (name, attribute, time, date, first cluster, size). Layout pinned black-box against stock's
                ; DTA and a readwatch of the DIR formatter's DTA reads (§4.4):
                ;   DTA[0]      = drive (the searched drive + 1)
                ;   DTA[1..11]  = entry[0..10]  (11-byte 8.3 name)
                ;   DTA[12]     = 0  (FCB extent/EX)
                ;   DTA[13]     = entry[11]     (attribute)
                ;   DTA[14]     = 0, DTA[15] = 0
                ;   DTA[16..32] = entry[15..31] (raw: the CF-3300 copies 15..21 too)
                ; The attribute must be at DTA[13]: that is what lets DIR filter volume-label / subdir entries
                ; and count "nn files"; a verbatim raw entry (attribute at DTA[12]) breaks the filter.
                ; CLEAN-ROOM: our own field copy from our own dir walk into the published FCB-result layout.
                push    hl                  ; save entry ptr
                push    de                  ; save DTA base
                ; zero DTA[0..32] (33 bytes) so all gap/unset fields are $00.
                ld      h, d
                ld      l, e                ; HL = DTA base = DE
                ld      bc, 32
                xor     a
                call    fill
                pop     de                  ; DE = DTA base
                pop     hl                  ; HL = matched dir entry
                ; DTA[0] = the searched drive + 1: the FCB's, or the current one for drive code 0. The mount
                ; above selected it into DSK_CURDRV (0 A:, 1 B:), so `B>` with an FCB naming A: gives 1, as
                ; the CF-3300 does; COMMAND.COM runs a program by opening this entry.
                ld      a, (DSK_CURDRV)
                inc     a
                ld      (de), a
                inc     de                  ; DE = DTA+1
                ; DTA[1..11] = entry[0..10] (name)
                call    ldir_11             ; HL = entry+11, DE = DTA+12
                ; DTA[12] stays 0; DTA[13] = entry[11] (attr)
                inc     de                  ; DE = DTA+13
                ldi                         ; entry[11] = attribute; HL = entry+12, DE = DTA+14
                ; DTA[14] stays 0; DTA[16..32] = entry[15..31]: the CF-3300 copies entry[15..21] raw too
                ; (a PC-made disk's creation / access dates; DIR never reads them). Both pointers walk on
                ; from where ldir_11 left them.
                ; Evidence: probes/disk/dosl/d4dir.asm, evidence/dosl_d4_3.out.
                inc     hl
                inc     hl
                inc     hl                  ; HL = entry+15
                inc     de
                inc     de                  ; DE = DTA+16
                ld      bc, 17
                ldir                        ; -> DTA[16..32]
                ld      hl, -4
                add     hl, de              ; the size, DTA +29
                call    rec_cnt
                ld      hl, (DOS_DTAPTR)
                ld      bc, 15
                add     hl, bc
                ld      (hl), a             ; +15 = the record count
dsm_done:
                xor     a                   ; A = $00 = found
                ret



; --- relocated bodies (tier2-m24-fclose-multicluster-spec.md §6) --

; xb_inst -- copy the transfer block to XFER. Clobbers BC, DE, HL.
xb_inst:
                call    put_block
                dw      xb_end - xb_blk, XFER
; xb_blk .. xb_end, the transfer block, is position-independent: inside it only `jr` / `djnz`, and the absolute `call`s of xb_ram are
; made at XFER, where nothing else runs them. The same bytes move a sector from this ROM (xb_go, IY = FDC_STATUS)
; and, copied to XFER ($EF95, xb_inst) for a buffer in pages 0-1, through the page-2 window (IY = FDC_STATUS +
; $4000). Both references move such a sector with code in that page-3 area, page 1 RAM and the interface in page
; 2, and switch both pages with ENASLT. Evidence: evidence/AE_pagecase_ram.out, evidence/AE_pagecase_slotw.out.
xb_blk:
; xb_ram -- (at XFER only) page 2 := this ROM (its registers at $BFxx), page 1 := the RAM, both with ENASLT ($0024:
; the BIOS's under BASIC, BR_ENASLT's page-3 switch under MSX-DOS); xb_go with C = 0 (no windows: an interrupt's
; slot restore would undo the switch); then page 1 := this ROM, page 2 := the RAM. In: B = the command, HL = the
; buffer. Clobbers every register but IX; IY = FDC_STATUS + $4000.
                push    hl
                push    bc
                ld      a, (HOOK_SLOT)
                ld      h, $80
                call    $0024               ; page 2 := this ROM
                pop     bc
                pop     hl
                call    WA_SEG_RAM          ; page 1 := the RAM
                ld      c, 0                ; masked: page 1 is not this ROM (IY: dskio_route's)
                call    XFER + (xb_go - xb_blk)
                call    WA_SEG_ROM          ; page 1 := this ROM
                ld      a, (RAMAD0 + 2)
                ld      h, $80
                jp      $0024               ; page 2 := the RAM
; xb_go -- the data phase of the command B just issued (CMD_READ or CMD_WRITE): 512 bytes from / to (HL), HL past them.
; Ends at the 512th byte or when the command ends first (the status then says why). IY = the registers (+0 status,
; +3 data). C = 0: interrupts stay off. Else D is how often (0: 256), and the wait for the FIRST byte lets a pending interrupt in after 256 looks at the
; status, 4.4 ms: the next sector on the track has come by then (4.2 ms), so a run of sectors is never disturbed. An interrupt
; that meets the first byte costs the sector and a turn of the disk. On an MSX2 it takes 2 ms, on an MSX1 mostly 0.6. So on
; an MSX1 it is let in every 4.4 ms, as keys are read at each third one only, and else once: the CF-3300 lets
; interrupts in while it waits, the NMS 8250 does not. A byte has to be taken within 32 us (114 T-states) of its DRQ: a look and
; the way to the byte take 109. Clobbers A - E but keeps IX, IY.
; Evidence: evidence/diskwait_probe.out, evidence/fdcseq_win_diag.out, evidence/fdcdi_full.out.
xb_go:
                ld      e, 2                ; two 256-byte halves
                ld      a, b
                ld      b, 0                ; djnz 0 -> 256 iterations
                cp      CMD_WRITE           ; Cy: a read, kept until the first byte
                inc     c
                dec     c
                jr      z, xb_masked
xb_poll:
                ld      a, (iy+0)
                bit     1, a                ; DRQ?
                jr      z, xb_none
                jr      nc, xbw_byte
xbr_byte:
                ld      a, (iy+3)
                ld      (hl), a
                inc     hl
                djnz    xbr_wait
                dec     e
                ret     z
xbr_wait:
                ld      a, (iy+0)
                bit     1, a                ; DRQ?
                jr      nz, xbr_byte
                bit     0, a                ; BUSY?
                jr      nz, xbr_wait
                ret                         ; ended without a DRQ
xb_none:
                dec     c
                jr      nz, xb_poll
                bit     0, a                ; BUSY?
                ret     z                   ; ended without a DRQ
                ei
                nop                         ; a pending interrupt is taken here
                di
                dec     d
                jr      nz, xb_poll         ; (Cy as it was)
xb_masked:
                jr      c, xbr_wait
xbw_wait:
                ld      a, (iy+0)
                bit     1, a                ; DRQ?
                jr      nz, xbw_byte
                bit     0, a                ; BUSY?
                jr      nz, xbw_wait
                ret
xbw_byte:
                ld      a, (hl)
                ld      (iy+3), a
                inc     hl
                djnz    xbw_wait
                dec     e
                jr      nz, xbw_wait
                ret
xb_end:

; dskio_route -- where this sector's 512 bytes at HL go. Keeps BC, DE, HL.
;   pages 2-3: IY = FDC_STATUS (from this ROM), Cy = 0;
;   wholly in pages 0-1: IY = FDC_STATUS + $4000 (through XFER), Cy = 0;
;   across $8000: IY = FDC_STATUS, Cy = 1: through FAT_MBUF (the caller moves the
;   bytes with P1_BLIT).
dskio_route:
                ld      iy, FDC_STATUS
                ld      a, h
                add     a, a
                ccf
                ret     nc                  ; pages 2-3
                call    gate
                jp      nz, drt_g           ; (disk/driver.asm) behind another disk ROM XFER is not ours
                ld      a, l
                add     a, $FF              ; Cy: L <> 0
                ld      a, h
                adc     a, 0                ; the buffer's last byte is below $8000 iff this is below $7F
                cp      $7F
                ccf                         ; Cy: across $8000
                call    c, dtag_clr         ; the bounce overwrites FAT_MBUF
                ret     c
                ld      iy, FDC_STATUS + $4000
                ret
; bdos_seqwrite_body: bdos_seqwrite (tier2-m26-spec.md); disk/fat.asm's bdos_seqwrite is a 3-byte `jp` thunk
; to here, so the body stays clear of the canonical $30 WRABS dispatch address $4720. No external code jumps
; into bsw_ok/bsw_full/bsw_err/wrbytes_add_recsize's middle.
; Evidence: evidence/diskngram.py@75c35e018.
bdos_seqwrite_body:
                ; The writer's state comes from this FCB, per call, as WRBLK's (mnt_if + wrblk_seek): a
                ; mount if never mounted; then swr_pos
                ; (disk/driver.asm) walks to sector n. Nothing of a writer survives in a cell between calls:
                ; two FMAKE'd writers alternate, with BASIC's disk operations in between.
                ; No write mode: the CF-3300 takes SEQWRITE on an FCB that FOPEN opened, and writes at the FCB's
                ; record R (EX * 128 + CR), not at the size. The record goes to sector n = R >> 2 at
                ; (R AND 3) * 128; the sector is read first when it holds file bytes, and the size becomes
                ; max(size, (R + 1) * 128).
                call    mnt_if              ; IX = the FCB (wrseq_body)
                jp      c, bsw_err          ; the mount failed
                call    swr_r
                jp      c, swr_gap          ; past the end
                call    swr_pos
; HL := the file's bytes in sector n (WRBLK_CURSEC, swr_pos's): 512 before the size's sector, size AND 511 in it, 0
; past it. The sector is read first when it is not 0 (the record may land among file bytes: SEQWRITE writes at the
; FCB's record).
                ld      l, (ix+17)
                ld      h, (ix+18)
                call    hl_shr1             ; HL = size >> 9
                ld      de, (WRBLK_CURSEC)  ; DE = n
                or      a
                sbc     hl, de
                ld      hl, 0
                jr      c, sh_set           ; n past the size's sector: 0
                ld      h, 2
                jr      nz, sh_set          ; before it: 512
                ld      l, (ix+16)
                ld      a, (ix+17)
                and     1
                ld      h, a                ; in it: size AND 511
sh_set:
                push    hl                  ; [the file's bytes in it]
                ; Eager disk-full onset (tier2-m34-wrseq-diskfull-spec.md §3.1): at a sector start that would
                ; need a NEW cluster, confirm one is available before buffering/counting this record, as
                ; ffds_nopad_body's own needs-a-new-cluster test does, so the real allocation (at flush time)
                ; never fails after we have answered A=$00.
                ld      a, h
                or      l
                jr      nz, bsw_mid         ; mid-sector: cluster already validated
                ld      hl, (FAT_CURCLUS)
                ld      a, h
                or      l
                jr      z, bsw_first        ; no cluster yet (fresh file)
                call    spc_a
                dec     a
                ld      hl, FAT_CLUSSEC
                cp      (hl)
                jr      nc, bsw_m34_buffer  ; sector index < sectors per cluster: room in the current cluster
bsw_m34_needclus:
                call    fat_have_free_cluster ; Cy=0 a $000 cluster exists; Cy=1 none
                jr      nc, bsw_m34_buffer
bsw_full:                                   ; disk full before any buffering: A = 1, Cy = 1 on every way in
                jp      drv_one
                ; The FIRST cluster is claimed at record 0, not at the first sector flush: the CF-3300's FCB has
                ; +26 / +28 from its first SEQWRITE. The flush then finds FAT_CURCLUS set and FAT_CLUSSEC 0
                ; (FMAKE's) and writes into it. No free cluster: A = 1 before any buffering.
                ; Evidence: evidence/bdosfcb_run5.out.
bsw_first:
                ld      hl, 0               ; a new file: from cluster 2
                call    fat_alloc_cluster   ; HL = the cluster, marked end-of-chain
                jr      c, bsw_full
                call    set_hl_first
                ld      (FAT_CURCLUS), hl
                ; The writer keeps nothing in the shared buffer between calls: a record buffered here would be
                ; overwritten by another file's RDBLK (SECTOR_BUF is everyone's). Every record is written
                ; through; a mid-sector record re-reads the sector as far as it is written (dout_write's
                ; pattern).
                ; Evidence: evidence/seqmix_run1.out.
bsw_m34_buffer:
                call    dbuf_flush          ; a new sector: the held one is written first, as the CF-3300 does at this call
bsw_copy:
                ; copy RECSIZE bytes DTA -> SECTOR_BUF + (R AND 3) * 128 (the record's place in sector n, not
                ; the size's)
                call    fcb_rec             ; HL = R
                ld      a, l
                and     3
                rra                         ; (Cy = 0 from the `and`, as srl's)
                ld      h, a
                ld      a, 0
                rra
                ld      l, a                ; HL = (R AND 3) * 128
                call    dta_rec             ; DE = SECTOR_BUF + the record's end
                ld      hl, -SECTOR_BUF
                add     hl, de
                ex      de, hl              ; DE = the record's end in the sector
                pop     hl
                push    hl                  ; HL = the file's bytes in it
                or      a
                sbc     hl, de
                add     hl, de              ; Cy: the record ends past them, exactly when the file grows
                jr      nc, bsw_hold
                ex      de, hl
bsw_hold:                                   ; HL = where the rest of the sector is zeroed from
                push    af
                ; the sector is held, not written: the CF-3300 writes it when the writes leave it, at FCLOSE,
                ; DSKRST or WRBLK.
                call    wrseq_flush
                pop     de                  ; D's Cy in E
                jr      c, bsw_full         ; disk full / write error: the size stands
                pop     hl
                push    de
                pop     af
                call    c, swr_grow
                ; (no post-write fix-up: the next call re-derives FAT_CLUSSEC)
bsw_ok:
                xor     a                   ; A = $00 success
                ret
bsw_mid:
                call    dout_secread        ; (FAT_CURCLUS, FAT_CLUSSEC) -> FAT_DBUF
                jr      c, bsw_full
                jr      bsw_copy



wrrnd_body:
                call    dev_wr128           ; IX = kernel FCB-copy pointer, its drive (a device: answered there)
                call    rrnd_position       ; CR / EX: when the disk is full too
                jp      c, wrrnd_ext        ; past EOF: wrrnd_ext grows the file (WRBLK's machinery)
                ; SECTOR_BUF holds the record's sector (srd_pos loaded it, or found it there): the caller's
                ; record goes over its place, and the sector is held, not written. As the CF-3300, which
                ; issues no FDC command for a WRRND inside the file: the held sector goes out when another
                ; one is needed (dbuf_chk), or at FCLOSE / DSKRST, like WRSEQ's and WRBLK's.
                ; Evidence: evidence/WRRND_fdc.out.
                call    dta_from_dos
                ld      hl, (RDBLK_BUFPOS)
                call    dta_rec             ; the caller's record -> its place in SECTOR_BUF
                call    frs_head            ; DE = the sector (srd_pos found it: Cy = 0)
                call    dbuf_hold           ; held
                call    fcb_mark_written    ; +20..23 date/time, +24's 40h cleared
                call    wrrnd_extend        ; the size grows when the record ends past it (a size
                                            ; that is not a whole number of records)
wrrnd_ok:                                   ; (RDRND's and WRZER's success too)
                call    rdrnd_ex            ; CR / EX from RR, +14 := 0, +28..31 the record's cluster
wrrnd_zero:                                 ; (RDRND's success exit too)
                jp      fw_hl0              ; A = HL = 0, $F306 := 0, an `xor a`'s flags: rrnd_finish's own result for these
; wr1_at -- one record of 128 bytes at record HL by wrblk_body, which takes its record from +33..34 and its size from +14..15, 0 for
; 128: all four are put back. Out: A = WRBLK's answer, Z: 0. IX = the FCB copy.
wr1_at:
                ld      c, (ix+14)
                ld      b, (ix+15)
                push    bc
                ex      de, hl
                call    get_rr
                push    hl
                ex      de, hl
                call    set_rr
                xor     a
                ld      (ix+14), a
                ld      (ix+15), a
                push    ix
                pop     de
                ld      hl, 1
                call    wrblk_body          ; A = 0 ok / 1 disk full / 2 I/O
                pop     hl
                call    set_rr
                pop     hl
                call    set_ex
                or      a
                ret
; fcb_left -- what the file of the FCB at IX has from the position WRBLK_REC on: Cy = 1 the position is past its end; else
; HL = the low word, Z = there is no more than that. Clobbers A, DE.
fcb_left:
                ld      de, (WRBLK_REC)
                ld      l, (ix+16)
                ld      h, (ix+17)
                or      a
                sbc     hl, de
                ld      a, (WRBLK_REC + 2)
                ld      e, a
                ld      a, (ix+18)
                sbc     a, e
                ld      d, a
                ld      a, (ix+19)
                sbc     a, 0
                ret     c
                or      d
                ret
; --- conin_line_body - the $50E0 CONIN line routine (disk/docs/bdos/BUFIN.md) ---
; BDOS $0A's line read, with the template keys, as the CF-3300 does it (evidence/AE_buftmpl.out, AE_buftmpl_watch.out):
; the template is the buffer as it arrives ([DE+1] the count, [DE+2..] the characters; a count above the length [DE+0]
; is none), left untouched while keys are typed; the line is built at ED_LINE ($F459, the CF-3300's own address) and
; written into the buffer at Enter -- count, characters, CR. The state is in registers, as the CF-3300's:
; B the line's length, C the maximum, D the insert flag, E the template characters left, HL the template pointer.
; A graphic character is two bytes, $01 and $40..$5F, in the line and in the template alike: typed, copied, skipped and
; erased as one, and dropped when only one place is left. The searches of SELECT and CLS count bytes: they can stop
; between the two. Evidence: evidence/conkeys_probe.py.
; CLEAN-ROOM: the published BDOS $0A buffer layout and black-box readings (keys in; the buffers, the screen, and the
; write addresses and registers of the copy into the buffer out). No stock routine read or decoded.
;   in:  DE = buffer base ; out: buffer filled (func-$0A layout); BC/DE/HL preserved
conin_line_body:
                push    bc
                push    hl
                push    de                  ; the buffer, on top of the stack while keys are typed
                ex      de, hl
                ld      a, (hl)
                ld      c, a                ; C = the maximum
                inc     hl
                cp      (hl)
                jr      c, ed_none          ; a count above the maximum
                push    hl
                ld      e, (hl)
                ld      d, 0
                add     hl, de
                inc     hl
                ld      a, (hl)
                pop     hl
                cp      $0D                 ; the template ends in a CR
                jr      z, ed_top
ed_none:
                ld      (hl), 0             ; no template
ed_top:                                     ; (ESC / ^U / HOME start over here)
                pop     hl
                push    hl                  ; HL = the buffer
                inc     hl
                ld      e, (hl)             ; E = the template's length
                inc     hl                  ; HL = its first character
                ld      b, 0                ; an empty line
                ld      d, b                ; insert off
ed_key:
                call    ed_one
                jr      ed_key
; fdc_seek -- seek to track D, wait. Entered only by `call`.
fdc_seek:
                ; No seek when the head is already on track D: with verify, each seek's ID read
                ; lets the wanted sector pass (about a rotation lost per sector): a 32 KB COPY issued
                ; 380 seeks for 380 sector commands, the CF-3300 5, and took 86.5 s to its 21.8. A stale Track
                ; register costs one failed attempt, which restores and seeks again (fdc_again).
                ; CLEAN-ROOM: WD2793 datasheet; own code.
                ; Evidence: evidence/AE_copyslow_fdc32.out.
                ld      a, (FDC_TRACK)
                cp      d
                ret     z               ; on track: nothing to do
                ld      a, d            ; track number via the Data register
                ld      (FDC_DATA), a
                ld      a, CMD_SEEK
                jp      fdc_cmd         ; fdc_restore's store
