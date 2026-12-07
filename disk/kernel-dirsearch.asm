; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; Directory search (SFIRST / SNEXT), GETALLOC and the FCB-close bodies.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== runtime directory search (BDOS SFIRST $11 / SNEXT $12) =============
; sfirst_body / snext_body / dirscan_match: the bodies behind the $4FB8 (SFIRST) / $5006 (SNEXT) page-1 kernel
; entries. They walk our own root directory (reusing fat_mount + the fat_find ff_secloop/ff_entloop structure),
; match each 8.3 name against the kernel's search-FCB pattern (with the ? wildcard), copy the found entry's
; drive byte + 32-byte directory image to the runtime DTA, and keep the scan position in BDOS_SRCHIDX so SNEXT
; resumes where the prior call stopped. Return A=$00 found / A=$FF exhausted (published SFIRST/SNEXT
; contract; the flags are irrelevant to the caller, tier2-m19-spec.md §2.4).
;
; Black-box contract (tier2-m19-spec.md §2/§4, callseq/capture):
;   - entry DE -> the kernel's search-FCB copy: drive byte at +0, 11-byte 8.3 name
;     pattern at +1..+11 (?=$3F matches any single char; DIR issues all-? -> lists
;     every entry). Observed DE=$DA40, [$DA40]=80 3F 3F ... (§2.3/§4.5).
;   - the runtime DTA base is the kernel's current-DTA pointer, the fixed work-area
;     word at DOS_DTAPTR ($F23D) (=$D403 here, set via the kernel's own SETDTA just
;     before the search); read fresh each call (§4.1). It receives one drive
;     byte (current drive + 1) then the 32-byte raw dir entry (observed: DTA=
;     01 <32-byte entry>, §4.4).
;   - no attribute filter except the volume label (dsm_entloop skips it, as the CF-3300): every other
;     non-$E5, non-$00 entry incl. subdir ($10) entries is returned; COMMAND.COM's formatter does the
;     "nn files" count, not us (§4.4/§7, verified against test.dsk).
; CLEAN-ROOM: our own dir walk over our own fat_* layer + the published FCB /
; directory-entry / SFIRST-SNEXT contract; the stock routine's internals (108/101
; page-1 PCs) were never decoded — only entry/exit registers, call counts, and
; one-sided DATA reads of OUR OWN memory. See docs/tier2-m19-spec.md.

; setdta_cache_body — the $5058 kernel SETDTA-time entry. Caches the new DTA
; pointer (DE) into the disk work-area cell DOS_DTAPTR ($F23D), so the SFIRST/SNEXT
; bodies can read the runtime DTA from a fixed cell. Register-transparent (like
; curdrv_body/wa_seg): preserves A/BC/DE/HL/IX/IY. Reached from the fixed $5058
; veneer (jp setdta_cache_body).
; CLEAN-ROOM: our own DE->$F23D store + the observed entry DE=DTA / write-$F23D
; contract; no stock routine internals decoded. See docs/tier2-m19-spec.md.
;   in:  DE = new DTA pointer ; out: ($F23D) := DE ; all registers preserved

