; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; BDOS FSIZE ($23) and random block write WRBLK ($26).
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== M28 (tier2-m28-blockrandom-spec.md): $23 FSIZE + $26 WRBLK ===============
; Completes the block/random FCB surface: a real GET FILE SIZE and a real RANDOM
; BLOCK WRITE. Both land here, in the same free-region corridor as the FDC-window
; fix bodies (0 canonical entries, no FDC window) -- net-zero, `ds $75A5 - $` below
; still pins k_75A5 exactly.

; ff_secloop..ff_found — RELOCATED VERBATIM from disk/fat.asm's old $47B9-$4828 span
; (M28 §3.1/§4, [LANDED-B]). $47BE (5 bytes inside the old ff_secloop, the `jr z,
; ff_notfound`) is the kernel's FIXED canonical $26 WRBLK dispatch entry -- a
; collision freed the same way the FDC-window fix and M26 free colliding canonical
; addresses: relocate OUR code, not the kernel's $D8BE dispatch table (not ours to
; edit). Position-free: reached only by fat_find_body's `jp ff_secloop` (runtime.asm)
; and its own internal `jr ff_secloop` back-edge; every ff_* label below is local to
; this block, so the whole unit moves as one byte-identical piece (no jr/jp
; conversions needed -- unlike fdc_entloop_body/fdc_useslot_body, which split into
; two separately-addressed routines, this block keeps its single entry point).
; fsize_body — MSX-DOS-1 kernel FSIZE ($23) canonical entry $501E's real body
; (M28 §3.2). Wired IN PLACE at $501E (dead-$00 pad, no relocation -- [LANDED-B]).
; Entry: DE=$DA40 (kernel 37-byte FCB copy, name pre-filled at copy+1..11),
; A=$25/B=$00/C=$00, ret=$D88A -- same dispatcher class as $4788/$4793 (M26).
; Locates the file (fat_mount + fat_find, reused wholesale from the existing dir
; search) and sets copy+33..35 = ceil(size/128) as a 24-bit little-endian count;
; not found -> A=L=$FF (map.grauw.nl _FSIZE contract). The prior stub returned a
; constant A=L=$03 for every input and never searched or wrote the field at all.
; CLEAN-ROOM: reuses fat_mount/fat_find (our own, pre-existing) + the published
; GET FILE SIZE contract; no stock routine internals decoded.
fsize_body:
                call    fcb_ix              ; IX = kernel FCB-copy pointer ($DA40);
                                            ; D-DOSDRVBX (2026-12-02): its drive
                                            ; D-DISKREREAD (2026-11-26): no `push ix / pop de` --
                                            ; DE still holds it, 3 B
                call    fat_mount
                jr      c, fsize_miss
                push    ix
                pop     hl
                inc     hl                  ; HL -> copy+1, the 11-byte 8.3 name (fat_find's
                                            ; contract; it takes no DE) -- D-DISKREREAD
                                            ; (2026-11-26): straight into HL, no `ex`, 1 B
                call    fat_find            ; Cy=0 found -> FAT_FILESIZE set
                jr      c, fsize_miss
                ; r0..r2 := ceil(FAT_FILESIZE / 128) = (size + 127) >> 7, 24-bit.
                ld      hl, (FAT_FILESIZE)
                ld      de, (FAT_FILESIZE + 2)
                ld      bc, 127
                add     hl, bc
                jr      nc, fsize_noc
                inc     de
