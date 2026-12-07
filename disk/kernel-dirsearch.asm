; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; Directory search (BDOS SFIRST / SNEXT) and the relocated FCB-close bodies.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== M19: runtime directory search (BDOS SFIRST $11 / SNEXT $12) =============
; sfirst_body / snext_body / dirscan_match (name_cmp_wild went to name_cmp, D-DISKREREAD) — the bodies behind the
; $4FB8 (SFIRST) / $5006 (SNEXT) page-1 kernel entries. They walk our own root
; directory (reusing fat_mount + the fat_find ff_secloop/ff_entloop structure),
; match each 8.3 name against the kernel's search-FCB pattern (with the ? wildcard),
; copy the found entry's drive-byte + 32-byte directory image to the runtime DTA,
; and persist the scan position in BDOS_SRCHIDX so SNEXT resumes where the prior
; call stopped. Return A=$00 found / A=$FF exhausted (published SFIRST/SNEXT
; contract; the flags are irrelevant to the caller — M19 §2.4).
;
; PINNED black-box contract (M19 §2/§4, callseq/capture — NO stock CODE decoded):
;   - entry DE -> the kernel's search-FCB copy: drive byte at +0, 11-byte 8.3 name
;     pattern at +1..+11 (?=$3F matches any single char; DIR issues all-? -> lists
;     every entry). Observed DE=$DA40, [$DA40]=80 3F 3F ... (M19 §2.3/§4.5).
;   - the runtime DTA base is the kernel's current-DTA pointer, the fixed work-area
;     word at DOS_DTAPTR ($F23D) (=$D403 here, set via the kernel's own SETDTA just
;     before the search); read fresh each call (M19 §4.1). It receives one drive
;     byte (current drive + 1) then the 32-byte raw dir entry (observed: DTA=
;     01 <32-byte entry>, M19 §4.4).
;   - NO attribute filter: SFIRST/SNEXT surface EVERY non-$E5, non-$00 entry incl.
;     volume-label ($08) and subdir ($10) entries (stock returned the SandStone
;     volume label as match #1; COMMAND.COM's formatter does the label filtering /
;     "nn files" count, not us — M19 §4.4/§7, verified against test.dsk).
; CLEAN-ROOM: our own dir walk over our own fat_* layer + the published FCB /
; directory-entry / SFIRST-SNEXT contract; the stock routine's internals (108/101
; page-1 PCs) were never decoded — only entry/exit registers, call counts, and
; one-sided DATA reads of OUR OWN memory. See docs/tier2-m19-spec.md.

; setdta_cache_body — the $5058 kernel SETDTA-time entry (M19). Caches the new DTA
; pointer (DE) into the disk work-area cell DOS_DTAPTR ($F23D), so the SFIRST/SNEXT
; bodies can read the runtime DTA from a fixed cell (as stock's SFIRST does, PCs
; $4FCC/$4FEF). Register-transparent (like curdrv_body/wa_seg): preserves A/BC/DE/
; HL/IX/IY. Reached from the fixed $5058 veneer (jp setdta_cache_body).
; CLEAN-ROOM: our own DE->$F23D store + the observed entry DE=DTA / write-$F23D
; contract; no stock routine internals decoded. See docs/tier2-m19-spec.md.
;   in:  DE = new DTA pointer ; out: ($F23D) := DE ; all registers preserved
; (the body is in front of the $5552 pin since D-SFIRSTVOL)

; getalloc_body — the $505D kernel GETALLOC-time entry (M20 REVISION 3;
; tier2-m20-spec.md). BDOS $1B GETALLOC: return the volume's allocation geometry.
;
; Counts the $000 (free) entries of clusters 2..(rawTotal-1). 🔨 D-COPYSLOW step 3 S1
; (2026-12-01): with fcf_count (basic/fat-prim-body.inc), DSKF's count, over the RAM image
; the mount just loaded -- it walked the FAT sector by sector into WBUF through
; fac_cached_entry, its own copy of the allocator's sector-cached scan.
;
; The FIX (Revision 3, see the $505D veneer comment above for the full root-cause
; writeup): clear the dispatcher's HL-passthrough flag ($F306) before `ret`, loading
; the final A value AFTER the clear. Without this the kernel's common BDOS-exit path
; silently overwrites our correct HL with a mirror of our own A/BC.
;
; Any FDC read error takes the fail-safe exit (A=0 BC=$0200 DE=0 HL=0) -- matches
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
                in      a, ($A8)                ; D-DOSDRVBX2 (2) (2026-12-02): under MSX-DOS the drive E names
                and     3                       ; (0 the current, 1 A, 2 B) is the operation's -- fat_mount selects
                jr      z, ga_mnt               ; it, asking for B's diskette on one drive as the CF-3300 does
                ld      a, e                    ; (scratchpad/AE_getalloc_b_scr.out); fcb_drv's rule. Under BASIC
                ld      (DK_FCB_DRV), a         ; the cell is its parser's: left. 10 B