; getalloc_body — the $505D kernel GETALLOC-time entry (tier2-m20-spec.md).
; BDOS $1B GETALLOC: return the volume's allocation geometry.
;
; Counts the $000 (free) entries of clusters 2..(rawTotal-1) with fcf_count
; (basic/fat-prim-body.inc, DSKF's count) over the RAM image the mount just loaded.
;
; It clears the dispatcher's HL-passthrough flag ($F306) before `ret`, loading the final A value after the
; clear: otherwise the kernel's common BDOS-exit path overwrites our HL with a mirror of our own A/BC.
;
; Any FDC read error takes the fail-safe exit (A=0 BC=$0200 DE=0 HL=0), as
; fat_total_clusters' own "report no free space" error posture.
;
; CLEAN-ROOM: our own FAT scan (fat_mount + fcf_count over the image) + the published
; GETALLOC A/BC/DE/HL contract (map.grauw.nl
; MSX-DOS BDOS functions) + the black-box-pinned $F306 dispatcher-flag semantics (no
; stock CODE decoded).
;   out (success): A=(FAT_SECPERCLUS) BC=$0200 DE=total data clusters
;                  HL=free-cluster count ; ($F306):=$00
;   out (fail-safe): A=0 BC=$0200 DE=0 HL=0
getalloc_body:
                ; Under MSX-DOS the drive E names (0 the current, 1 A, 2 B) is the operation's: fat_mount selects
                ; it, asking for B's diskette on one drive as the CF-3300 does (scratchpad/AE_getalloc_b_scr.out);
                ; fcb_drv's rule. Under BASIC the cell is its parser's: left.
                in      a, ($A8)
                and     3
                jr      z, ga_mnt
                ld      a, e
                ld      (DK_FCB_DRV), a
ga_mnt:
                call    fat_mount               ; geometry -> FAT_* scratch, the FAT -> its image
                jr      c, ga_fail
                ld      bc, $FFFF               ; no limit
                call    fcf_count               ; DE = free clusters
                ex      de, hl                  ; HL := free-cluster count (final)
                call    fat_total_clusters      ; DE := rawTotal
                dec     de
                dec     de                       ; DE := total data clusters (final)
                call     clr_f306   ; clear the dispatcher's HL-passthrough flag
                ld      a, (FAT_SECPERCLUS)      ; A := sectors/cluster (final)
                jr      ga_bc
ga_fail:
                call     clr_f306   ; clear here too, as the success path (A = 0 already forces free_bytes = 0)
                ld      d, a                     ; DE = HL = 0 from clr_f306's A = 0
                ld      e, a
                ld      h, a
                ld      l, a
ga_bc:
                ld      bc, $0200                ; BC := bytes/sector
                or      a                        ; Cy = 0 (on the failure, A = 0 from xor a's flags)
                ret

; sfirst_body — BDOS SFIRST ($11): find the first matching root-dir entry.
;   in:  DE -> search FCB (name pattern at DE+1) ; out: A=$00 found / $FF none
; SFIRST is "cursor := 0, then SNEXT". The cursor is reset before the mount, so a SFIRST whose mount fails
; (a disk error, A = $FF) leaves it at 0; an SNEXT after that is a scan of a disk that just failed either way.
; fat_mount and the DTA copy do not read it.
; ds_none -- no (more) matching entry: A $FF, the carry set, HL $00FF. Both references set the carry on every
; $FF answer (docs/bdos/FILES.md R-BF-CARRY); fren_miss is FOPEN's (clr_f306, scf, A $FF). HL $00FF is the
; CF-3300's after an SFIRST that finds nothing (scratchpad/AE_carry_sfirst.out).
ds_none:
                ld      hl, $00FF
fren_miss:
                call     clr_f306   ; M20 dispatcher-flag rule
                scf
frm_ff:
                ld      a, $FF
                ret
sfirst_body:
                ld      hl, 0
                ld      (BDOS_SRCHIDX), hl  ; scan cursor := entry 0
                ; falls into snext_body

; snext_body — BDOS SNEXT ($12): resume from BDOS_SRCHIDX, find the NEXT match.
;   in:  DE -> search FCB (name pattern at DE+1) ; out: A=$00 found / $FF exhausted
snext_body:
                call    fcb_drv             ; the search's drive: SNEXT's DE is the search FCB, so it asks for SFIRST's drive again, as the CF-3300
                inc     de                  ; DE -> the 11-byte 8.3 pattern (FCB+1)
                ld      (FAT_NAMEPTR), de   ; dirscan_match compares against this
                call    fat_mount           ; (re)parse BPB -> FAT_FIRSTROOT/FAT_FIRSTDATA
                jr      c, ds_none          ; disk error -> no entry
                ; fall through: BDOS_SRCHIDX already points at the next entry.

; dirscan_match — walk the root dir from BDOS_SRCHIDX; on the first entry matching
; the pattern (name_cmp, `?` = any) copy its drive-byte + 32-byte image to the DTA, set
; BDOS_SRCHIDX := match-index + 1, return A=$00. On $00 end-mark or all sectors
; scanned, return A=$FF. Reconstructs the sector cursor from BDOS_SRCHIDX alone
; (idx>>4 = sectors to skip; idx&15 = entry-in-sector) so it never persists
; FAT_DIRSEC/FAT_DIRREM across calls (§4.3/§4.4).
dirscan_match:
                ; sectorsToSkip = BDOS_SRCHIDX >> 4  (16 entries per 512-B sector)
                ld      hl, (BDOS_SRCHIDX)
                ld      b, 4
dsm_shr:
                call    hl_shr1
                djnz    dsm_shr             ; HL = idx >> 4 = sector offset
                push    hl                  ; kept for DIRREM below
                ; FAT_DIRSEC := FAT_FIRSTROOT + sectorOffset
                ld      de, (FAT_FIRSTROOT)
                add     hl, de
                ld      (FAT_DIRSEC), hl
                ; FAT_DIRREM := FAT_ROOTSECS - sectorOffset
                call    fat_rootsecs        ; HL = root sectors
                pop     de                  ; DE = sector offset
                or      a
                sbc     hl, de
                jr      z, ds_none          ; already past the last root sector
                jr      c, ds_none          ; (defensive) offset beyond root
                ld      (FAT_DIRREM), hl
dsm_secloop:
                call    dirrem_z
                jr      z, ds_none          ; scanned every remaining root sector
                ld      de, (FAT_DIRSEC)
                call    rs_mbuf             ; SFIRST / SNEXT read the directory into FAT_MBUF
                jr      c, ds_none          ; FDC error -> exhausted (no entry)
                ; start entry-in-sector = BDOS_SRCHIDX & 15
                ld      a, (BDOS_SRCHIDX)
                and     $0F
                ld      c, a                ; C = entry index within this sector
                ; HL = FAT_MBUF + entry*32
                ld      hl, FAT_MBUF
                ld      b, a                ; (Z from the `and $0F`: the loads keep it)
                jr      z, dsm_athl
dsm_addent:
                ld      de, 32
                add     hl, de
                djnz    dsm_addent
dsm_athl:
                ld      a, 16
                sub     c
                ld      b, a                ; B = entries left in THIS sector (16-C)
dsm_entloop:
                ld      a, (hl)
                or      a
                jr      z, ds_none          ; $00 = end of directory -> exhausted
                cp      $E5
                jr      z, dsm_skip         ; deleted entry -> skip
                push    hl                  ; the volume label (attr bit 3) is not a file:
                push    bc                  ; the CF-3300's SFIRST "????????.???" skips it (bdosx9_run3.out)
                call    nc_ptr              ; Z if the 8.3 name matches the pattern; then HL = entry+11
                jr      nz, dsm_nm
                bit     3, (hl)             ; a match that is the label is skipped
dsm_nm:
                pop     bc
                pop     hl
                jr      z, dsm_found
dsm_skip:
                ld      de, 32
                add     hl, de              ; next 32-byte directory entry
                call    dsm_bump            ; BDOS_SRCHIDX += 1 (advance past this one)
                djnz    dsm_entloop
                ; sector done: advance FAT_DIRSEC, dec FAT_DIRREM, next sector.
                call    dir_nextsec         ; FAT_DIRSEC += 1, FAT_DIRREM -= 1
                jr      dsm_secloop
dsm_found:
                call    dsm_p1_pre          ; fill a scratch, blit it after (dsm_p1_post)
                ; HL = matched 32-byte directory entry. Build the runtime DTA as the
                ; MSX-DOS SFIRST/SNEXT "found FCB" (drive + unopened FCB), matching
                ; stock byte-for-byte in every field COMMAND.COM's DIR reads (name,
                ; attribute, time, date, first cluster, size). The field layout was
                ; pinned black-box against stock's DTA + a readwatch of the DIR
                ; formatter's DTA reads (§4.4):
                ;   DTA[0]      = drive (current drive + 1)
                ;   DTA[1..11]  = entry[0..10]  (11-byte 8.3 name)
                ;   DTA[12]     = 0  (FCB extent/EX)
                ;   DTA[13]     = entry[11]     (attribute)
                ;   DTA[14]     = 0, DTA[15] computed (below)
                ;   DTA[16..32] = entry[15..31] (raw: the CF-3300 copies 15..21 too)
                ; The attribute at DTA[13] is what lets DIR filter volume-label /
                ; subdir entries and count "nn files" correctly -- writing a verbatim
                ; raw entry (attr at DTA[12]) mis-set that filter (the alternating-
                ; garbage / wrong-count bug). CLEAN-ROOM: our own field copy from our
                ; own dir walk into the published FCB-result layout; no stock code.
                push    hl                  ; save entry ptr
                ld      de, (DOS_DTAPTR)    ; DE = runtime DTA base
                push    de                  ; save DTA base
                ; zero DTA[0..32] (33 bytes) so all gap/unset fields are $00.
                ld      h, d
                ld      l, e                ; HL = DTA base = DE
                ld      (hl), 0
                inc     de                  ; DE = DTA+1
                ld      bc, 32
                ldir                        ; propagate the $00 across DTA[1..32]
                pop     de                  ; DE = DTA base
                pop     hl                  ; HL = matched dir entry
                ; DTA[0] = drive (current drive + 1)
                ld      a, (CURDRV_CELL)
                inc     a
                ld      (de), a
                inc     de                  ; DE = DTA+1
                ; DTA[1..11] = entry[0..10] (name)
                call    ldir_11             ; HL = entry+11, DE = DTA+12
                ; DTA[12] stays 0; DTA[13] = entry[11] (attr)
                inc     de                  ; DE = DTA+13
                ldi                         ; entry[11] = attribute; HL = entry+12, DE = DTA+14
                ; DTA[14] stays 0; DTA[16..32] = entry[15..31] -- the CF-3300 copies entry[15..21] raw
                ; too (a PC-made disk's creation / access dates: probes/disk/dosl/d4dir.asm,
                ; scratchpad/dosl_d4_3.out). DIR never reads them, which is why the black-box pin above
                ; missed it. Both pointers walk on from where ldir_11 left them (DE = DTA+13 here, and
                ; DOS_DTAPTR is the base DE came from).
                inc     hl
                inc     hl
                inc     hl                  ; HL = entry+15
                inc     de
                inc     de                  ; DE = DTA+16
                ld      bc, 17
                ldir                        ; -> DTA[16..32]
                call    dsm_p1_post         ; the 33 bytes to the real DTA
                call    dsm_bump            ; BDOS_SRCHIDX := match-index + 1
                xor     a                   ; A = $00 = found
                ret



; --- relocated bodies (tier2-m24-fclose-multicluster-spec.md §6) --

fdc_rd_blk:
                ld      b, 0            ; djnz 0 -> 256 iterations
fdc_rd_wait:
                ld      a, (FDC_STATUS)
                bit     1, a            ; DRQ?
                jr      nz, fdc_rd_byte
                bit     0, a            ; BUSY?
                jr      nz, fdc_rd_wait
                jr      fdc_rd_status   ; finished with no DRQ -> short/error
fdc_rd_byte:
                ld      a, (FDC_DATA)
                ld      (hl), a
                inc     hl
                djnz    fdc_rd_wait
                dec     e
                jr      nz, fdc_rd_blk
fdc_rd_drain:
                ld      a, (FDC_STATUS) ; all 512 read; wait for command end
                bit     0, a
                jr      nz, fdc_rd_drain
fdc_rd_status:
                ld      a, (FDC_STATUS)
                and     ST_NOTRDY + ST_RNF + ST_CRC + ST_LOST
                ret     z               ; A = 0, Cy = 0 (the `and`)
                ld      b, a            ; keep the error bits
                call    fdc_lostwin     ; lost data under a window? try again
                jp      nz, fwd_nowin   ; the write path's decoder (disk/fat.asm)
                ld      a, CMD_READ
                ld      (FDC_STATUS), a
; fdc_read_data_body — the FDC sector read (tier2-m26-spec.md); driver.asm's fdc_read_data is a `jp`
; thunk to here, so the body stays clear of the canonical $17 FREN dispatch entry at $4392.
fdc_read_data_body:
                ld      e, 2            ; two 256-byte halves
                ld      b, 0            ; djnz 0 -> 256 iterations
                ; the wait for the FIRST byte opens interrupt windows (see fdc_fdrq in disk/fat.asm for
                ; when). It is inline, with two status reads per window, because a 2DD byte must be taken
                ; within 32 us of its DRQ: waiting in fdc_fdrq and returning here lost the first byte on ~1
                ; read in 3 with no interrupt at all (scratchpad/fdcseq_win_diag.out) -- the call / ret and the
                ; loop setup between the DRQ and the read were the whole budget.
                ld      a, (FDC_IFF)
                or      a
                jr      z, fdc_rd_wait  ; a masked caller
                cp      1 + 2 * FDC_WINMAX
                jr      nc, fdc_rd_wait ; windows spent: the last try is masked
                in      a, ($A8)        ; page 0 not the BIOS -- MSX-DOS: masked,
                and     3               ; as fdc_fdrq (disk/fat.asm) says why
                jr      nz, fdc_rd_wait
frdw_poll:
                ld      a, (FDC_STATUS)
                bit     1, a
                jr      nz, fdc_rd_byte ; the first DRQ: take the byte at once
                bit     0, a
                jr      z, fdc_rd_status    ; ended without a DRQ
                ld      a, (FDC_STATUS)
                bit     1, a
                jr      nz, fdc_rd_byte
                ei
                nop                     ; a pending interrupt is taken here
                di
                jr      frdw_poll

; bdos_seqwrite_body — bdos_seqwrite (tier2-m26-spec.md); disk/fat.asm's bdos_seqwrite is a 3-byte `jp` thunk
; to here, so the body stays clear of the canonical $30 WRABS dispatch address $4720. Only symbolic callers
; (`jp bdos_seqwrite` in driver.asm/kernel.asm) reference this routine; no external code jumps into
; bsw_ok/bsw_full/bsw_err/wrbytes_add_recsize's middle.
bdos_seqwrite_body:
                ; The writer's state comes from this FCB, per call, as WRBLK's (wrblk_fcbstate + wrblk_seek): a
                ; mount if never mounted, the per-operation ALLOCHINT reset, the entry from +25; then swr_pos
                ; (disk/driver.asm) walks to sector n. Nothing of a writer survives in BDOS_WR* between calls:
                ; two FMAKE'd writers alternate, and a BASIC disk operation in between (DSKF, PRINT#) rewrites
                ; FWR_* harmlessly.
                ; No write mode: the CF-3300 takes SEQWRITE on an FCB that FOPEN opened, and writes at the FCB's
                ; record R (EX * 128 + CR), not at the size: FOPEN A.DAT (4 records), two SEQWRITEs ->
                ; "abCD", 512 B; FMAKE E, FCLOSE, FOPEN E, two -> 256 B; a reader opened and closed between a
                ; writer's records changes nothing (scratchpad/AE_s4wrmode.out, W1 / W2 / W4). The record goes
                ; to sector n = R >> 2 at (R AND 3) * 128; the sector is read first when it holds file bytes,
                ; and the size becomes max(size, (R + 1) * 128).
                call    wrblk_fcbstate      ; IX = the FCB (wrseq_body)
                jr      c, bsw_err          ; the mount failed
                call    swr_pos
                ld      hl, (FAT_CURCLUS)
                ld      (BDOS_WRCLUS), hl
                ld      a, (FAT_CLUSSEC)
                ld      (BDOS_WRSECIDX), a  ; SPC when n starts a cluster not yet chained
                call    swr_have            ; HL = BDOS_WRBUFLEN := the file's bytes in sector n
                ; --- eager disk-full onset (tier2-m34-wrseq-diskfull-spec.md §3.1): at a sector start that
                ; would need a NEW cluster, confirm one is available before buffering/counting this record --
                ; mirrors ffds_nopad_body's own needs-a-new-cluster test (kernel.asm ffds_nopad_body) so the
                ; real allocation (still at flush time) never fails after we've claimed A=$00.
                ld      a, h                ; HL = BDOS_WRBUFLEN (just stored)
                or      l
                jr      nz, bsw_mid         ; mid-sector: cluster already validated
                ld      hl, (BDOS_WRCLUS)
                ld      a, h
                or      l
                jr      z, bsw_first        ; no cluster yet (fresh file)
                ld      a, (BDOS_WRSECIDX)
                ld      hl, FAT_SECPERCLUS
                cp      (hl)
                jr      c, bsw_m34_buffer   ; room in current cluster -> no new one
bsw_m34_needclus:
                call    fat_have_free_cluster ; Cy=0 a $000 cluster exists; Cy=1 none
                jr      nc, bsw_m34_buffer
bsw_full:                                   ; disk full before any buffering: A = 1, Cy = 1 on every way in (the MSX-DOS seq-write code)
                ld      a, $01
                ret
                ; The FIRST cluster is claimed at record 0, not at the first sector flush: the CF-3300's FCB has
                ; +26 / +28 from its first SEQWRITE (scratchpad/bdosfcb_run5.out, rows 2-4). The flush then
                ; finds BDOS_WRCLUS set and BDOS_WRSECIDX 0 (FMAKE's) and writes into it. No free cluster:
                ; A = 1 before any buffering.
bsw_first:
                ld      hl, 0               ; a new file: from cluster 2
                call    fat_alloc_cluster   ; HL = the cluster, marked end-of-chain
                jr      c, bsw_full
                ld      (BDOS_WRFIRST), hl
                ld      (BDOS_WRCLUS), hl
                jr      bsw_m34_buffer
                ; The writer keeps nothing in the shared buffer between calls: a record buffered here was
                ; overwritten by another file's RDBLK (SECTOR_BUF is everyone's), and seq_flush on a later read
                ; wrote whatever another file had left there over this file's sector (scratchpad/seqmix_run1.out
                ; / run3.out). Every record is written through; a mid-sector record re-reads the sector as far
                ; as it is written (dout_write's pattern) -- BDOS_WRBUFLEN is "bytes of this sector on disk".
bsw_mid:
                call    dout_secread        ; (FWR_CLUS, FWR_SECIDX) -> FAT_DBUF
                jr      c, bsw_full
bsw_m34_buffer:
                ; copy RECSIZE bytes DTA -> SECTOR_BUF + (R AND 3) * 128 (the record's place in sector n, not
                ; the size's)
                call    swr_r               ; HL = R
                ld      a, l
                and     3
                rra                         ; (Cy = 0 from the `and`, as srl's)
                ld      h, a
                ld      a, 0
                rra
                ld      l, a                ; HL = (R AND 3) * 128
                call    dta_rec_w           ; DE = SECTOR_BUF + the record's end (a new sector first writes the held one)
                ex      de, hl
                ld      de, -SECTOR_BUF
                add     hl, de              ; HL = the record's end in the sector
                ld      de, (BDOS_WRBUFLEN)
                ex      de, hl
                or      a
                sbc     hl, de              ; CF: the record ends past the file's bytes in
                ex      de, hl              ; sector n -- exactly when the file grows
                call    c, swr_grow         ; (HL = the record's end in the sector)
                ; the sector is held, not written: the CF-3300 writes it when the writes leave it, at FCLOSE,
                ; DSKRST or WRBLK. Full or not (the pad zeros the rest).
                call    wrseq_flush
                jr      c, bsw_full         ; disk full / write error
                ; (no post-write fix-up: the next call re-derives BDOS_WRBUFLEN and BDOS_WRSECIDX)
bsw_ok:
                xor     a                   ; A = $00 success
                ret
bsw_err:
                ld      a, $FF
                ret


; fdel_body — MSX-DOS-1 kernel FDEL ($13) canonical entry $436C's real body
; (M26, tier2-m26-spec.md sec 2.2). CLEAN-ROOM, single exact-match only
; (fdel_one finds and deletes the first match; fdel_body repeats it, below).
; Entry is a kernel-side FCB copy pointed to by DE (drive byte + 11-byte 8.3 name, zero-filled tail), the
; same +1 name-field convention as fren_body. fdel_one (a) frees the file's FAT12 chain (every cluster zeroed
; in EVERY on-disk FAT copy, via fat_next_cluster/fat_write_fat_entry): stock frees both clusters of BDOSX3's
; 2-cluster scratch file, so a bare $E5 stamp alone would leak the chain (black-box on-disk $E5 forensics);
; (b) only THEN stamps the directory entry's first byte $E5 and persists it. Order matters:
; fat_next_cluster/fat_write_fat_entry both use SECTOR_BUF as scratch, clobbering the dirent fat_find first
; located, so the chain-free walk runs before re-locating the entry (a second fat_find). IX holds the
; FCB-copy pointer across every helper call in this body (fat_mount, fat_find, fat_next_cluster,
; fat_write_fat_entry, read_sector and write_sector never touch IX), so the name pointer for the second
; fat_find is just IX+1 again.
; Every match is deleted, as on the CF-3300: FDEL "Z?.TMP" over Z1.TMP and Z2.TMP left neither there
; (probes/disk/dosl/d5rendel.asm, scratchpad/dosl_d5_2.out). fdel_one deletes the first match; this repeats it
; until none is left (a deleted entry is $E5 and no longer matches). $FF only when the FIRST pass finds
; nothing; an I/O error (2) is passed through.
fdel_body:
                push    de
                call    fdel_one
                pop     de
                inc     a                   ; a miss ($FF) answers as SFIRST's: A $FF, carry set, HL $00FF, as the CF-3300 (AE_carry_fdel.out)
                jp      z, ds_none
                dec     a                   ; A again, Z iff 0, Cy kept
                ret     nz                  ; an I/O error
fdel_more:
                push    de
                call    fdel_one
                pop     de
                or      a
                jr      z, fdel_more        ; another one gone
                cp      $FF
                ret     nz                  ; an I/O error: A = 2, as fdel_one left it
                jr      fdel_ok             ; the success tail (clr_f306, HL = 0), shared with fdel_relocate
fdel_one:
                call    fcb_ix              ; IX = kernel FCB-copy pointer (held throughout), its drive
                call    mnt_find            ; FAT_FIRSTCLUS/FAT_FILESIZE set (a miss -> fren_miss)
                ld      hl, (FAT_FIRSTCLUS)
                ld      a, h
                or      l
                jr      z, fdel_relocate    ; zero-length file: no chain to free
fdel_free_loop:
                push    hl                  ; stack: [cur cluster]
                call    fat_next_cluster    ; HL := next link (cur was consumed as input)
                ex      (sp), hl            ; stack: [next]; HL := cur
                call    fwfe_zero ; zero cur's entry in every on-disk FAT copy: free = $000 (Microsoft FAT spec sec 3.2)
                jr      c, fdel_chain_ioerr
                pop     hl                  ; HL := next
                call    hl_cmp_eoc
                jr      nc, fdel_relocate   ; next >= $0FF8 -> chain fully freed
                add     hl, de              ; HL := next again (undo the probe subtraction)
                jr      fdel_free_loop
fdel_chain_ioerr:
                pop     hl                  ; discard the saved "next", keep the stack balanced
fdel_ioerr:
                jp      fren_ioerr          ; clr_f306, CF, A = 2
fdel_relocate:
                ; SECTOR_BUF now holds FAT-sector content (clobbered by the chain
                ; walk above, or untouched if this file was zero-length) -- re-run
                ; fat_find for a fresh, valid dirent pointer + FAT_DIRSEC.
                call    mf_find             ; (a miss -> fren_miss)
                ld      (hl), $E5           ; CP/M delete marker (Microsoft FAT spec sec 3.1)
                ld      de, (FAT_DIRSEC)
                call    fws_mbuf            ; the entry is in FAT_MBUF
                jr      c, fdel_ioerr
                call    img_flush           ; the freed chain, after the entry
                jr      c, fdel_ioerr       ; (the CF-3300's order: the directory, then the FAT)
fdel_ok:                                    ; (fdel_body's success exit too)
                jp      fw_hl0              ; $F306 := 0, A = HL = 0 (pinned exit value)

; mnt_find -- IX = an FCB: fat_mount, then fat_find its name (+1). Found: returns,
; HL = the entry, Cy = 0. Unreadable or not found: DROPS its return address and goes
; to fren_miss (A = $FF, Cy = 1) -- so the caller's own caller gets that answer, as
; the callers' `jp c, fren_miss` did; nothing else may be on the stack. mf_find skips
; the mount.
mnt_find:
                push    ix
                pop     de
                call    fat_mount
                jr      c, mf_miss
mf_find:
                push    ix
                pop     hl
                inc     hl                  ; HL -> FCB+1, the 8.3 name (fat_find's contract: it reads no DE and sets it in fat_dir_start)
                call    fat_find
                ret     nc
mf_miss:
                pop     af                  ; (A and the flags are fren_miss's)
                jp      fren_miss

; fcb_fatst -- FAT_FIRSTCLUS := FCB +26..27, FAT_FILESIZE := FCB +16..19 (IX = the FCB).
; Out: HL = the size's high word; A, BC, DE untouched.
fcb_fatst:
                ld      l, (ix+26)
                ld      h, (ix+27)
                ld      (FAT_FIRSTCLUS), hl
                ld      l, (ix+16)
                ld      h, (ix+17)
                ld      (FAT_FILESIZE), hl
                ld      l, (ix+18)
                ld      h, (ix+19)
                ld      (FAT_FILESIZE+2), hl
                ret

; rrnd_position / rrnd_sector / rdrnd_body / wrrnd_body — MSX-DOS-1 kernel
; RDRND ($21) / WRRND ($22) canonical entries $4788/$4793's real bodies (see
; tier2-m26-spec.md §2.3). CLEAN-ROOM. Entry is the same kernel FCB-copy
; convention as fdel_body/rdabs_body/wrabs_body: DE -> a 37-byte scratch copy
; of the FCB at $DA40; copy+33 = the FCB random-record field r0 (BDOS $18 SETRND
; / direct FCB poke). r0 and r1 (copy+33 / +34: records 0..65535, more than a
; 720 KB disk holds) position the record.
;
; rrnd_position seeds the sequential-read iterator (FAT_CURCLUS/FAT_CLUSSEC/BDOS_RECIDX/BDOS_BYTESLEFT/
; BDOS_DTA) to point at record r0, reusing fat_open + repeated fat_read_file_sector calls (each one reads
; exactly one more sector and advances the cluster chain as needed) rather than a dedicated fast-seek.
; rdrnd_body then reuses bdos_seqread verbatim for the transfer (§4 non-goal: no change to
; bdos_seqread_body itself). wrrnd_body cannot reuse wrseq_body/bdos_seqwrite: that engine is
; append-oriented (a 512-byte-flush model for a file opened by FMAKE) and wrong for overlaying 128 bytes
; mid-file into a file opened for READ by FOPEN -- so it is a small read-modify-write body: overlay the
; DTA's 128 bytes into the sector rrnd_position already loaded into SECTOR_BUF, then persist via
; write_sector. fat_read_file_sector does not expose the absolute sector number it just read, so
; wrrnd_body's rrnd_sector helper mirrors frs_mul_body's formula (firstData + (cluster-2)*secPerClus +
; clussec) from the post-call FAT_CURCLUS/FAT_CLUSSEC state (does NOT modify frs_mul_body -- §4
; non-goal): fat_read_file_sector always finishes with FAT_CURCLUS advanced to the sector it read and
; FAT_CLUSSEC incremented by exactly one past it, so `FAT_CLUSSEC - 1` recovers the clussec of the sector
; just read.
;
; Register contract (capture, tier2-m26-spec.md §2.3): entry A=$25 B=$00
; C=$00 DE=$DA40 SP=$DBFE ret=$D88A (FDEL-dispatcher class, not RDABS's: no
; addr-low fingerprint, C is not the function number); exit A=$00 H=$00
; L=$00 on success. Stock's one clear random-op FCB side effect: CR (user
; FCB+32, mirrored at copy+32) := r0's low byte post-call, reproduced here
; explicitly (copy+32 := copy+33) since it is a per-call random-op effect,
; not a generic kernel copy-back artifact.
rrnd_position:
                call    get_rr              ; HL = the record (r0 / r1)
rrnd_pos_hl:                                ; srd_pos: HL = the record
                ; the whole record positions it (r0 / r1): with r0 alone, records past 255 went to RR mod 256
                ; (record 300's write landed on 44: probes/bios/spec/xrrnd1.asm, scratchpad/XRRND1_run1.out).
                ; Held on the stack across mount / find / open (all clobber the registers).
                push    hl                  ; [rec]
                call    dta_from_dos
                                            ; BDOS_DTA := DOS_DTAPTR (the kernel's real SETDTA only touches DOS_DTAPTR)
                ; find THIS FCB's file first: fat_open alone re-primed from FAT_FIRSTCLUS/FAT_FILESIZE, i.e.
                ; whatever the LAST fat_find found, so two FCBs read alternately with RDRND both read the
                ; last-found file (disk_probe_wrblk_alt.py --rnd: OUT2.BIN 12h x 8 where the CF-3300 gives
                ; 11h..18h).
                call    fat_mount
                jr      c, rrnd_pos_drop    ; unreadable disk -> both callers' Cy path
                push    ix
                pop     hl
                inc     hl                  ; HL -> copy+1, the 8.3 name (fat_find's contract)
                call    fat_find            ; Cy=0 found -> FAT_FIRSTCLUS/FAT_FILESIZE set
                jr      c, rrnd_pos_drop    ; no such file -> both callers' Cy path
                ; the chain and the size come from the FCB, not the directory: the entry is only rewritten at
                ; FCLOSE, so after WRRND / WRBLK / WRZER grew an open file the directory still said its old
                ; size (often 0) and RDRND of a record just written answered "past the end" (A = 1) where the
                ; CF-3300 reads it (probes/disk/dosl/d6rand.asm, scratchpad/dosl_d6_2.out). The FCB's +26 and
                ; +16..19 are kept current by every write (wrblk_fcb_keep, wrrnd_extend) and filled by FOPEN.
                call    fcb_fatst
                call    fat_open            ; reset iterator to file start (FAT_FIRSTCLUS)
                pop     hl                  ; HL = rec
                ld      a, l
                and     3                   ; A = record-in-sector, kept on the stack across
                push    af                  ; the seek loop (fat_read_file_sector clobbers all)
                push    hl                  ; [recsec][rec]
                ; BDOS_BYTESLEFT := FAT_FILESIZE - rec * 128, 24 bits (rec * 128 = C:HL)
                ld      c, h
                srl     c                   ; C = rec >> 9, the product's top byte
                ld      b, 0
                call    hl_x128             ; HL = (rec * 128) AND $FFFF
                ld      de, (FAT_FILESIZE)
                ex      de, hl
                or      a
                sbc     hl, de
                ld      (BDOS_BYTESLEFT), hl
                ld      hl, (FAT_FILESIZE + 2)
                sbc     hl, bc              ; the borrow carried; Cy: rec is past EOF
                jr      nc, rrnd_pos_left
                ld      hl, 0
                ld      (BDOS_BYTESLEFT), hl
rrnd_pos_left:
                ld      (BDOS_BYTESLEFT + 2), hl
                pop     bc
                srl     b
                rr      c
                srl     b
                rr      c
                inc     bc                  ; BC = rec >> 2, the sector in the file, + 1
rrnd_pos_loop:
                push    bc
                call    fat_read_file_sector
                pop     bc
                jr      c, rrnd_pos_drop    ; seek ran off the end of the chain
                dec     bc
                ld      a, b
                or      c
                jr      nz, rrnd_pos_loop
                pop     af                  ; A = record-in-sector; F = the `and 3`'s: Cy = 0 ok
                ld      (BDOS_RECIDX), a
                ret
rrnd_pos_drop:
                pop     hl
                ret                         ; Cy kept


rdrnd_body:
                call    fcb_ix              ; IX = kernel FCB-copy pointer, its drive
                ld      a, (ix+33)          ; CR := r0 MOD 128 first: the CF-3300 sets it
                and     $7F                 ; past the end of the file too (A = 1; probes/
                ld      (ix+32), a          ; disk/wrzer.asm's records 21 / 23)
                call    rrnd_position
                jr      c, rrnd_eof
                call    bdos_seqread_body        ; A=$00 record delivered / $01 EOF
                or      a
                jr      nz, rrnd_finish     ; EOF from seqread -- pass A through, HL untested
                jr      wrrnd_ok            ; CR, EX and the cluster fields, as WRRND / WRZER
rrnd_eof:
                ld      a, $01              ; positioned past end-of-file
                jr      rrnd_finish

wrrnd_body:
                call    fcb_ix              ; IX = kernel FCB-copy pointer, its drive
                ld      (ix+14), 0          ; +14 := 0, as RDRND's rdrnd_ex does: the CF-3300 clears it on an in-file WRRND
                                            ; too (scratchpad/bdosfcb_run2.out, row 12)
                call    rrnd_position
                jr      c, wrrnd_ext        ; past EOF: wrrnd_ext grows the file (WRBLK's machinery)
                ; SECTOR_BUF now holds the target sector (loaded by rrnd_position's seek
                ; loop) -- overlay the caller's DTA record into it at BDOS_RECIDX*RECSIZE.
                ld      a, (BDOS_RECIDX)
                ld      h, a
                ld      l, 0
                call    hl_shr1             ; HL = BDOS_RECIDX * 128
                call    dta_rec             ; the caller's record -> its place in SECTOR_BUF
                call    rrnd_sector         ; DE = absolute logical sector to persist
                call    wr_sbuf
                jr      c, wrrnd_ioerr
                push    ix
                pop     hl
                call    fcb_mark_written    ; +20..23 date/time, +24's 40h cleared (BDOSX3)
                call    wrrnd_extend        ; grow ix+16..19 + the on-disk dirent if this
                                            ; write landed past the previous end-of-file
                jr      c, wrrnd_ioerr
wrrnd_ok:                                   ; (RDRND's and WRZER's success too)
                ld      a, (ix+33)          ; CR (copy+32) := r0 MOD 128 (the references hold 28 where the raw low byte is 156)
                and     $7F
                ld      (ix+32), a
                call    rdrnd_ex            ; +12 EX := RR >> 7, +14 := 0, +28..31 the record's cluster (R-BK-PAST255FCB)
wrrnd_zero:                                 ; (RDRND's success exit too)
                jp      fw_hl0              ; A = HL = 0, $F306 := 0, an `xor a`'s flags: rrnd_finish's own result for these
wrrnd_ioerr:
                ld      a, 2                ; generic FDC I/O error (fdc_read_data convention,
                                            ; untested by BDOSX3 -- no negative-path record)
rrnd_finish:                                ; shared tail: dispatcher-flag rule, preserve A and HL
                ; No FAT write-back here: the CF-3300 writes no FAT sector during WRBLK / WRRND / WRZER calls
                ; (8 WRBLK calls of 2 clusters each; the 32 KB WSEEK write likewise), only at FCLOSE
                ; (scratchpad/AE_fdcseq_calls.out, AE_fdcseq_wseek_cf.out). zerobas's FAT is a whole RAM image,
                ; so its write-back is FCLOSE's (close_read -> fdu_write -> img_flush). clr_f306 touches A / F
                ; only.
                push    af
                call     clr_f306
                pop     af
                ret
; wrrnd_ext: WRRND / WRZER past the end of the file. rrnd_position refuses there, yet the CF-3300 writes it
; (probes/disk/wrzer.asm, scratchpad/wrzer_stock3.out). WRBLK already grows a file from the FCB's own state
; (wrblk_fcbstate / wroe_ext) and leaves the sectors an extension skips unwritten -- WRRND's face on the
; CF-3300 (the disk's bytes kept). So: one record of 128 bytes by wrblk_body -- FCB +14..15 := 0 (WRBLK's 128
; default; the CF-3300 leaves 0 there, scratchpad/bdosx9_stock.out $04FE) -- with RR put back after (WRBLK
; advances it, WRRND does not), then WRRND's own success tail; a failure keeps WRBLK's A (1 full, 2 I/O).
; IX = the FCB copy (wrrnd_body set it).
wrrnd_ext:                                  ; (a record past 1 MB: wrblk_huge answers
                push    ix                  ; disk full, A = 1, passed on below)
                pop     de                  ; DE = the FCB copy (wrblk_body's input)
                xor     a
                ld      (ix+14), a
                ld      (ix+15), a          ; record size 0 = 128
                call    get_rr
                push    hl                  ; RR (r0 / r1: the record WRRND names)
                ld      hl, 1
                call    wrblk_body          ; A = 0 ok / 1 disk full / 2 I/O
                pop     hl
                call      set_rr          ; RR as it was
                or      a
                jr      z, wrrnd_ok
                ld      h, 0                ; a refused WRRND answers as the CF-3300's:
                ld      l, a                ; HL = A (L 1 on a full disk; an I/O error's L is unmeasured)
                push    af                  ; and CR := r0 as on success (AE_fw_wrrnd.out)
                ld      a, (ix+33)
                ld      (ix+32), a
                pop     af
                jr      rrnd_finish