fsize_noc:
                ; 32-bit DE:HL >>= 7 (7 iterations of a whole-value logical shift right;
                ; the discarded top byte, D, is always 0 for any file this ROM's FAT12
                ; volumes can hold).
                add     hl, hl              ; (DE:HL << 1) >> 8 = DE:HL >> 7: B = 0 from `ld bc, 127`
                rl      e                   ; (D-BLKIOPERCALL's room, 2026-12-02: 1 B, no loop)
                rl      d
                ld      l, h
                ld      h, e
                ld      e, d
                ld      d, b
                rl      d                   ; D = bit 31
                ; r0..r2 = low 24 bits of DE:HL = L, H, E (LE)
                call      set_rr
                ld      (ix+35), e
                xor     a                   ; A = 0 = found
                ld      (ix+14), a          ; D-FSIZERS (2026-12-02): +14 := 0, +15 kept -- both references
                                            ; (BLOCKS.md R-BK-FSIZE / R-BK-ROUND4: $0180 -> $0100), 3 B
                jr      fsz_t               ; D-DISKREREAD (2026-11-26): one `ld l,a / jp` for both
                                            ; arms, 2 B (ld / jr keep the flags)
fsize_miss:
                ld      a, $FF
fsz_t:
                ld      l, a                ; L := A (A=L=0 found, the pinned success contract;
                                            ; A=L=$FF not-found)
                jp      rrnd_finish         ; jp: rrnd_finish is far below (out of jr range)

; ===========================================================================
; $26 WRBLK — RANDOM BLOCK WRITE (M28 §3.3, [LANDED-A]/[LANDED-B])
; ===========================================================================
; wrblk_body — the real $47BE canonical WRBLK entry. Entry: DE=$DA40 (kernel FCB
; copy), HL = requested record count, A=$26/B=$00/C=$00, ret=$D88A. Contract
; ([LANDED-A]): RS = copy+14..15 (0 -> 128); start record RR = copy+33..35
; (24-bit LE); byte budget = (HL*RS) & $FFFF; CR/EX (copy+32/+12) untouched;
; past-EOF writes grow the file with a CONTIGUOUS FAT chain through the gap (no
; sparse holes; gap bytes stay whatever was already on disk -- no zero-fill);
; size := max(old, new_RR*RS); RR += HL_REQUESTED (not actual -- the write-side
; advance asymmetry vs RDBLK's actual-based advance); return A=0, HL = the
; ORIGINAL requested count (preserved, carries no result). HL=0 is a size-only
; call (no data written): RR-at-or-past-EOF sets the size field AND grows the
; chain to hold it (D-WRBLK0STALE, 2026-12-02 -- it used to leave the chain alone:
; a size with no clusters behind it; wzp_grow below);
; RR-before-EOF is the SHRINK path, which stock gets wrong (leaves the FAT
; inconsistent -> a later FCLOSE fails) -- signed off (§6 Q3) to do the SANE
; thing instead: free the tail chain + EOF-mark so FCLOSE keeps succeeding. This
; is an INTENTIONAL, DOCUMENTED divergence from stock's known-broken behaviour,
; not a regression (see tier2-bdos-coverage.md).
; Unlike RDRND/WRRND (which re-find the file for FAT_FIRSTCLUS/FAT_FILESIZE only
; -- they reused the last FOPEN's globals until D-RDRNDMULTI -- and never write
; the directory entry), WRBLK must
; persist size/first-cluster back to disk -- so it re-locates the entry itself
; (fat_mount + fat_find on copy+1..11) to recover FAT_DIRSEC/a dirent offset for
; fat_dir_update, exactly like fsize_body/fopen_fill_body/fren_body already do.
; This also freshly re-confirms FAT_FIRSTCLUS/FAT_FILESIZE (redundant with the
; kernel's own FOPEN for the same file, but harmless) before the per-record loop.
; CLEAN-ROOM: reuses fat_mount/fat_find/fat_alloc_cluster/fat_next_cluster/
; fat_write_fat_entry/fat_dir_update/write_sector (our own, pre-existing) + the
; published RANDOM BLOCK WRITE contract (map.grauw.nl) + the [LANDED-A] oracle
; contract; no stock routine internals decoded.
wrblk_body:
                ld      (WRBLK_REQ), hl     ; capture the requested count FIRST -- everything
                                            ; below clobbers HL (fat_mount/fat_find/the multiply)
                call    fcb_ix              ; IX = kernel FCB-copy pointer ($DA40);
                                            ; D-DOSDRVBX (2026-12-02): its drive
                ; 🔴 D-BLKIOPERCALL (2026-10-08): NO MOUNT AND NO FIND PER CALL. This
                ; re-read the boot sector and walked the root directory on EVERY
                ; WRBLK -- a 32 KB write in 256 B blocks took 8.8x the CF-3300's
                ; (disk_probe_wrblk_alt.py --wseek). Everything they recovered is
                ; in the FCB already (FOPEN / FMAKE fill it, wrblk_fcb_keep keeps
                ; it): wrblk_fcbstate, in the fill beside hk_fmake (this region has
                ; no room).
                call    wrblk_fcbstate
                jp      c, wrblk_ioerr
                ; reseed our own DTA cell (M19 lesson: the kernel's real SETDTA only
                ; ever touches DOS_DTAPTR, never BDOS_DTA).
                call    dta_from_dos
                ; resolve RS := copy+14..15, 0 -> 128 (RECSIZE)
                ld      e, (ix+14)          ; D-DISKREREAD (2026-11-26): straight into E / D, not
                ld      d, (ix+15)          ; through A, 2 B
                ld      a, d
                or      e
                jr      nz, wrblk_rs_ok
                ld      de, RECSIZE
wrblk_rs_ok:
                call    wrblk_huge          ; WRBLK_RS := DE; D-BDOSSEQ: 1 MB on -> full
                ; load RR (24-bit, copy+33..35) into WRBLK_REC
                call    get_rr              ; the low word through HL (reloaded just below) -- D-FOREIGNBASIC's room
                ld      (WRBLK_REC), hl
                ld      a, (ix+35)
                ld      (WRBLK_REC + 2), a
                ; D-WRBLK0STALE (2026-12-02): the iterator is cleared HERE, ahead of the
                ; zero-count branch -- it was cleared below it, so the zero path inherited
                ; the PREVIOUS WRBLK's cursor (another file's, possibly) and wrblk_fcb_keep
                ; stamped it into this FCB's +28..+31. Moved, not added: 0 B.
                xor     a
                ld      (WRBLK_CURVALID), a
                ; HL_requested == 0 ? -> size-only / shrink path (no per-record loop)
                ld      hl, (WRBLK_REQ)
                ld      a, h
                or      l
                jp      z, wrblk_zero_path
                ; 🔴 D-WRBLKRS (2026-10-01): A BYTE TRANSFER, NOT A 128-BYTE-RECORD ONE.
                ; The old loop moved RS bytes a record but POSITIONED as if every
                ; record were 128 B (record-in-sector = REC & 3, sector = REC / 4),
                ; so RS = 1 -- MSX-DOS1's ordinary block-I/O idiom and step 10's
                ; channel shape -- put byte 255 in "sector 63": a 32-cluster chain
                ; for 256 bytes, while the CF-3300 wrote one cluster
                ; (probes/disk/disk_probe_wrblk_alt.py). Now: start = RR * RS,
                ; budget = (HL * RS) & $FFFF (the contract above), one SECTOR a
                ; step. WRBLK_REC holds the 24-bit BYTE offset and WRBLK_CNT the
                ; bytes still to write. RS = 128 writes the same bytes as before, in
                ; fewer sector writes. Nothing here touches WBUF before the loop
                ; (wrblk_off24's note).
                ld      de, (WRBLK_RS)
                ; (wrblk_mul16, its only call, inline since D-DISKROMHOST step 2b: 4 B)  ; HL = (HL * RS) & $FFFF
; wrblk_mul16 -- HL := (HL * DE) & $FFFF, MSB-first shift-and-add. D-WRBLKRS: the
; byte budget, WRBLK's documented `(HL*RS) & $FFFF`. Trashes A, BC, DE.
                ld      b, h
                ld      c, l                ; BC = the multiplicand
                ld      hl, 0
                ld      a, 16
wm16_lp:
                add     hl, hl
                ex      de, hl
                add     hl, hl              ; DE <<= 1, CY = its old MSB
                ex      de, hl
                jr      nc, wm16_no
                add     hl, bc
wm16_no:
                dec     a
                jr      nz, wm16_lp
                ld      (WRBLK_CNT), hl
                call    wrblk_off24         ; WRBLK_REC := (RR * RS) & $FFFFFF
                                            ; (WRBLK_CURVALID := 0 moved above the zero-count
                                            ; branch, D-WRBLK0STALE)
                call    wrblk_fits          ; D-FULLWRITE: the whole request checked before a byte is
                jp      c, wrblk_full       ; written -- A 1, HL 0, nothing written (the CF-3300's answer)
wrblk_loop:
                ld      hl, (WRBLK_CNT)
                ld      a, h
                or      l
                jr      z, wrblk_loop_done
                ld      hl, (WRBLK_REC + 1) ; D-DISKREREAD (2026-11-26): the shift in HL, not B:A
                call    hl_shr1             ; (wrblk_position_sec takes BC only), 2 B
                ld      b, h
                ld      c, l                ; BC = offset >> 9 = sector-in-file
                call    wrblk_position_sec  ; Cy=0 ok, SECTOR_BUF <- target sector's bytes, unless
                                            ; this pass writes the whole sector (D-COPYSLOW
                                            ; 2026-12-01: no pre-read, wroe_read in runtime.asm)
                jp      c, wrblk_full
                ld      de, (WRBLK_REC)     ; D-DISKREREAD (2026-11-26): one word load, masked in D;
                ld      a, d                ; `and 1` leaves CF = 0 for the sbc (no `or a`), 3 B
                and     1
                ld      d, a                ; DE = offset & 511 = within
                ld      hl, 512
                sbc     hl, de              ; HL = room left in this sector
                push    de                  ; [within]
                ld      de, (WRBLK_CNT)
                push    hl                  ; D-DISKREREAD (2026-11-26): no `or a` -- CF = 0 from
                sbc     hl, de              ; 512 - within (never borrows; push / ld keep it), 1 B
                pop     hl
                jr      c, wrblk_room       ; room < remaining -> chunk = room
                ex      de, hl              ; else chunk = remaining
wrblk_room:
                ld      b, h
                ld      c, l                ; BC = chunk
                pop     hl                  ; HL = within
                push    bc                  ; [chunk]
                bit     1, b                ; 🔨 D-BLKIOPERCALL (2026-12-03): B = 2 -- a WHOLE sector (512), copied
                call    nz, wh_pre          ; over a buffer nothing read in: a held OTHER sector goes out first
                call    dta_chunk           ; SECTOR_BUF + within := the caller's bytes
                ld      (BDOS_DTA), hl
                call    rrnd_sector         ; DE = absolute logical sector to persist (Cy = 0: clus_sec's add)
                ld      (DBUF_DIRTY), de    ; HELD -- a sector a call writes only PART of waits (dbuf_chk writes it
                pop     bc                  ; when another sector is read; FCLOSE's img_flush at the latest); chunk
                bit     1, b
                call    nz, dbuf_flush      ; a WHOLE sector is written in the call -- the CF-3300's
                jr      c, wrblk_ioerr      ; (scratchpad/AE_fdcseq_xgs1.out / xgs2.out / AE_fdcseq_partial.out)
                ld      hl, (WRBLK_REC)
                add     hl, bc
                ld      (WRBLK_REC), hl     ; offset += chunk (24-bit)
                jr      nc, wrblk_off_nc
                ld      hl, WRBLK_REC + 2
                inc     (hl)
wrblk_off_nc:
                ld      hl, (WRBLK_CNT)
                or      a
                sbc     hl, bc
                ld      (WRBLK_CNT), hl     ; remaining -= chunk
                jr      wrblk_loop
wrblk_loop_done:
                ; new_RR := RR_start + HL_requested (24-bit + 16-bit)
                call    get_rr              ; straight into HL (reloaded below) -- D-FOREIGNBASIC's room
                ld      de, (WRBLK_REQ)
                add     hl, de
                call      set_rr            ; (loads only: the add's carry survives it)
                jr      nc, wld_nc          ; D-DISKCARVE (2026-12-02): +35 += the carry, 3 B -- A / F are
                inc     (ix+35)             ; dead after (rh_flush / wmr_core reload them)
wld_nc:
                ; size := max(old size, new_RR * RS)
                call    wrblk_mul_rr_rs     ; WRBLK_MULACC := (ix+33..35, = new_RR) * RS
                call    wrblk_size_max
                call    wrblk_set_wrfirst
                ; (wrblk_fcb_keep, via wzp_dirupdate) D-WRBLKSEEK: FCB +16/+26/+28/+30, as stock
                ; D-WRBLKDIR (2026-11-08): NO directory update per call -- the CF-3300
                ; touches the entry only at FCLOSE (fdccount_run.out: 72 writes for 64
                ; data sectors; ours wrote the entry every call). The close writes it
                ; from the FCB (bdos_close -> close_read -> cr_dir), which
                ; wrblk_fcb_keep keeps current.
                jr      wzp_dirupdate       ; D-DISKREREAD (2026-11-26): wzp_dirupdate's tail is this
                                            ; one, byte for byte, 7 B
wrblk_zero_path:
                ; HL_requested == 0: compute target := RR (unchanged) * RS, then hold
                ; (target == old size), grow (target > old size) or shrink (target < old
                ; size). RR itself is NOT advanced (+= 0, a no-op) per [LANDED-A].
                ; 🔴 D-WRBLK0STALE (2026-12-02): the GROW ALLOCATES. This said "grow-or-hold
                ; (no chain change)" and did exactly that: a size with no chain behind it
                ; (an empty file set to 100 B kept +26 = 0, and RDBLK of its 100 bytes read
                ; nothing, A = 1). Measured on the VG-8020 + NMS 1200 and the CF-3300: both
                ; allocate the chain the new size needs (empty -> 100 B: one cluster; 100 ->
                ; 3000: 3; a 4-cluster file -> 6000: 6), and both leave +28/+29 = +26, +30/+31
                ; = 0 after EVERY HL-0 call, grow, hold or shrink (wzp_seed).
                call    wrblk_mul_rr_rs     ; WRBLK_MULACC := (ix+33..35, = RR unchanged) * RS
                call    mulacc_cmp          ; WRBLK_MULACC vs FAT_FILESIZE (Cy = below)
wzp_decided:
                jr      c, wzp_shrink       ; MULACC < FAT_FILESIZE -> shrink path
                call    wrblk_size_max      ; MULACC >= old size: BDOS_WRBYTES := it; Z = equal
                                            ; (its ldir keeps Z and Cy = 0)
                call    nz, wzp_grow        ; grown: the chain to ceil(size / cluster) clusters
                jp      c, wrblk_full       ; disk full mid-grow: A = 1, as the record path's
                jr      wzp_keep
wzp_shrink:
                call    wrblk_shrink        ; frees the tail chain + EOF-marks; sets
                                            ; BDOS_WRBYTES itself (not via wrblk_size_max)
                jr      c, wrblk_ioerr2
wzp_keep:
                call    wzp_seed            ; BDOS_WRFIRST, +28..+31 := first cluster / 0
                                            ; (disk/pageenv.asm, for room)
wzp_dirupdate:
                ; D-WRBLKTRUNC (2026-11-10): the FCB, NOT the entry. This wrote the entry
                ; (the new size) and left FCB +16..19 at the OLD one, and FCLOSE writes the
                ; entry from the FCB (cr_dir): a 20-record file cut to 10 closed at 2560 B
                ; on a 2-cluster chain (D-DOSLADDER D7, scratchpad/dosl_d7_trunc_ours.out).
                ; The CF-3300 sets the FCB's size here and leaves the entry to FCLOSE
                ; (scratchpad/dosl_d7_trunc_stock.out) -- as the record path does.
                call    wrblk_fcb_keep
                xor     a
                jr      wrblk_fin_req       ; D-DISKREREAD (2026-11-26): one `ld hl,(WRBLK_REQ)`, 3 B
wrblk_ioerr:
wrblk_ioerr2:
                ld      a, 2                ; generic FDC I/O error (fdc_read_data convention)
wrblk_fin_req:
                ld      hl, (WRBLK_REQ)     ; (= 0 on the zero path)
wrblk_finish:                              ; shared tail: M20 dispatcher-flag rule, preserve A/HL
                jp      rrnd_finish         ; D-DISKREREAD (2026-11-26): IS rrnd_finish -- clr_f306
                                            ; touches only A / F / $F306, so the push / pop of HL
                                            ; guarded nothing, 5 B
; wrblk_fits -- D-FULLWRITE (2026-12-02): does the WHOLE request fit, before a byte is written? The CF-3300
; checks first: a WRBLK / WRRND that cannot fit writes nothing, claims nothing, and answers A 1, HL 0 -- and
; leaves even the clusters the file already has as they were (BDOSXG's separating row, scratchpad/AE_g8_twice.out).
; zerobas wrote sector by sector, so the clusters claimed before the disk ran out stayed in the FAT with no
; entry pointing at them (lost clusters, scratchpad/AE_g8_wrblk_img.out). in: WRBLK_REC (the 24-bit offset),
; WRBLK_CNT (bytes, > 0), FAT_FIRSTCLUS, the image mounted (wrblk_fcbstate). out: CF = it does not fit.
; Clobbers AF, BC, DE, HL.
wrblk_fits:
                ld      hl, (WRBLK_REC)
                ld      de, (WRBLK_CNT)
                dec     de
                add     hl, de
                ld      a, (WRBLK_REC + 2)
                adc     a, 0                ; A:HL = the last byte's offset
                ld      l, h
                ld      h, a
                call    hl_shr1             ; HL = its sector in the file
wf_sec:                                     ; (in: HL = the last sector in the file -- wzp_grow's entry)
                ld      a, (FAT_SECPERCLUS)
                ld      e, a
                ld      d, 0
                ld      b, d
                ld      c, d                ; BC = the clusters the request reaches
wf_div:
                inc     bc
                or      a
                sbc     hl, de
                jr      nc, wf_div
                ld      hl, (FAT_FIRSTCLUS)
wf_walk:                                    ; less the ones the chain has
                push    hl
                call    hl_isdata           ; CF iff HL is not a data cluster (0 / 1 / the end)
                pop     hl
                jr      c, wf_count
                dec     bc
                ld      a, b
                or      c
                ret     z                   ; all of them there: it fits
                call    fat_next_cluster    ; (BC kept)
                jr      wf_walk
wf_count:
                ld      d, b
                ld      e, c
                call    fat_count_upto      ; DE = the free clusters, counted up to BC (kept)
                ex      de, hl
                or      a
                sbc     hl, bc              ; CF iff free < needed (the count stops AT the need)
                ret

; wrblk_position_ext — position (or extend) the file's iterator to record
; WRBLK_REC (24-bit). M29 (tier2-m29-wrblk-position-cursor-spec.md): keeps an
; incremental cursor (WRBLK_CURVALID/WRBLK_CURSEC) across calls within one
; wrblk_body invocation instead of re-fat_open-ing and re-walking from the head
; every time -- WRBLK_REC is strictly non-decreasing per call (kernel-wrblk.asm `wrblk_loop`),
; so the target sector-in-file is always >= the cursor's last position. First
; call this wrblk_body invocation (or any call once positioned) still walks
; forward via wrblk_read_or_extend_sector exactly as the old from-head walk did;
; only the redundant re-walk of already-visited sectors is elided. Unlike
; rrnd_position, EXTENDS the chain contiguously through any gap instead of
; returning EOF ([LANDED-A]/§6 Q2 full past-EOF extend).
;   out: Cy = 0 ok (SECTOR_BUF holds the target sector's current on-disk bytes --
;        a freshly allocated sector reads back whatever is already on the disk,
;        "uninitialised", no zero-fill, EXCEPT the delta==0 same-sector case,
;        where SECTOR_BUF already holds it from the previous call -- no I/O --
;        and, D-COPYSLOW (2026-12-01), a pass that writes the WHOLE sector
;        (WRBLK_REC on a sector boundary, WRBLK_CNT >= 512): no read at all,
;        SECTOR_BUF unchanged, every byte of it about to be the caller's);
;        Cy = 1 = disk full / I/O error
;        (the old WRBLK_RECSEC record-in-sector output died with D-WRBLKRS;
;        the cell is wrblk_seek's sector-in-cluster now)
wrblk_position_sec:                         ; D-WRBLKRS: in BC = the target SECTOR-in-file
                                            ; (the caller computes it from a BYTE offset;
                                            ; the record -> sector head that assumed 128 B
                                            ; records is gone)
                ld      a, (WRBLK_CURVALID)
                or      a
                jr      z, wpe_fresh
                ; --- cursor valid: incremental path, no fat_open ---------------
                push    bc                  ; save target_sec
                pop     hl                  ; HL = target_sec
                ld      de, (WRBLK_CURSEC)  ; D-DISKREREAD (2026-11-26): no `or a` -- CF = 0 from the
                sbc     hl, de              ; one above (push / pop / ld keep it), 1 B
                                            ; HL = target_sec - WRBLK_CURSEC (>=0, monotonic)
                ld      a, h
                or      l
                ret     z                   ; delta==0 -> already positioned, no I/O: Cy=0 from
                                            ; `or l` -- SECTOR_BUF already holds the target sector
                                            ; from the previous call (D-DISKREREAD: was wpe_same's
                                            ; `or a / ret`, 3 B)
                ; delta >= 1: advance HL steps via wrblk_read_or_extend_sector
                ld      (WRBLK_CURSEC), bc  ; bc still holds target_sec
                ex      de, hl              ; DE = delta
wpe_adv:
                push    de                  ; wrblk_read_or_extend_sector clobbers BC/DE
                                            ; internally (wroe_mul's djnz counter) -- same
                                            ; save/restore rrnd_position uses around
                                            ; fat_read_file_sector for the identical reason
                call    wrblk_read_or_extend_sector
                pop     de
                ret     c
                dec     de
                ld      a, d
                or      e
                jr      nz, wpe_adv
                ret                         ; Cy=0 (wrblk_read_or_extend_sector cleared it)
wpe_fresh:
                call    fat_open            ; iterator -> FAT_FIRSTCLUS, clussec 0
                ld      (WRBLK_CURSEC), bc
                ld      a, 1
                ld      (WRBLK_CURVALID), a
                ; 🔴 D-WRBLKSEEK (2026-10-01): this walked from the head, READING every
                ; sector it passed -- a 32 KB file written in 256 B WRBLKs took 59x the
                ; CF-3300 (disk_probe_wrblk_alt.py --wseek). A file that already has a
                ; cluster now seeks by CLUSTERS from the FCB's running cluster
                ; (wrblk_seek, no data reads); an empty one keeps the head walk, which
                ; allocates its first cluster.
                ld      hl, (FAT_FIRSTCLUS)
                ld      a, l
                and     $FE
                or      h
                jr      z, wpe_head         ; cluster 0 / 1: empty
wpe_seek:
                call    wrblk_seek          ; BC = the wrblk_read_or_extend_sector steps left
                jr      wpe_walk
wpe_head:
                inc     bc                  ; BC = walk-loop count (>=1; sector 0 needs 1 step)
wpe_walk:
                push    bc                  ; wrblk_read_or_extend_sector clobbers BC
                                            ; internally (wroe_mul's djnz counter) -- same
                                            ; save/restore rrnd_position uses around
                                            ; fat_read_file_sector for the identical reason
                call    wrblk_read_or_extend_sector
                pop     bc
                ret     c
                dec     bc
                ld      a, b
                or      c
                jr      nz, wpe_walk
                ret
; hl_cur_isdata / hl_isdata -- NC iff HL (FAT_CURCLUS) is a data cluster, 2 .. $0FF7: one unsigned add for both
; bounds. Out: HL = cluster - 2 - $0FF6, DE = -$0FF6. Shared by wroe_incluster, wf_walk and frs_head (basic/
; fat-prim-body.inc, disk.rom only) -- 💰 D-FOREIGNBASIC step 1a (2026-12-04): 5 B.
hl_cur_isdata:
                ld      hl, (FAT_CURCLUS)
hl_isdata:
                dec     hl
                dec     hl
                ld      de, -$0FF6
                add     hl, de
                ret

; wrblk_read_or_extend_sector — like fat.asm's fat_read_file_sector, but when the
; chain runs out (cluster<2 empty-file case, or cluster>=$0FF8 end-of-chain) this
; ALLOCATES a new cluster and links it CONTIGUOUSLY instead of returning EOF. Does
; NOT modify fat_read_file_sector itself (kept byte-identical -- same non-goal
; precedent as M26): a parallel routine, reusing fat_advance/fat_next_cluster/
; fat_alloc_cluster/fat_write_fat_entry. Captures FAT_CURCLUS BEFORE this step's
; own advance/allocate (WRBLK_PREVCLUS) so a freshly allocated cluster links onto
; the TRUE last-good cluster, not a stale EOC/free value fat_advance may have just
; produced; also seeds FAT_FIRSTCLUS when the allocation is the file's very first
; cluster (empty file), so a LATER call in the same wrblk_body loop (re-fat_opens
; every record) walks the newly-grown chain correctly.
;   out: Cy = 0 ok (SECTOR_BUF holds the sector's current on-disk bytes -- not read,
;        D-COPYSLOW 2026-12-01, when the pass writes the whole sector: wroe_read);
;        Cy = 1 = disk full / I/O error
wrblk_read_or_extend_sector:
                ld      hl, (FAT_CURCLUS)
                ld      (WRBLK_PREVCLUS), hl
                ld      a, (FAT_CLUSSEC)
                ld      hl, FAT_SECPERCLUS
                cp      (hl)
                jr      c, wroe_incluster
                call    fat_advance         ; the next cluster (D-COPYSLOW step 3 S1: from the image)
wroe_incluster:
                call    hl_cur_isdata       ; NC iff a data cluster (2 .. $0FF7) -- wf_walk's test
                jr      nc, wroe_have_valid ; else free / empty (< 2) or the end, falling into
                                            ; wroe_need_extend (D-BLKIOPERCALL's room, 2026-12-02: 6 B)
wroe_need_extend:
                call    wroe_ext            ; HL = new cluster, claimed + linked in the image
                ret     c                   ; (disk/driver.asm; D-COPYSLOW step 3 S3: written back at
                                            ; the call's end, rrnd_finish); Cy=1 full / I/O
                ld      de, (WRBLK_PREVCLUS)
                ld      a, d
                or      e
                jr      nz, wroe_have_new
                ld      (FAT_FIRSTCLUS), hl ; file's very first cluster (was empty)
wroe_have_new:
                call    fat_open_at         ; FAT_CURCLUS := HL, FAT_CLUSSEC := 0 (💰 FB-ROOM (2026-12-03), 4 B)
wroe_have_valid:
                ; 💰 D-DISKCARVE (2026-11-07): this was a 47-byte PARALLEL COPY of the
                ; shared body's sector computation (basic/fat-prim-body.inc frs_sector:
                ; firstData + (cluster-2)*secPerClus + clussec, read into the sector
                ; buffer -- SECTOR_BUF and FAT_DBUF are one address in the disk build,
                ; and the two were byte-identical, scratchpad/diskcarve_dupspan.out).
                ; Sharing it frees 44 B in front of the $75A5 pin.
                ; D-LOADDIRECT: the shared body now takes its destination on the
                ; stack, so this enters at the TOP. The same work: the cluster is
                ; valid here and FAT_CLUSSEC < FAT_SECPERCLUS (fat_advance or the
                ; new cluster left it 0), so the body's own checks pass through.
                ; D-COPYSLOW (2026-12-01): the whole-sector write skips its pre-read --
                ; wroe_read (disk/runtime.asm) reads only when the pass leaves some of
                ; the sector's bytes unwritten.
                jp      wroe_read

; wrblk_mul_rr_rs — WRBLK_MULACC(32-bit LE, WBUF+500) := RR(24-bit, ix+33..35) *
; RS(16-bit, WRBLK_RS). Classic LSB-first shift-add multiply, 24 iterations: a
; 32-bit zero-extended copy of RS (WRBLK_MULOP, WBUF+504) WAS doubled each
; iteration and added into WRBLK_MULACC whenever the corresponding bit of a
; shifting 24-bit copy of RR (WRBLK_MULN, WBUF+508) was 1 -- RAM-only state, one
; byte operation at a time. Since carve 35 the same product is computed in
; registers (below); WRBLK_MULOP / WRBLK_MULN are no longer used. Host-unit-tested
; by tests/test_wrblk_fsize.py. Runs after
; fat_find's SECTOR_BUF scan and before fat_dir_update's own WBUF read/write, so
; WBUF's tail is safe transient scratch here (§ equates.inc note).
;   out: WRBLK_MULACC = the 32-bit product; trashes AF, BC, DE, HL
; (wrblk_mul_rr_rs itself and wrblk_off24 -- MOVED by D-DISKCARVE6 to the pads in front of
; $5006 and $4217: call-only, their bytes freed here for the hole in front of $75A5.)
; wmr_core -- DE:HL := RR (ix+33..35) x RS (WRBLK_RS), mod 2^32. 💰 D-DSKFMT carve 35
; (2026-11-10): in REGISTERS -- DE:HL the accumulator, BC = RS -- shift-and-add over
; RR's 24 bits, most significant first; the same result as the RAM-only version it
; replaces (tests/test_wrblk_fsize.py checks it). Trashes A, BC.
wmr_core:
                ld      bc, (WRBLK_RS)
                ld      hl, 0
                ld      d, h
                ld      e, l
                ld      a, (ix+35)
                call    wmr_byte
                ld      a, (ix+34)
                call    wmr_byte
                ld      a, (ix+33)          ; (falls into wmr_byte: its ret is ours)
; wmr_byte -- DE:HL := DE:HL x 256 + A x BC, A's bits most significant first. A
; sentinel 1 (rla after scf) counts the eight: A turns 0 when it has gone out.
wmr_byte:
                scf
                rla                         ; CF = bit 7; the sentinel into bit 0
wmr_bit:
                push    af
                add     hl, hl
                ex      de, hl
                adc     hl, hl
                ex      de, hl              ; DE:HL x 2
                pop     af
                jr      nc, wmr_next
                add     hl, bc
                jr      nc, wmr_next
                inc     de                  ; + BC
wmr_next:
                add     a, a                ; the next bit
                jr      nz, wmr_bit
                ret
; wrzer_body -- BDOS $28 WRZER (D-WRZER, 2026-11-09): WRRND, and the records an
; EXTENSION adds read zero. Measured on the CF-3300 (probes/disk/wrzer.asm,
; scratchpad/wrzer_stock3.out / wrzer_stock4.out): WRZER at RR past the end zero-fills
; every record from the old end of file (ceil(size / 128)) to RR - 1; WRRND leaves
; the disk's bytes there. So: the caller's record through wrrnd_body (it extends
; the file, by WRBLK); then the caller's DTA -- its record is on the disk now -- is
; zeroed and written to each gap record by WRBLK, which positions from the FCB's own
; state (rrnd_position re-finds the file through the DIRECTORY, which WRBLK only
; updates at close: the first cut failed there, A = 2); then RDBLK reads record RR
; back into the DTA, RR is put back and WRRND's success tail runs. R0 >= RR: plain
; wrrnd_body. A failure keeps WRBLK's A (1 full, 2 I/O); the DTA is restored either way.
;   in  DE = the kernel's FCB copy
wrzer_body:
                call    fcb_ix              ; D-DOSDRVBX (2026-12-02): IX = the FCB, its drive
                ld      l, (ix+16)
                ld      h, (ix+17)
                ld      a, (ix+18)
                ld      bc, 127
                add     hl, bc
                adc     a, b                ; B = 0
                add     hl, hl
                rla
                ld      l, h
                ld      h, a                ; HL = R0 = ceil(size / 128)
                ld      c, (ix+33)
                ld      b, (ix+34)          ; BC = RR (records < 65536)
                or      a
                sbc     hl, bc
                jp      nc, wrrnd_body      ; R0 >= RR: no gap (DE = the FCB copy still)
                add     hl, bc
                push    bc                  ; [RR]
                push    hl                  ; [RR][R0]
                call    wrrnd_body          ; the caller's record: extends the file
                pop     bc                  ; BC = R0
                or      a
                jp      nz, wz_out          ; its own error, A kept (jp: in front of $607B since 2026-12-03)
                ld      hl, (DOS_DTAPTR)
                ld      e, RECSIZE
wz_z:
                ld      (hl), a             ; A = 0
                inc     hl
                dec     e
                jr      nz, wz_z            ; the caller's DTA: 128 zeros
wz_lp:
                ld      (ix+33), c
                ld      (ix+34), b
                push    bc                  ; [RR][R]
                ld      hl, 1
                push    ix
                pop     de
                call    wrblk_body          ; record R := the zeroed DTA
                pop     bc                  ; [RR]
                or      a
                jr      nz, wz_done
                inc     bc
                pop     hl
                push    hl
                sbc     hl, bc              ; (Cy = 0 from the `or a`)
                jr      nz, wz_lp
wz_done:                                    ; A = 0, or WRBLK's failure
                pop     hl                  ; RR
                push    af
                push    hl                  ; [AF][RR]
                call      set_rr
                push    ix
                pop     de
                push    de                  ; the FCB copy (k47b2_body takes IX over)
                ld      hl, 1
                call    k47b2_body          ; the DTA <- record RR again (the caller's)
                pop     ix
                pop     hl
                call      set_rr          ; RR as the caller gave it
                pop     af                  ; (its flags: Z = success)
                jp      z, wrrnd_ok         ; CR := r0, A = 0, HL = 0
                jp      rrnd_finish
; (wz_out -- `pop hl / ret` -- is iw_fail's last two instructions now, in front of the $607B pin, 2026-12-03)


; fren_wild -- BDOS $17 FREN (D-FRENWILD, 2026-11-10). The FCB holds the OLD name /
; pattern at +1..11 and the NEW at +17..27. EVERY root entry matching the old pattern
; (name_cmp, with `?`; volume labels and directories skipped) is renamed: new[k] = the
; new pattern's byte, or the entry's own where that byte is `?` -- the CF-3300 turns
; "X?.TMP" -> "Z?.TMP" into X1 -> Z1, X2 -> Z2 (probes/disk/dosl/d5rendel.asm,
; scratchpad/dosl_d5_1.out). A built name that already exists is refused: A = $FF
; (the CF-3300 refuses Y.TMP -> Z1.TMP). Nothing matched: A = $FF; an I/O error: 2.
; ONE pass by entry index (fr_entry), so a renamed entry that still matches is not
; visited again. The built name lives in a 12-byte stack frame (fat_find overwrites
; FAT_DBUF; FAT_MBUF holds the FAT cache): at SP+4 inside the loop. Neither the DTA
; nor SFIRST / SNEXT's BDOS_SRCHIDX is touched. (The old body found the OLD name with
; fat_find -- an EXACT compare -- and copied the new pattern verbatim, `?` included.)
fren_wild:
                call    fcb_ix              ; IX = the FCB; D-DOSDRVBX (2026-12-02): its drive
                call    fat_mount
                jp      c, fren_miss
                ld      hl, 0
                ld      (FAT_DIRSEC), hl    ; no root sector held yet (fr_entry)
                ld      b, 8                ; the frame (12 B, SP+4 = the built name), [cnt], [idx][cnt]: 8 x 0
fw_z:                                       ; (D-DISKCARVE 2026-12-02, 3 B: B is fr_entry's `ld b,4` before any use)
                push    hl
                djnz    fw_z
                                            ; D-DISKREREAD (2026-11-26): no `pop hl / push hl` at the
                                            ; loop head -- HL = the idx on top on BOTH entries (0 here,
                                            ; fw_next's `pop / inc / push`), 2 B
fw_lp:
                call    fr_entry            ; HL = entry idx
                jr      c, fw_end
                ld      a, (hl)
                or      a
                jr      z, fw_end           ; the end mark
                cp      $E5
                jr      z, fw_next          ; deleted
                push    hl
                ld      de, 11
                add     hl, de
                ld      a, (hl)
                and     $18                 ; a volume label or a directory
                push    ix
                pop     de
                inc     de                  ; DE = the old pattern
                pop     hl
                jr      nz, fw_next
                push    hl
                call    name_cmp            ; (D-DISKREREAD: was name_cmp_wild, the same code)
                pop     de                  ; DE = the entry
                jr      nz, fw_next
                ld      hl, 4
                add     hl, sp
                ex      de, hl              ; DE = the frame, HL = the entry
                push    ix
                ld      b, 11
fw_q:
                ld      a, (ix+17)          ; the new pattern's byte ...
                cp      '?'
                jr      nz, fw_q1
                ld      a, (hl)             ; ... or, for `?`, the entry's own
fw_q1:
                ld      (de), a
                inc     hl
                inc     de
                inc     ix
                djnz    fw_q
                pop     ix
                ld      hl, 4
                add     hl, sp
                call    fat_find            ; Cy = 0: the built name exists
                jp      nc, fw_refuse       ; (disk/fat.asm, in front of fren_refuse)
                pop     hl
                push    hl
                call    fr_entry            ; the entry again (fat_find read others)
                jr      c, fw_io
                ex      de, hl
                ld      hl, 4
                add     hl, sp
                call    ldir_11
                ld      de, (FAT_DIRSEC)
                ld      hl, FAT_MBUF        ; D-WPFILE (a) S1
                call    write_sector
                jr      c, fw_io
                pop     hl
                pop     de
                inc     de                  ; one more renamed
                push    de
                push    hl
fw_next:
                pop     hl
                inc     hl
                push    hl
                jr      fw_lp
fw_end:
                pop     hl
                pop     de                  ; DE = how many renamed
                ld      a, d
                or      e                   ; Z: none
                jp      fw_done             ; (disk/runtime.asm, above the FDC window)
fw_io:
                ld      hl, 16
                add     hl, sp
                ld      sp, hl
                jp      fren_ioerr

; (fcb_setrec moved in front of the $4462 pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: room before $75A5)


; (wrblk_size_max / to_wrbytes / copy4 -- MOVED to the pad before $7F7C, disk/runtime.asm: D-COMLOAD.)
; hl_x128 / hl_x32 -- HL := HL x 128 / x 32 (16 bits, flags as `add hl,hl`'s): MOVED by
; D-DISKCARVE6 to the pad in front of $4462 (disk/driver.asm).
; set_rr -- the FCB copy's random record (IX+33..34) := HL. 💰 D-DSKFMT carves 25 / 26
; (2026-11-10): the shift chains stood seven times, the RR store eight.


; wrblk_shrink — HL_requested==0 and the target size (WRBLK_MULACC, already =
; RR*RS) is BEFORE the file's current end -- shrink to that size ([LANDED-A]/§6
; Q3 "DO THE SANE THING": stock corrupts the FAT here so a later FCLOSE fails;
; ours frees the tail chain + EOF-marks the new last cluster so FCLOSE keeps
; succeeding -- an INTENTIONAL, DOCUMENTED divergence from stock, not a
; regression). Sets BDOS_WRBYTES itself (the target size) -- does NOT go through
; wrblk_size_max, which would wrongly keep the OLD (larger) size.
;   out: Cy = 0 ok, Cy = 1 = I/O error
wrblk_shrink:
                ld      hl, WRBLK_MULACC
                call    to_wrbytes          ; BDOS_WRBYTES := target size; HL = WRBLK_MULACC + 4
                dec     hl                  ; D-DISKREREAD (2026-11-26): walked DOWN from where
                ld      a, (hl)             ; to_wrbytes left HL, no reload, 3 B
                dec     hl
                or      (hl)
                dec     hl
                or      (hl)
                dec     hl
                or      (hl)                ; Z iff target size == 0 (all 4 bytes)
                jr      z, wshrink_empty
                ; keep_sectors = ceil(target_size / 512) = (target_size + 511) >> 9
                ld      hl, (WRBLK_MULACC)
                ld      de, 511
                add     hl, de
                ld      a, (WRBLK_MULACC + 2)
                adc     a, 0                ; A:HL = target_size + 511 (24-bit-safe)
                ld      l, h
                ld      h, a                ; HL = (target_size+511) >> 8
                call    hl_shr1             ; HL = (target_size+511) >> 9 = keep_sectors
                ; keep_clusters = ceil(keep_sectors / SECPERCLUS), repeated subtraction
                ; (SECPERCLUS is a small BPB constant; keep_sectors is bounded to a
                ; floppy's few-thousand-sector range -- cheap either way)
                ld      a, (FAT_SECPERCLUS)
                ld      c, a
                ld      b, 0                ; BC = SECPERCLUS
                add     hl, bc              ; D-DISKCARVE (2026-12-02): through BC, not a DE copy -- div_hl_bc
                dec     hl                  ; reloads DE and F; HL = keep_sectors + SECPERCLUS - 1, 2 B
                call    div_hl_bc           ; DE = HL / BC
                ld      (WRBLK_KEEPCNT), de ; keep_clusters (>= 1, since target size > 0)
                ld      hl, (FAT_FIRSTCLUS)
wshrink_walk:
                ld      de, (WRBLK_KEEPCNT)
                dec     de
                ld      a, d
                or      e
                jr      z, wshrink_atlast   ; consumed keep_clusters-1 steps -> HL = last-to-keep
                ld      (WRBLK_KEEPCNT), de
                call    fat_next_cluster
                call    hl_cmp_eoc          ; D-DISKREREAD (2026-11-26): `add hl,de` restores HL and
                add     hl, de              ; carries iff HL < $0FF8 (the fdel loop's idiom), so no
                jr      c, wshrink_walk     ; push / pop and one `jr`, 3 B -- at EOC the chain is
                                            ; shorter than expected: stop defensively (falls through)
wshrink_atlast:
                ; HL = the cluster to KEEP as the file's new (and only surviving) tail.
                push    hl
                call    fat_next_cluster    ; HL := its CURRENT link (the old tail start)
                ld      (WRBLK_NEXTCLUS), hl
                pop     hl                  ; HL = the keep-cluster
                ld      de, EOC
                call    fat_write_fat_entry ; keep-cluster := EOC in every FAT copy
ws_next:                                    ; (the freeloop's tail too)
                ret     c                   ; I/O error, CF = 1 (D-DISKREREAD: was wshrink_ioerr)
                ld      hl, (WRBLK_NEXTCLUS)
                jr      wshrink_freeloop
wshrink_empty:
                ld      hl, (FAT_FIRSTCLUS) ; HL = old first cluster (the whole chain to free)
                ld      de, 0               ; D-DISKREREAD (2026-11-26): the zero through DE, no
                ld      (FAT_FIRSTCLUS), de ; push / pop of HL (the freeloop takes HL only), 1 B
                                            ; -- file becomes clusterless
wshrink_freeloop:
                ld      a, h
                or      l
                ret     z                   ; HL == 0 -> nothing to free, CF = 0 from `or l`
                call    hl_cmp_eoc          ; D-DISKREREAD (2026-11-26): `add hl,de` restores HL and
                add     hl, de              ; carries iff HL < $0FF8; the exits are `ret`s (the stack
                ret     nc                  ; is balanced at each), not two stubs, 9 B -- HL >= $0FF8
                                            ; (EOC) -> nothing more to free, CF = 0
                push    hl                  ; HL = cluster to free
                call    fat_next_cluster    ; HL := its current link
                ld      (WRBLK_NEXTCLUS), hl
                pop     hl                  ; HL = the cluster to free (restored)
                call    fwfe_zero ; mark it free ($000)
                jr      ws_next             ; D-DISKCARVE (2026-12-02): atlast's tail (`jr` keeps CF), 4 B