ga_mnt:
                call    fat_mount               ; geometry -> FAT_* scratch, the FAT -> its image
                jr      c, ga_fail
                ld      bc, $FFFF               ; no limit
                call    fcf_count               ; DE = free clusters (D-COPYSLOW step 3 S1)
                ex      de, hl                  ; HL := free-cluster count (final)
                call    fat_total_clusters      ; DE := rawTotal
                dec     de
                dec     de                       ; DE := total data clusters (final)
                call     clr_f306   ; clear dispatcher HL-passthrough flag
                                                 ; (M20 REVISION 3 fix -- see $505D veneer)
                ld      a, (FAT_SECPERCLUS)      ; A := sectors/cluster (final)
                jr      ga_bc
ga_fail:
                call     clr_f306   ; clear here too (consistent with the
                                                 ; success path; harmless -- A=0 already
                                                 ; forces free_bytes=0 either way)
                ld      d, a                     ; DE = HL = 0 from clr_f306's A = 0 --
                ld      e, a                     ; D-DISKREREAD (2026-11-26), 2 B
                ld      h, a
                ld      l, a
ga_bc:
                ld      bc, $0200                ; BC := bytes/sector (2026-12-03: one tail, 2 B)
                or      a                        ; Cy = 0 (A = 0 on the failure: xor a's flags, as before)
                ret

; sfirst_body — BDOS SFIRST ($11): find the FIRST matching root-dir entry.
;   in:  DE -> search FCB (name pattern at DE+1) ; out: A=$00 found / $FF none
; ✂️ D-DISKCARVE3 (2026-11-14): SFIRST IS "CURSOR := 0, THEN SNEXT" (13 B). The cursor is
; reset BEFORE the mount now, so a SFIRST whose mount fails (a disk error, A = $FF) leaves
; it at 0 where it used to keep the old one -- an SNEXT after a failed SFIRST is a scan of
; a disk that just failed either way. fat_mount and the DTA copy do not read it.
; ds_none -- no (more) matching entry: A $FF, the CARRY SET, HL $00FF. D-BDOSCARRY (2026-12-02): both references
; set the carry on every $FF answer (docs/bdos/FILES.md R-BF-CARRY); fren_miss is FOPEN's (clr_f306, scf, A $FF).
; HL $00FF is the CF-3300's after an SFIRST that finds nothing (scratchpad/AE_carry_sfirst.out) -- zerobas's matched
; it only by a path the carry now skips. Here, in front of the scan, so its jumps are `jr`s (D-DISKCARVE C#17).
ds_none:
                ld      hl, $00FF
                jp      fren_miss
sfirst_body:
                ld      hl, 0
                ld      (BDOS_SRCHIDX), hl  ; scan cursor := entry 0
                ; falls into snext_body

; snext_body — BDOS SNEXT ($12): resume from BDOS_SRCHIDX, find the NEXT match.
;   in:  DE -> search FCB (name pattern at DE+1) ; out: A=$00 found / $FF exhausted
snext_body:
                call    fcb_drv             ; D-DOSDRVBX (2026-12-02) / D-DOSDRVBX2 (1): the search's drive -- SNEXT's
                                            ; DE is the search FCB, so it asks for SFIRST's drive again, as the CF-3300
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
; FAT_DIRSEC/FAT_DIRREM across calls (M19 §4.3/§4.4).
dirscan_match:
                ; sectorsToSkip = BDOS_SRCHIDX >> 4  (16 entries per 512-B sector)
                ld      hl, (BDOS_SRCHIDX)
                ld      b, 4
dsm_shr:
                call    hl_shr1
                djnz    dsm_shr             ; HL = idx >> 4 = sector offset
                push    hl                  ; D-DISKREREAD (2026-11-26): kept for DIRREM below, not
                                            ; shifted a second time, 14 B
                ; FAT_DIRSEC := FAT_FIRSTROOT + sectorOffset
                ld      de, (FAT_FIRSTROOT)
                add     hl, de
                ld      (FAT_DIRSEC), hl
                ; FAT_DIRREM := FAT_ROOTSECS - sectorOffset
                call    fat_rootsecs        ; HL = root sectors (D-WCACHE W1; no inputs)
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
                call    rs_mbuf             ; D-WPFILE (a) S1: SFIRST / SNEXT read the directory into $EB95
                jr      c, ds_none          ; FDC error -> exhausted (no entry)
                ; start entry-in-sector = BDOS_SRCHIDX & 15
                ld      a, (BDOS_SRCHIDX)
                and     $0F
                ld      c, a                ; C = entry index within this sector
                ; HL = FAT_MBUF + entry*32
                ld      hl, FAT_MBUF
                ld      b, a                ; (Z from the `and $0F`: the loads keep it, 1 B)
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
                push    hl                  ; 🔴 D-SFIRSTVOL (2026-11-08): the VOLUME LABEL (attr bit 3) is not a
                push    bc                  ; file -- the CF-3300's SFIRST "????????.???" skips it (bdosx9_run3.out)
                call    nc_ptr              ; Z if the 8.3 name matches the pattern; then HL = entry+11
                jr      nz, dsm_nm
                bit     3, (hl)             ; a match that is the label: skipped (2026-12-03: name first, 10 B)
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
                call    dir_nextsec         ; 💰 D-DISKCARVE6: FAT_DIRSEC += 1, FAT_DIRREM -= 1
                jr      dsm_secloop
dsm_found:
                call    dsm_p1_pre          ; D-P1SRCH: fill a scratch, blit it after
                ; HL = matched 32-byte directory entry. Build the runtime DTA as the
                ; MSX-DOS SFIRST/SNEXT "found FCB" (drive + unopened FCB), matching
                ; stock byte-for-byte in every field COMMAND.COM's DIR reads (name,
                ; attribute, time, date, first cluster, size). The field layout was
                ; pinned black-box against stock's DTA + a readwatch of the DIR
                ; formatter's DTA reads (M19 §4.4):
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
                ld      l, e                ; HL = DTA base = DE (D-DISKREREAD 2026-11-26:
                ld      (hl), 0             ; the `push hl / pop de` that re-made it went, 2 B)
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
                ; DTA[14] stays 0; DTA[16..32] = entry[15..31] -- 🔴 D-DOSLADDER D4
                ; (2026-11-09): the CF-3300 copies entry[15..21] raw too (a PC-made
                ; disk's creation / access dates: probes/disk/dosl/d4dir.asm,
                ; scratchpad/dosl_d4_3.out); this left DTA[16..22] zero. DIR never
                ; reads them, which is why the black-box pin above missed it.
                ; D-DISKREREAD (2026-11-26): both pointers walked on from where ldir_11 left
                ; them -- no push / pop of the entry, no DTAPTR + 16 add (DE = DTA+13 here,
                ; and DOS_DTAPTR is the base DE came from), 10 B
                inc     hl
                inc     hl
                inc     hl                  ; HL = entry+15
                inc     de
                inc     de                  ; DE = DTA+16 (2026-12-03: the ldi above, 2 B)
                ld      bc, 17
                ldir                        ; -> DTA[16..32]
                call    dsm_p1_post         ; D-P1SRCH: the 33 bytes to the real DTA
                call    dsm_bump            ; BDOS_SRCHIDX := match-index + 1
                xor     a                   ; A = $00 = found
                ret
; (ds_none moved in front of sfirst_body, 2026-12-02: its five `jp`s are `jr`s there)


; (name_cmp_wild -- the FCB `?` compare -- went by D-DISKREREAD (2026-11-26), 17 B: it ran
; the very instructions of name_cmp (basic/fat-prim-body.inc: `?` matches anything, else
; toupper_cmp; Z = match), with one redundant `ld a,(de)`. Its two callers call name_cmp.
; Its "C preserved" note was false: toupper_cmp loads C, and neither caller reads C.)

; --- M24 slice B relocated bodies (tier2-m24-fclose-multicluster-spec.md §6) --

; fdc_read_data_body — relocated fdc_read_data (M26, tier2-m26-spec.md): its
; old span at driver.asm's $435A collided with the real kernel's canonical
; $17 FREN dispatch entry, $4392 (56 bytes into the original 74-byte body --
; the fdc_rd_n1/fdc_rd_n2 status-decode tail). Logic below is byte-for-byte
; unchanged from the original; driver.asm's fdc_read_data is now a 3-byte
; `jp` thunk to here, freeing $4392 for the real `jp fren_body` veneer.
fdc_read_data_body:
                ld      e, 2            ; two 256-byte halves
                ld      b, 0            ; djnz 0 -> 256 iterations
                ; D-FDCDI: the wait for the FIRST byte opens interrupt windows (see
                ; fdc_fdrq in disk/fat.asm for when). INLINE, and two status reads per
                ; window, because a 2DD byte must be taken within 32 us of its DRQ:
                ; a first cut that waited in fdc_fdrq and returned here lost the
                ; first byte on ~1 read in 3 with NO interrupt at all
                ; (scratchpad/fdcseq_win_diag.out) -- the call / ret and the loop setup
                ; between the DRQ and the read were the whole budget.
                ld      a, (FDC_IFF)
                or      a
                jr      z, fdc_rd_wait  ; a masked caller: as before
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
                ret     z               ; A = 0, Cy = 0 (the `and`) -- D-DISKREREAD (2026-11-26):
                                        ; fdc_rd_ok's `or a / ret` made the same, 3 B
                ld      b, a            ; keep the error bits
                call    fdc_lostwin     ; D-FDCDI: lost data under a window? try again
                jp      nz, fwd_nowin   ; 💰 D-DISKCARVE5: the write path's decoder (disk/
                                        ; fat.asm) -- byte-for-byte the read path's copy
                ld      a, CMD_READ
                ld      (FDC_STATUS), a
                jr      fdc_read_data_body
; (fdc_rd_nowin -- the FDC status -> DSKIO error code decode -- was a byte-for-byte
; copy of fat.asm's fwd_nowin; D-DISKCARVE5 (2026-11-08, scratchpad/diskngram.py)
; jumps there instead.)

; bdos_seqwrite_body — relocated bdos_seqwrite (M26, tier2-m26-spec.md): its old
; span at disk/fat.asm's $46EE collided with the real kernel's canonical $30
; WRABS dispatch address, $4720 -- the displacement byte of the `jr c,
; bsw_full` that used to live there (trace --resync: ours fell through into
; live bdos_seqwrite tail code, silently zeroing BDOS_WRBUFLEN via the
; buffer-drain path before reaching bsw_ok's false-success `ret`). Logic
; below is byte-for-byte unchanged; disk/fat.asm's bdos_seqwrite is now a
; 3-byte `jp` thunk to here, freeing $4720 for the real `jp wrabs_body`
; veneer. Only symbolic callers (`jp bdos_seqwrite` in driver.asm/kernel.asm)
; reference this routine -- no external code jumps into bsw_ok/bsw_full/
; bsw_err/wrbytes_add_recsize's middle, so the whole unit relocates cleanly.
bdos_seqwrite_body:
                ; 🔨 D-COPYSLOW 2.4b-2 S3 (2026-11-30): the writer's state from THIS FCB, per
                ; call, as WRBLK's (wrblk_fcbstate + wrblk_seek): a mount if never mounted,
                ; the per-operation ALLOCHINT reset, the entry from +25; then swr_pos
                ; (disk/driver.asm) walks to sector n. Nothing of a writer survives in
                ; BDOS_WR* between calls: two FMAKE'd writers alternate, and a BASIC disk
                ; operation in between (DSKF, PRINT#) rewrites FWR_* harmlessly.
                ; 🔨 D-COPYSLOW 2.4b-2 S4 (2026-11-30): NO WRITE MODE. The CF-3300 takes
                ; SEQWRITE on an FCB that FOPEN opened, and writes AT THE FCB'S RECORD R
                ; (EX * 128 + CR), not at the size: FOPEN A.DAT (4 records), two SEQWRITEs ->
                ; "abCD", 512 B; FMAKE E, FCLOSE, FOPEN E, two -> 256 B; a reader opened and
                ; closed between a writer's records changes nothing (scratchpad/
                ; AE_s4wrmode.out, W1 / W2 / W4). BDOS_WRMODE (one global: 1 after FMAKE, 0
                ; after FOPEN or the writer's FCLOSE) answered those $FF. The record goes to
                ; sector n = R >> 2 at (R AND 3) * 128; the sector is read first when it
                ; holds file bytes, and the size becomes max(size, (R + 1) * 128).
                call    wrblk_fcbstate      ; IX = the FCB (wrseq_body)
                jr      c, bsw_err          ; the mount failed
                call    swr_pos
                ld      hl, (FAT_CURCLUS)
                ld      (BDOS_WRCLUS), hl
                ld      a, (FAT_CLUSSEC)
                ld      (BDOS_WRSECIDX), a  ; SPC when n starts a cluster not yet chained
                call    swr_have            ; HL = BDOS_WRBUFLEN := the file's bytes in sector n
                ; --- M34 (tier2-m34-wrseq-diskfull-spec.md §3.1): eager disk-full
                ; onset parity with stock. At a sector start that would need a
                ; NEW cluster, confirm one is available BEFORE buffering/counting
                ; this record -- mirrors ffds_nopad_body's own needs-a-new-cluster
                ; test (kernel.asm ffds_nopad_body) so the real allocation (still
                ; at flush time, unchanged) never fails after we've claimed A=$00.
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
bsw_full:                                   ; disk full -- BEFORE any buffering (A = 1, Cy = 1 on every way in;
                ld      a, $01              ; 2026-12-03: sited here, 2 B) -- the MSX-DOS seq-write code
                ret
                ; D-BDOSFCB B3 (2026-11-10): the FIRST cluster is claimed at record 0,
                ; not at the first sector flush -- the CF-3300's FCB has +26 / +28 from
                ; its first SEQWRITE (scratchpad/bdosfcb_run5.out, rows 2-4). The flush
                ; then finds BDOS_WRCLUS set and BDOS_WRSECIDX 0 (FMAKE's) and writes
                ; into it. No free cluster: A = 1 before any buffering, as M34's check.
bsw_first:
                ld      hl, 0               ; Q4: a new file -- from 2
                call    fat_alloc_cluster   ; HL = the cluster, marked end-of-chain
                jr      c, bsw_full
                ld      (BDOS_WRFIRST), hl
                ld      (BDOS_WRCLUS), hl
                jr      bsw_m34_buffer
                ; 🔴 D-SEQMIX (2026-11-14): THE WRITER KEEPS NOTHING IN THE SHARED BUFFER
                ; BETWEEN CALLS. A record buffered here was overwritten by another file's
                ; RDBLK (SECTOR_BUF is everyone's), and seq_flush on a later read wrote
                ; whatever another file had left there over this file's sector
                ; (scratchpad/seqmix_run1.out / run3.out). Every record is written through
                ; now; a mid-sector record re-reads the sector as far as it is written
                ; (dout_write's pattern) -- BDOS_WRBUFLEN is "bytes of this sector on disk".
bsw_mid:
                call    dout_secread        ; (FWR_CLUS, FWR_SECIDX) -> FAT_DBUF
                jr      c, bsw_full
bsw_m34_buffer:
                ; copy RECSIZE bytes DTA -> SECTOR_BUF + (R AND 3) * 128 (S4: the record's
                ; place in sector n, not the size's)
                call    swr_r               ; HL = R
                ld      a, l
                and     3
                rra                         ; (Cy = 0 from the `and`: srl's result, 1 B)
                ld      h, a
                ld      a, 0
                rra
                ld      l, a                ; HL = (R AND 3) * 128
                call    dta_rec_w           ; DE = SECTOR_BUF + the record's end (D-WPFILE (a) S4: a new
                ex      de, hl              ; sector first writes the held one)
                ld      de, -SECTOR_BUF
                add     hl, de              ; HL = the record's end in the sector
                ld      de, (BDOS_WRBUFLEN)
                ex      de, hl
                or      a
                sbc     hl, de              ; CF: the record ends past the file's bytes in
                ex      de, hl              ; sector n -- exactly when the file grows
                call    c, swr_grow         ; (HL = the record's end in the sector)
                ; D-SEQMIX: written through, full or not (the pad zeros the rest). D-WPFILE (a) S4: HELD, not
                ; written -- the CF-3300 writes it when the writes leave it, at FCLOSE, DSKRST or WRBLK.
                call    wrseq_flush
                jr      c, bsw_full         ; disk full / write error
                ; (the post-write fix-ups -- BUFLEN := 0 at 512, else `dec WRSECIDX` back
                ; onto the sector -- are gone, D-COPYSLOW S3: the next call re-derives both)
bsw_ok:
                xor     a                   ; A = $00 success
                ret
bsw_err:
                ld      a, $FF
                ret

; (wrbytes_add_recsize moved in front of the $75A5 pin by D-IFFREAD2, for room.)

; fdel_body — MSX-DOS-1 kernel FDEL ($13) canonical entry $436C's real body
; (M26, tier2-m26-spec.md sec 2.2). CLEAN-ROOM, single exact-match only
; (same fat_find precedent as fren_body -- BDOSX3 only exercises an exact
; name; '?' wildcard multi-delete is out of scope, confirmed at sign-off).
; PLACEMENT NOTE: this body first landed appended to disk/fat.asm's own end
; (next to fren_ioerr/rdabs_ioerr/wrabs_ioerr -- the last folded into rdabs_ioerr
; by D-DSKFMT carve 17 -- following those three's own
; precedent), but that broke test_gdate.py/test_getdpb.py -- fat.asm's tail
; feeds straight into kernel.asm's own tightly-packed pinned-address
; corridor (GDATE $553C etc, disk/kernel.asm) with no slack for a body this
; size (same "64KB limit passed" class of hazard the FREN slice already hit
; once and worked around by using kernel.asm's OWN free tail instead -- see
; fdc_read_data_body below). Moved here for the same reason.
; Entry is a kernel-side FCB copy pointed to by DE (drive byte + 11-byte
; 8.3 name, zero-filled tail) -- same +1 name-field convention fren_body
; uses. Two things this body must do that fren_body didn't: (a) free the
; file's FAT12 chain (every cluster zeroed in EVERY on-disk FAT copy, via
; fat_next_cluster/fat_write_fat_entry) -- confirmed necessary by black-box
; on-disk $E5 forensics: stock frees both clusters of BDOSX3's 2-cluster
; scratch file, so a bare $E5 stamp alone would under-match stock (leak the
; chain); (b) only THEN stamp the directory entry's first byte $E5 and
; persist it. Order matters: fat_next_cluster/fat_write_fat_entry both use
; SECTOR_BUF as scratch, clobbering the dirent fat_find first located -- so
; the chain-free walk runs BEFORE re-locating the entry (a second fat_find
; call, cheap and reuses already-verified code rather than tracking a
; pointer across a clobbering call). IX holds the FCB-copy pointer across
; every helper call in this body (confirmed by inspection: fat_mount,
; fat_find, fat_next_cluster, fat_write_fat_entry, read_sector, and
; write_sector never touch IX -- only fopen_fill_body/fren_body do, in
; disk/fat.asm), so re-deriving the name pointer for the second fat_find is
; just IX+1 again.
; 🔴 D-FDELWILD (2026-11-10): EVERY MATCH IS DELETED, as on the CF-3300 -- FDEL "Z?.TMP"
; over Z1.TMP and Z2.TMP left neither there and one here (probes/disk/dosl/d5rendel.asm,
; scratchpad/dosl_d5_2.out). fdel_one deletes the first match; this repeats it until
; none is left (a deleted entry is $E5 and no longer matches). $FF only when the
; FIRST pass finds nothing; an I/O error (2) is passed through.
fdel_body:
                push    de
                call    fdel_one
                pop     de
                inc     a                   ; D-BDOSCARRY (2026-12-02): a miss ($FF) answers as SFIRST's -- A $FF,
                jp      z, ds_none          ; F $45 (the carry set), HL $00FF: the CF-3300's (AE_carry_fdel.out);
                dec     a                   ; `or a` had cleared fren_miss's carry. A again, Z iff 0, Cy kept
                ret     nz                  ; an I/O error
fdel_more:
                push    de
                call    fdel_one
                pop     de
                or      a
                jr      z, fdel_more        ; another one gone
                cp      $FF
                ret     nz                  ; an I/O error: A = 2, as fdel_one left it
                jr      fdel_ok             ; D-DISKREREAD (2026-11-26): fdel_relocate's identical
                                            ; success tail (clr_f306, HL = 0), 4 B
fdel_one:
                call    fcb_ix              ; IX = kernel FCB-copy pointer (held throughout);
                                            ; D-DOSDRVBX (2026-12-02): its drive
                call    mnt_find            ; FAT_FIRSTCLUS/FAT_FILESIZE set (a miss -> fren_miss)
                ld      hl, (FAT_FIRSTCLUS)
                ld      a, h
                or      l
                jr      z, fdel_relocate    ; zero-length file: no chain to free
fdel_free_loop:
                push    hl                  ; stack: [cur cluster]
                call    fat_next_cluster    ; HL := next link (cur was consumed as input)
                ex      (sp), hl            ; stack: [next]; HL := cur
                call    fwfe_zero ; zero cur's entry in every on-disk FAT copy  ; free = $000 (Microsoft FAT spec sec 3.2)
                jr      c, fdel_chain_ioerr
                pop     hl                  ; HL := next
                call    hl_cmp_eoc
                jr      nc, fdel_relocate   ; next >= $0FF8 -> chain fully freed
                add     hl, de              ; HL := next again (undo the probe subtraction)
                jr      fdel_free_loop
fdel_chain_ioerr:
                pop     hl                  ; discard the saved "next", keep the stack balanced
                jr      fdel_ioerr
fdel_relocate:
                ; SECTOR_BUF now holds FAT-sector content (clobbered by the chain
                ; walk above, or untouched if this file was zero-length) -- re-run
                ; fat_find for a fresh, valid dirent pointer + FAT_DIRSEC.
                call    mf_find             ; (a miss -> fren_miss)
                ld      (hl), $E5           ; CP/M delete marker (Microsoft FAT spec sec 3.1)
                ld      de, (FAT_DIRSEC)
                call    fws_mbuf            ; D-WPFILE (a) S1: the entry is in FAT_MBUF now
                jr      c, fdel_ioerr
                call    img_flush           ; D-COPYSLOW step 3 S3: the freed chain, after the entry
                jr      c, fdel_ioerr       ; (the CF-3300's order: the directory, then the FAT)
fdel_ok:                                    ; (fdel_body's success exit too)
                jp      fw_hl0              ; $F306 := 0, A = HL = 0 (pinned exit value) -- D-P1NONEXP's room
; (fdel_miss -- byte-identical to disk/fat.asm's fren_miss -- removed by D-DISKCARVE,
; 2026-11-07: its three callers jump to fren_miss, A = $FF, CF set, $F306 = 0)
fdel_ioerr:
                jp      fren_ioerr          ; D-DISKROOM: the same body (clr_f306, CF, A = 2)

; fcb_fatst -- FAT_FIRSTCLUS := FCB +26..27, FAT_FILESIZE := FCB +16..19 (IX = the FCB).
; It stood twice, inline, in wfs_geom and rrnd_position (D-DSKFMT's carve, 2026-11-10).
; Out: HL = the size's high word; A, BC, DE untouched.
; mnt_find -- IX = an FCB: fat_mount, then fat_find its name (+1). Found: returns,
; HL = the entry, Cy = 0. Unreadable or not found: DROPS its return address and goes
; to fren_miss (A = $FF, Cy = 1) -- so the caller's own caller gets that answer, as
; the callers' `jp c, fren_miss` did; nothing else may be on the stack. mf_find skips
; the mount. It stood in fopen_fill_body, fdel_one and (the find) fdel_relocate
; (D-DSKFMT's carve, 2026-11-10).
mnt_find:
                push    ix
                pop     de
                call    fat_mount
                jr      c, mf_miss
mf_find:
                push    ix
                pop     hl
                inc     hl                  ; HL -> FCB+1, the 8.3 name (fat_find's contract;
                                            ; it reads no DE and sets it in fat_dir_start) --
                                            ; D-DISKREREAD (2026-11-26): straight into HL, 1 B
                call    fat_find
                ret     nc
mf_miss:
                pop     af                  ; (A and the flags are fren_miss's)
                jp      fren_miss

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
; RDRND ($21) / WRRND ($22) canonical entries $4788/$4793's real bodies (M26,
; tier2-m26-spec.md §2.3). CLEAN-ROOM. Entry is the same kernel FCB-copy
; convention as fdel_body/rdabs_body/wrabs_body: DE -> a 37-byte scratch copy
; of the FCB at $DA40; copy+33 = the FCB random-record field r0 (BDOS $18 SETRND
; / direct FCB poke). SCOPE: r0 and r1 (copy+33 / +34: records 0..65535, more
; than a 720 KB disk holds) position the record since D-RRND256 (2026-11-22); it
; was r0 alone at implementation time, so records past 255 went to RR mod 256. PLACEMENT: kernel.asm's free tail (not disk/fat.asm's own end), per the
; FDEL slice's placement lesson (fat.asm's tail starves kernel.asm's own
; pinned-address corridor of slack for a body this size).
;
; rrnd_position seeds the existing sequential-read iterator (FAT_CURCLUS/
; FAT_CLUSSEC/BDOS_RECIDX/BDOS_BYTESLEFT/BDOS_DTA) to point at record r0,
; reusing fat_open + repeated fat_read_file_sector calls (each one reads
; exactly one more sector and advances the cluster chain as needed) rather
; than a dedicated fast-seek -- correct and simple, and the only sector-
; addressing arithmetic (firstData + (cluster-2)*secPerClus + clussec)
; already exists inside fat_read_file_sector/frs_mul_body. rdrnd_body then
; reuses bdos_seqread verbatim for the actual transfer (§4 non-goal: no
; change to bdos_seqread_body itself). wrrnd_body CANNOT reuse
; wrseq_body/bdos_seqwrite the same way -- that engine is append-oriented
; (BDOS_WRMODE-gated, a 512-byte-flush model for a file opened by FMAKE) and
; wrong for overlaying 128 bytes mid-file into a file opened for READ by
; FOPEN -- so it is a small, new read-modify-write body instead: overlay the
; DTA's 128 bytes into the sector rrnd_position already loaded into
; SECTOR_BUF, then persist via write_sector. Because fat_read_file_sector
; does not expose the absolute sector number it just read (only frs_mul_body,
; entered by `jp`, computes it, mid an unrelated read call already committed
; to SECTOR_BUF), wrrnd_body's rrnd_sector helper mirrors that same formula
; independently (does NOT modify frs_mul_body -- §4 non-goal) using the
; POST-call FAT_CURCLUS/FAT_CLUSSEC state: fat_read_file_sector always
; finishes with FAT_CURCLUS already advanced to the sector it read (if
; needed) and FAT_CLUSSEC incremented by exactly one past it -- so
; `FAT_CLUSSEC - 1` safely recovers the clussec of the sector just read, with
; no off-by-one or cluster-boundary hazard (confirmed by reading
; fat_read_file_sector's own body: the increment always follows the read,
; never precedes it, and is never separately normalised/wrapped).
;
; Register contract (capture, tier2-m26-spec.md §2.3): entry A=$25 B=$00
; C=$00 DE=$DA40 SP=$DBFE ret=$D88A (FDEL-dispatcher class, not RDABS's — no
; addr-low fingerprint, C is not the function number); exit A=$00 H=$00
; L=$00 on success. Stock's one clear random-op FCB side effect: CR (user
; FCB+32, mirrored at copy+32) := r0's low byte post-call -- reproduced here
; explicitly (copy+32 := copy+33) since it is a per-call random-op effect,
; not a generic kernel copy-back artifact (contrast fdel_body's DE=$03D0,
; which the kernel already reproduced with no fdel_body code at all).
rrnd_position:                              ; (its `call seq_dirty`: gone, D-COPYSLOW S3)
                call    get_rr              ; HL = the record (r0 / r1 -- D-RRND256)
rrnd_pos_hl:                                ; srd_pos: HL = the record
                ; 🔴 D-RRND256 (2026-11-22): the WHOLE record positions it. It was r0 alone
                ; ("0..255, up to a 32640-byte file"), so past record 255 every RDRND /
                ; WRRND / WRZER / RDBLK went to record RR mod 256 -- record 300's write
                ; landed on 44 (probes/bios/spec/xrrnd1.asm, scratchpad/XRRND1_run1.out);
                ; the size and clusters, from the whole RR, looked right. Held on the stack
                ; across mount / find / open (all clobber the registers).
                push    hl                  ; [rec]
                call    dta_from_dos
                                            ; the kernel's real SETDTA only ever
                                            ; touches DOS_DTAPTR, never BDOS_DTA)
                ; 🔴 D-RDRNDMULTI (2026-10-01): find THIS FCB's file first. fat_open
                ; alone re-primed from FAT_FIRSTCLUS/FAT_FILESIZE, i.e. whatever the
                ; LAST fat_find found -- two FCBs read alternately with RDRND both
                ; read the last-found file (disk_probe_wrblk_alt.py --rnd: OUT2.BIN
                ; 12h x 8 where the CF-3300 gives 11h..18h). D-RDBLKMULTI's fix.
                call    fat_mount
                jr      c, rrnd_pos_drop    ; unreadable disk -> both callers' Cy path
                push    ix
                pop     hl
                inc     hl                  ; HL -> copy+1, the 8.3 name (fat_find's contract)
                call    fat_find            ; Cy=0 found -> FAT_FIRSTCLUS/FAT_FILESIZE set
                jr      c, rrnd_pos_drop    ; no such file -> both callers' Cy path
                ; 🔴 D-RNDLIVE (2026-11-10): the chain and the size come from the FCB, not
                ; the directory. The entry is only rewritten at FCLOSE, so after WRRND /
                ; WRBLK / WRZER grew an open file the directory still said its old size
                ; (often 0): RDRND of a record just written answered "past the end" (A = 1)
                ; where the CF-3300 reads it (probes/disk/dosl/d6rand.asm,
                ; scratchpad/dosl_d6_2.out). The FCB's +26 and +16..19 are kept current
                ; by every write (wrblk_fcb_keep, wrrnd_extend) and filled by FOPEN.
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
                pop     af                  ; A = record-in-sector; F = the `and 3`'s: Cy = 0 ok (2026-12-03, 1 B)
                ld      (BDOS_RECIDX), a
                ret
rrnd_pos_drop:
                pop     hl
                ret                         ; Cy kept

                                            ; arithmetic, which stood here inline (D-DSKFMT
                                            ; defrag, 2026-11-09; both callers reload HL
                                            ; and write_sector sets A / B / C itself)

rdrnd_body:
                call    fcb_ix              ; IX = kernel FCB-copy pointer; D-DOSDRVBX (2026-12-02): its drive
                ld      a, (ix+33)          ; CR := r0 MOD 128 FIRST: the CF-3300 sets it
                and     $7F                 ; past the end of the file too (A = 1; probes/
                ld      (ix+32), a          ; disk/wrzer.asm's records 21 / 23 -- D-WRZER)
                call    rrnd_position
                jr      c, rrnd_eof
                call    bdos_seqread_body        ; A=$00 record delivered / $01 EOF
                or      a
                jr      nz, rrnd_finish     ; EOF from seqread -- pass A through, HL untested
                jr      wrrnd_ok            ; CR, EX and the cluster fields, as WRRND / WRZER now (D-WRZEREXT, 11 B)
                                            ; (2026-11-26): WRRND's identical 5 bytes, 3 B
rrnd_eof:
                ld      a, $01              ; positioned past end-of-file
                jr      rrnd_finish

wrrnd_body:
                call    fcb_ix              ; IX = kernel FCB-copy pointer; D-DOSDRVBX (2026-12-02): its drive
                ld      (ix+14), 0          ; D-BDOSFCB: +14 := 0, as RDRND's rdrnd_ex does
                                            ; -- the CF-3300 clears it on an in-file WRRND
                                            ; too (scratchpad/bdosfcb_run2.out, row 12)
                call    rrnd_position
                jr      c, wrrnd_ext        ; past EOF: D-WRRNDEXT grows the file (WRBLK's
                                            ; machinery); M26 had scoped FAT growth out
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
                call    wrrnd_extend        ; M36: grow ix+16..19 + the on-disk dirent if this
                                            ; write landed past the previous end-of-file
                jr      c, wrrnd_ioerr
wrrnd_ok:                                   ; (RDRND's and WRZER's success too)
                ld      a, (ix+33)          ; CR (copy+32) := r0 MOD 128 (D-RNDFCB; 🔨 D-WRZEREXT 2026-12-03: WRRND /
                and     $7F                 ; WRZER stored the raw low byte -- 156 where the references hold 28)
                ld      (ix+32), a
                call    rdrnd_ex            ; +12 EX := RR >> 7, +14 := 0, +28..31 the record's cluster (R-BK-PAST255FCB)
wrrnd_zero:                                 ; (RDRND's success exit too)
                jp      fw_hl0              ; A = HL = 0, $F306 := 0, an `xor a`'s flags: rrnd_finish's own
                                            ; result for these (D-P1NONEXP's room)
wrrnd_ioerr:
                ld      a, 2                ; generic FDC I/O error (fdc_read_data convention,
                                            ; untested by BDOSX3 -- no negative-path record)
rrnd_finish:                                ; shared tail: M20 dispatcher-flag rule, preserve A and HL
                ; 🔨 D-BLKIOPERCALL (2026-12-02): NO FAT write-back here any more. D-COPYSLOW step 3 S3 wrote a
                ; dirty image back at the end of every WRBLK / WRRND / WRZER call, from M1 (a 128 KB COPY: one
                ; write-back after each of its three big calls). The separating case says otherwise: 8 WRBLK calls
                ; of 2 clusters each -- the CF-3300 writes NO FAT sector during them, only at FCLOSE
                ; (scratchpad/AE_fdcseq_calls.out); the 32 KB WSEEK write likewise (AE_fdcseq_wseek_cf.out). M1's
                ; write-backs fit "when the ONE FAT buffer is wanted for something else" -- the COPY reads its
                ; source between calls; zerobas's FAT is a whole RAM image, so its write-back is FCLOSE's
                ; (close_read -> fdu_write -> img_flush). clr_f306 touches A / F only.
                push    af
                call     clr_f306
                pop     af
                ret
; 🔴 D-WRRNDEXT (2026-11-08): WRRND / WRZER PAST THE END OF THE FILE. rrnd_position
; refuses there (M26 scoped FAT growth out), so under MSX-DOS a random write that
; grows a file answered A = $02 where the CF-3300 writes it (probes/disk/wrzer.asm,
; scratchpad/wrzer_stock3.out). WRBLK already grows a file from the FCB's own state
; (wrblk_fcbstate / wroe_ext) and leaves the sectors an extension skips unwritten --
; WRRND's face on the CF-3300 (the disk's bytes kept). So: one record of 128 bytes
; by wrblk_body -- FCB +14..15 := 0 (WRBLK's 128 default; the CF-3300 leaves 0 there,
; scratchpad/bdosx9_stock.out $04FE) -- with RR put back after (WRBLK advances it,
; WRRND does not), then WRRND's own success tail; a failure keeps WRBLK's A (1 full,
; 2 I/O). IX = the FCB copy (wrrnd_body set it).
wrrnd_ext:                                  ; (a record past 1 MB: wrblk_huge answers
                push    ix                  ; disk full, A = 1, passed on below -- D-BDOSSEQ)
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
                ld      h, 0                ; D-REFUSALREGS (2) (2026-12-02): a refused WRRND answers as the CF-3300's --
                ld      l, a                ; HL = A (L 1 on a full disk; "HL = 1" fits that row too: an I/O error's
                push    af                  ; L is unmeasured) and CR := r0 as on success (AE_fw_wrrnd.out), 11 B
                ld      a, (ix+33)
                ld      (ix+32), a
                pop     af
                jr      rrnd_finish

