; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; Random block read, the banner, the MKS$ / CVI / FIELD / DSKF hooks and the hook table.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== M31: k_47B2 faithful Random Block Read body (tier2-m31-rdblk-randrecord-
; spec.md §3.2) — relocated out of $47B2's cramped span (3b-relocation, the
; M24/M28/M29 idiom); reached only via the k_47B2 veneer's `jp`.
;
; Faithful $27: position to the FCB's random-record field (FCB+33..35), then
; transfer up to HL records of the FCB's record size (FCB+14..15, 0 -> 128),
; zero-padding a final partial record, and report the true delivered count;
; RR is advanced by the delivered count on return (unified contract for both
; boot loaders, at RR=0/RS=1/huge-HL, and any user-level $27 caller, §2/§3.2).
; Register discipline: entry DE = FCB ptr, HL = requested record count. Both
; are needed AFTER we start touching HL/DE for FCB-field reads below, so both
; are parked in dedicated cells immediately (RDBLK_REQ / the FCB ptr survives
; on the stack, popped back for the RR write-back + IY return at the end).
k47b2_body:
                call    fcb_drv             ; D-DOSDRVBX (2026-12-02): the FCB's drive (mnt_if may mount)
                push    de                  ; save entry FCB ptr (RR write-back + IY return)
                ; --- steps 2/3: RDBLK_REQ, record size <- FCB+14..15, 0 -> 128 --
                call    rdblk_rs            ; (driver.asm, shared with bdos_rdblk)
                ; --- step 4: RR start <- FCB+33..35 (24-bit) -> RDBLK_RRSTART -----
                pop     hl                  ; HL = entry FCB ptr (peek without losing it)
                push    hl
                ld      de, 33
                add     hl, de
                ld      de, RDBLK_RRSTART
                call    ldir3               ; RDBLK_RRSTART := FCB+33..35 (install_f365's tail)
                ; --- step 5: DTA <- (DOS_DTAPTR) -> RDBLK_DST + BDOS_DTA ----------
                ; (M19 lesson: the kernel's real SETDTA only ever touches
                ; DOS_DTAPTR, never our own mini-BDOS's BDOS_DTA cell -- do NOT
                ; trust BDOS_DTA itself here, see k_47B2's original M21b note.)
                call    dta_from_dos
                ld      (RDBLK_DST), hl
                ; --- steps 6+7: POSITION FROM THE FCB (D-RDBLKSEEK, 2026-10-01) ------
                ; 🔴 This was: re-mount (the boot sector), re-find (the root directory)
                ; and fat_open on EVERY call, then skip RR records by FETCHING every
                ; byte before them. A 32 KB file read in 256 B RDBLKs took 2150.91
                ; emulated s against the CF-3300's 14.65 (147x,
                ; disk_probe_wrblk_alt.py --seek). The CF-3300 keeps a running
                ; cluster in the FCB (published layout, read as data after FOPEN /
                ; block 0 / block 5): +26 first cluster, +28 the last cluster
                ; accessed, +30 its index in the chain. So does this now:
                ;   size from +16..19, first cluster from +26 (both filled by FOPEN,
                ;   so two FCBs stay two files -- D-RDBLKMULTI's guarantee, without
                ;   its per-call name lookup), start offset O = RR x RS, target
                ;   cluster index ci = O / (512 x spc); walk the chain from +28/+30
                ;   when that is at or before ci (else from +26), write ci's cluster
                ;   back to +28/+30, prime the iterator at O's sector.
                ; Geometry is mounted only when it has never been read.
                ld      hl, 0
                ld      (RDBLK_DONE), hl    ; no records delivered yet (also the count
                                            ; the EOF exits below write back)
                pop     ix
                push    ix                  ; IX = the FCB (k47b2_seek's input)
                call    k47b2_seek          ; Cy = 1 -> nothing to deliver
                jr      c, k47b2_eof
k47b2_pos_done:
                ; --- step 8: transfer loop (zero-pad variant of rdb_recloop_body) --
                ; "Partial record" (>=1 byte already copied this record) is recovered
                ; by comparing RDBLK_CNT (bytes still owed) against RDBLK_RECSIZE (the
                ; full record size): CNT < RECSIZE iff at least one byte already
                ; landed -- no extra flag cell needed (RDBLK_RRSTART's 3 bytes are the
                ; spec's whole free-tail budget, §3.1).
k47b2_xfer_rec:                             ; D-DISKREREAD (2026-11-26): no `or a` -- CF = 0 on both
                ld      hl, (RDBLK_DONE)    ; entries (the fall-through after `jr c, k47b2_eof`;
                ld      de, (RDBLK_REQ)     ; recdone, reached only by `jr z` after `or l`), 1 B
                sbc     hl, de
                jr      z, k47b2_ok         ; delivered every requested record -> A=0
                ld      hl, (RDBLK_RECSIZE)
                ld      (RDBLK_CNT), hl     ; bytes still to copy for this record
k47b2_xfer_byteloop:
                ld      hl, (RDBLK_CNT)
                ld      a, h
                or      l
                jr      z, k47b2_xfer_recdone       ; whole record copied -> next record
                call    k47b2_run           ; D-COMLOAD: Cy = 0 -- a run of buffered bytes went in
                jr      nc, k47b2_xfer_byteloop     ; (every counter moved); Cy = 1 -- one byte, below
                call    k47b2_nextbyte      ; A = next byte / Cy=1 EOF-or-chain-end
                jr      c, k47b2_xfer_eofcheck
                call    dta_put_cnt
                                            ; (scratchpad/p1dta_run.out)
                jr      k47b2_xfer_byteloop
k47b2_xfer_eofcheck:
                ; EOF (or chain-end, treated the same). Partial record (RDBLK_CNT <
                ; RDBLK_RECSIZE, i.e. a byte already copied this record) -> zero-pad
                ; the remainder and COUNT it as any record; clean boundary (CNT == RECSIZE, no bytes
                ; copied) -> EOF without counting this record.
                ld      hl, (RDBLK_CNT)
                ld      de, (RDBLK_RECSIZE)
                or      a
                sbc     hl, de
                jr      z, k47b2_eof        ; clean boundary -> EOF, uncounted
k47b2_xfer_padloop:
                ld      hl, (RDBLK_CNT)
                ld      a, h
                or      l
                ; 🔴 D-RDBLKPART (2026-11-22): the padded record counts as an ordinary
                ; one -- back to k47b2_xfer_rec, which answers A 0 when it was the last
                ; asked for and A 1 when the next one meets the clean end. It went
                ; straight to k47b2_eof (A 1 always); the VG-8020 + NMS 1200 and the
                ; CF-3300 answer A 1 only when HL comes back SHORT (docs/bdos/BLOCKS.md
                ; R-BK-RDBLK, R-BK-ROUND2, R-BK-FOPENRS; XK4 9: 3 asked over 50 bytes, HL 1, A 1).
                jr      z, k47b2_xfer_recdone
                xor     a
                call    dta_put_cnt
                jr      k47b2_xfer_padloop
k47b2_xfer_recdone:
                ld      hl, (RDBLK_DONE)
                inc     hl
                ld      (RDBLK_DONE), hl
                jr      k47b2_xfer_rec
                ; --- step 9 (8a): one exit, both A values fall through here --------
k47b2_ok:
                xor     a                   ; A = $00 all requested records delivered
                jr      k47b2_return
k47b2_eof:
                ld      a, 1                ; A = $01 EOF-first
k47b2_return:
                ld      e, a                ; E = the 0/1 result, parked here (A itself is
                                            ; clobbered by the 24-bit add below; DE is
                                            ; otherwise dead at this exit) -- restored to
                                            ; A as the very last step before ret.
                ; RR := entry-RR + HL(delivered), write back to FCB+33..35 (24-bit;
                ; carry into the high byte via ADC). At/past EOF, HL=0 -> RR unchanged
                ; (§3.2 step 9). Entry FCB ptr is still on the stack (untouched since
                ; the routine's initial `push de`) -- pop it into IY now: this both
                ; satisfies the IY-return contract AND gives indexed (iy+33/+34/+35)
                ; addressing for the write-back, so the FCB ptr need not be re-derived.
                pop     iy                  ; IY = entry FCB ptr (§5.4/§8.50 IY contract)
                ld      hl, (RDBLK_DONE)    ; HL = records actually delivered
                ld      a, (RDBLK_RRSTART)
                add     a, l
                ld      (iy+33), a
                ld      a, (RDBLK_RRSTART + 1)
                adc     a, h
                ld      (iy+34), a
                ld      a, (RDBLK_RRSTART + 2)
                adc     a, 0
                ld      (iy+35), a
                ; HL = BC = records delivered (the $47B2-boundary count, §1-Q3); HL
                ; itself is already RDBLK_DONE (untouched above -- only A was used for
                ; the 24-bit add), so just copy it to BC.
                ld      b, h
                ld      c, l
                ld      ix, (DPBLIST)       ; IX = the drive-A DPB (§8.50; D-CLAIM473: as published at $F355)
                call     clr_f306   ; M20 dispatcher-flag rule
                ld      a, e                ; A = the 0/1 EOF result (restored)
                ret

; k47b2_nextbyte — shared byte-fetch-or-EOF helper (used by BOTH the step-7
; positioning loop and the step-8 transfer loop; folding the BDOS_BYTESLEFT==0
; test + rdblk_getbyte call into one place keeps k47b2_body's two structurally
; identical byte loops small).
;   out: Cy=0, A=the next file byte (BDOS_BYTESLEFT>0; rdblk_getbyte's normal
;        path -- advances BDOS_BYTESLEFT + the sector buffer)
;        Cy=1  BDOS_BYTESLEFT==0 (clean EOF) OR rdblk_getbyte's own chain-end
;        (defensive; caller treats both alike, §3.2 step 7/8)
k47b2_nextbyte:
                ld      hl, BDOS_BYTESLEFT
                ld      a, (hl)
                inc     hl
                or      (hl)
                inc     hl
                or      (hl)
                inc     hl
                or      (hl)
                jp      nz, rdblk_getbyte      ; BDOS_BYTESLEFT != 0 -> fetch for real
                scf                                 ; BDOS_BYTESLEFT == 0 -> Cy=1, clean EOF
                ret
; (k47b2_nextbyte_get -- a `jp rdblk_getbyte` veneer -- retired by D-DSKFMT carve 32: its callers jump there)
                                            ; either way its own `ret` is our `ret` too

; k47b2_run -- D-COMLOAD (2026-12-02): the transfer loop's RUN COPY. MSX-DOS's COMMAND.COM loads a
; .COM with ONE $27 at RS = 1 (count = the size, DTA $0100), and the byte path above spent ~750 T a
; byte -- xfer_rec's record compare and CNT reload, nextbyte's 4-byte test, rdblk_getbyte's 4-byte
; decrement, dta_put_cnt -- ~110 ms of CPU a sector, so every next sector's slot was missed and
; waited a revolution: a 53376 B .COM took 19.26 s against the CF-3300's 7.75 (scratchpad/
; AE_comload.out). This copies n = min(255, BDOS_BYTESLEFT, the bytes still in SECTOR_BUF, the
; bytes owed) in one LDIR -- owed being this record's RDBLK_CNT, or at RS = 1 the records still
; asked for (REQ - DONE), each one byte -- and moves every counter the byte path moves: BYTESLEFT
; (bl_sub_a), CNT and DONE (at RS = 1: DONE += n - 1 and CNT := 0, so k47b2_xfer_recdone counts
; the last), RDBLK_BUFPOS and RDBLK_DST. n = 0 -- the buffer used up (the refill is the byte
; path's: rdblk_getbyte reads the next sector and hands its first byte), BYTESLEFT = 0 (the EOF
; and zero-pad tail), or the DTA in the last 256 bytes of a 16 KB page, so that no run crosses
; from one page into another -- leaves everything to the byte path. A page-1 DTA goes through
; P1_BLIT (dta_put's rule, D-P1DOS); any other is a plain LDIR (dta_put's `ld (hl),a`).
;   in  (the byte loop, RDBLK_CNT <> 0)   out  Cy = 0 a run went in / Cy = 1 nothing moved
;   Trashes A, BC, DE, HL.
k47b2_run:
                ld      a, (RDBLK_DST + 1)
                or      $C0
                add     a, 1
                ret     c                   ; the DTA in a page's last 256 bytes: the byte path
                ld      b, $FF              ; B = n, at most 255
                call    kr_avail            ; n <= BYTESLEFT, n <= 512 - RDBLK_BUFPOS
                ld      hl, (RDBLK_RECSIZE)
                dec     hl
                ld      a, h
                or      l                   ; Z: RS = 1; Cy = 0
                ld      hl, (RDBLK_CNT)     ; RS > 1: this record's bytes owed
                jr      nz, kr_rec
                ld      hl, (RDBLK_REQ)     ; RS = 1: the records still asked for (CNT is 1)
                ld      de, (RDBLK_DONE)
                sbc     hl, de
kr_rec:
                call    kr_clip
                ld      a, b
                cp      1
                ret     c                   ; n = 0: the byte path
                call    bl_sub_a            ; BYTESLEFT -= n; BC = n, Cy = 0
                ld      hl, (RDBLK_CNT)
                sbc     hl, bc
                jr      nc, kr_cnt          ; within the record: CNT -= n
                ld      hl, (RDBLK_DONE)    ; RS = 1, n > 1: DONE += n - 1,
                add     hl, bc
                dec     hl
                ld      (RDBLK_DONE), hl
                ld      h, b                ; CNT := 0 (B = 0) -- xfer_recdone counts the n-th
                ld      l, b
kr_cnt:
                ld      (RDBLK_CNT), hl
                ld      hl, (RDBLK_BUFPOS)
                push    hl
                add     hl, bc
                ld      (RDBLK_BUFPOS), hl
                pop     hl
                call    hl_plus_dbuf        ; HL = the run's first byte; Cy = 0
                jp      kr_copy             ; (in the pad before $4E4B)


; setrnd_body — BDOS $24 SETRND ($50C8's body; $F37D's through bb_setrnd). 🔴 D-BDOSFCB
; residual (2), ruled by Joost 2026-11-10 ("Match the references"): MEASURED on three
; disk systems -- the CF-3300, the VG-8020 + NMS 1200 and the NMS 8250 (MSX2) -- through
; $F37D and, on the CF-3300, through MSX-DOS's $0005 too (scratchpad/setrnd_probe.py,
; setrnd_dos_probe.py): RR := 1 + (RS >> 1) x 65536 -- r0 = 1, r1 = 0, r2..r3 = RS / 2 (for
; RS < 256; for a larger RS only the low byte counts and r3 = 0: D-SETRNDRS, below) --
; whatever EX (+12), CR (+32), +13, +24 or the previous RR, and after any sequential
; reads. It does NOT compute the current record. This body used to (the CP/M rule, cr
; + ex x 128 + s2 x 4096, reading +14 -- MSX-DOS's RS -- as CP/M's S2): an
; "intentional, documented divergence" (M32 §4), now retired by that ruling.
; Entry DE = the FCB (the kernel's copy). Exit A = L = $25, H = 0 (the CF-3300's, through
; MSX-DOS: the dispatcher's value passed through), $F306 cleared (M20 rule).
setrnd_body:
                push    de
                pop     ix
                ; 🔴 D-SETRNDRS (2026-11-17): r2 = RS's LOW BYTE / 2, r3 = 0 -- not the 16-bit RS / 2.
                ; The rule above was measured with RS = 128 and 1 only, where the two coincide;
                ; RS = $0181 / $0200 / $0400 / $1234 / $FFFF on the CF-3300 give r2 = $40 / 0 / 0 /
                ; $1A / $7F and r3 = 0 every time (scratchpad/setrnd_rs_probe.py, F7_rs2.out;
                ; found by bdosf37d-acceptance: RS = $0400 left r3 = 2 here). 4 B shorter.
                ld      a, (ix+14)
                srl     a                   ; A = RS's low byte / 2
                ld      (ix+35), a          ; r2
                ld      hl, 1
                call    set_rr              ; r0 = 1, r1 = 0
                call    clr_f306            ; M20 dispatcher-flag rule (A = 0)
                                            ; (+36 is LEFT -- D-SETRNDR36 2026-12-02: both references through
                                            ; $F37D, and the CF-3300 through $0005 too, AE_setrnd_dos.out; 3 B)
                ld      h, a                ; H = $00
                ld      a, $25              ; A = L = $25 (MSX-DOS's, measured)
                ld      l, a
                ret
; bb_setrnd -- SETRND from $F37D: the same RR; A = L = $12 there, on all three references
; (scratchpad/setrnd_run*.out).
bb_setrnd:
                call    setrnd_body
                ld      a, (ix+14)
                rrca
                and     $80
                ld      h, a                ; H = RS's low bit, at bit 7 (RS 1: HL = $8012,
                ld      a, $12              ; scratchpad/setrnd_run2.out)
                ld      l, a
                ret

; (fat_have_free_cluster -- M34 (tier2-m34-wrseq-diskfull-spec.md §3.2): the scan-only, non-committing
; sibling of fat_alloc_cluster, "is there a $000 cluster anywhere?" -- MOVED into basic/fat-prim-body.inc by
; D-COPYSLOW step 3 S1 (2026-12-01), where it falls into the allocator's image scan (fat_free_from); its
; sector-cached loop here (fac_cached_entry, FAT_WRTMP / WRTMP2) is gone.)

; wrrnd_extend — M36 (tier2-m35-m36-tierc-fixes-spec.md §M36): WRRND ($22)
; past-EOF file-size extension. Called by wrrnd_body (below, in the kernel.asm
; tail) right after the record's write_sector succeeds, BEFORE the CR side
; effect -- growing the file's recorded size when a random-record write lands
; past the previous end-of-file, exactly like stock. PLACEMENT: this
; position-free corridor (0 canonical entries, no FDC window, ample slack),
; not wrrnd_body's own tail (already tight against the $7F80 FDC-window
; guard) -- same relocation idiom as wrseq_writeback/setrnd_body above.
;
; in:  IX = kernel FCB-copy pointer ($DA40); ix+16..19 = current size (LE),
;      ix+33 = r0 (the record just written, 0..255), ix+1 = 11-byte 8.3 name.
; out: ix+16..19 updated in place if the write extended the file; the on-disk
;      directory entry is patched to match (see step 2). Cy=1 = I/O error
;      finding/writing the directory entry (caller must treat as wrrnd_ioerr);
;      Cy=0 otherwise (including the "no extension needed" no-op path).
; Trashes AF/BC/DE/HL; IX preserved (fat_mount/fat_find/write_sector touch no IX).
;
; Step 1: newsize = max(oldsize, (r0+1)*RECSIZE). (r0+1) is computed as a
; 16-bit value BEFORE the x128 shift (r0 <= 255 -> r0+1 <= 256, safe in HL);
; the product is <= 32768 ($8000), so it always fits 16 bits and its own
; (would-be) +18/+19 word is 0 -- no separate high-word compute needed. If
; the CURRENT size's own high word (ix+18/19) is nonzero, oldsize is already
; >= 65536 > any possible newsize, so old wins outright (skip). Otherwise a
; plain 16-bit unsigned compare of newsize against oldsize's low word decides
; it: newsize <= oldsize skips the whole extension (this is what keeps every
; happy-path within-file WRRND, including BDOSX3 rec18-20, byte-unchanged).
wrrnd_extend:
                ld      a, (ix+18)
                or      (ix+19)
                ret     nz                  ; oldsize >= 65536 -- old wins, no extension
                ; D-DISKREREAD (2026-11-26): A = 0 from here. The +18/+19 stores wrote the zeros the
                ; `ret nz` just proved are there; old - new answers both "no extension" cases with
                ; one `ret nc`; and the new size is stored from DE. 16 B (the sole caller, the WRRND
                ; tail, tests only `jr c` and reloads A)
                ld      l, (ix+33)          ; L = r0
                ld      h, a
                inc     hl                  ; HL = r0+1 (<= 256, safe before the x128 shift)
                call    hl_x128            ; HL = (r0+1)*RECSIZE = newsize (<= 32768)
                jp      dwr_szcmp           ; D-P1NONEXP's room (2026-12-03): dout_write's own size := max(size,
                                            ; HL), then `xor a / ret` -- A = 0, Cy = 0 on both exits now (it kept A
                                            ; on the no-extension one; the caller tests only Cy and reloads A)
                ; 🔴 D-RNDLIVE (2026-11-10): the directory entry is NOT written here any
                ; more. The CF-3300 leaves it alone until FCLOSE -- FSIZE of an open file it
                ; grew by random writes answers the entry's OLD size (0 in
                ; probes/disk/dosl/d6rand.asm, scratchpad/dosl_d6_3.out) -- and FCLOSE
                ; writes the size from the FCB (the same rung reads 2048 back after a
                ; close and re-open). M36's persist step wrote it at once.


; --- the disk ROM's banner line (docs/disk-rom-layout.md) -------------------
; Own text, own code: nothing here is derived from any reference ROM. The only
; external facts are documented BIOS/cartridge interface points already used
; throughout this file -- CHPUT ($00A2) and the disk-ROM entry table, MSX2
; Technical Handbook (see disk/PROVENANCE.md). The placement rule this block
; relies on is our own: docs/disk-rom-layout.md.
; 🧭 2026-09-01 (Joost's call). The CF-3300 prints `Disk BASIC version 1.0` from
; its disk ROM, under the main banner; zerobas printed nothing -- `disk/` held no
; text at all but the "AB" signature. NO VERSION NUMBER: the main banner already
; carries `version 0.1`, and a second one would have to be kept in step with it
; for no benefit.
; 🔴 SITED HERE, IN THE PAD BELOW, AND THAT IS THE WHOLE POINT. The disk ROM is a
; PINNED-ADDRESS layout and its appendable tail is 2 B: three attempts to add
; this inline in `init` drove a `ds $XXXX - $` count NEGATIVE and ran pasmo past
; 64 KB. Code placed immediately BEFORE a pad shrinks that pad by exactly what it
; adds and moves no pinned address at all. `make diskmap` prints where the pads
; are; this one is the largest.
; 🟢 CHPUT direct: during the boot scan page 0 is still the main ROM, so this
; needs none of conout_emit_e's page-0 swap. Every register is preserved because
; `init` falls THROUGH into boot_disk.
disk_show_banner:
                push    af
                push    bc
                push    de
                push    hl
                ld      hl, disk_banner
                call    hke_pr              ; D-DISKREREAD (2026-11-26): the print loop IS hke_pr's
                                            ; (CHPUT, 0-terminated; the pops below restore every
                                            ; register and the flags), 9 B
                jp      wfk_pops            ; pop hl / de / bc / af, ret (D-P1NONEXP's room)
disk_banner:
                db      "ZB Disk BASIC 1.0"  ; Joost 2026-12-03 (D-FOREIGNBASIC slice A); both hosts print it
disk_crlf:      db      13,10,0             ; (also the hand-over's CR LF, hrunc_tail)

; --- (hk_present, D-MKHOOK's spike -- `scf / ret`, "a disk ROM is present" -- is
; GONE: every conversion hook got its own body, and DSKI$ / DSKO$, its last two
; users, run hk_dsk below since D-DSKLOCAL, 2026-10-15.)

; (hk_dsk -- DSKI$ / DSKO$'s handler -- moved in front of the pinned $53A7 entry
; when D-DISKREST slice 3 gave it the parse: this region had no room for it.)

; --- hk_mkfloat: MKS$/MKD$'s conversion, RUNNING IN THE DISK ROM -------------
; D-DISKABI, docs/spec-basic-nodisk.md §13. The FIRST disk-verb body actually to
; live here rather than merely being gated from here -- which is what Joost asked
; for ("the implementation ... should probably be in the disk rom").
;
; It is possible because this is a PAGE-1 ROM: while we are mapped at
; $4000-$7FFF, page 0 still holds slot 0, so main's LOW REGION is callable by
; absolute address. Those addresses arrive through disk/basic-resident-abi.inc,
; GENERATED per build from build/basic-reloc.sym, so a low-region shift cannot
; leave this routine calling stale ones (`make diskrom-abi-check`).
;
; ⚠️ EVERYTHING CROSSES IN RAM, NOT IN REGISTERS. CALSLT is documented to affect
; most of them, so the width arrives in STRSCR, the value in FAC/FACTYP, and the
; result goes back into STRSCR -- all work-area cells, all mapped throughout.
;   in   STRSCR = the width (4 or 8); FAC/FACTYP = the evaluated argument
;   out  STRSCR+1.. = the packed bytes; CF set (handled)
hk_mkfloat:
                ; 🔁 THE WIDEN IS HERE SINCE D-DISKREST slice 2 (2026-10-20). It
                ; used to run main-side because `widen_rhs_operand` reads the live
                ; RHS, which for an INTEGER argument is DE, and CALSLT does not
                ; preserve DE. But main stores DE at STRSCR+1 unconditionally
                ; (D-MKINT), so the int value crosses in RAM: reload it, dispatch
                ; on FACTYP as widen_rhs_operand does (which we cannot call -- its
                ; factyp_is2 is page 1), and widen into ARGA with the low-region
                ; bodies. For a float argument DE is junk and widen_fac_to ignores
                ; it, as before.
                ld      de, (STRSCR+1)
                ld      hl, ARGA
                ld      a, (FACTYP)
                cp      2
                jr      nz, hkm_wfac
                call    widen_int_to
                jr      hkm_wide
hkm_wfac:
                call    widen_fac_to
hkm_wide:
                ld      a, (STRSCR)
                cp      4
                jr      nz, hkm_dbl
                call    round_single_and_pack   ; 6-digit half-up round -> single
                jr      hkm_copy
hkm_dbl:
                call    round_and_finalize      ; exact widen -> double
hkm_copy:
                ld      a, (STRSCR)
                ld      c, a
                ld      b, 0
                ld      hl, FAC
                ld      de, STRSCR + 1
                jp      hkcv_ldir           ; ldir / scf / ret (hkcv_float's tail; slice B's room, 1 B)

; --- hk_field: FIELD's body, RUNNING IN THE DISK ROM -----------------------
; docs/spec-basic-nodisk.md §9 for the hook; disk/docs/spec-diskcode-eviction.md
; §7.3-§7.5 for the slice. D-FIELDMOVE, the last member of the channel trio.
;
; 🎯 THIS IS THE THINNEST HANDLER IN THE ROM AND THAT IS THE FINDING, NOT A
; DEFECT. FIELD is a parse, a channel classify and a write into each variable's
; own descriptor (main's FLD_TAB until D-FLDDESC, 2026-10-17);
; none of it is disk work, so what moves is the DECISION to run rather than any
; body. It is here because the alternative -- main gating on H_FIELD and then
; doing the job anyway -- discards the answer of any ROM that claims the cell.
;
; 🔑 THE LOOP IS THE REASON THE ITEM BUNDLE RETURNS A CARRY. main's field_item
; parses ONE `w AS v$`, checks the ERR 50 bound, stores it and reports whether a
; comma followed; the crossings therefore scale with the ITEM COUNT (1 + N),
; unlike LSET/RSET's fixed three. A four-field FIELD is five crossings.
;
;   in   FN_RESUME = the statement cursor, just past the FIELD token
;   out  the statement is DONE; FN_RESUME = the resume cursor
;        CF = 1 (claimed), which is what chan_gate tests
;
; ⚠️ NO FIELD LAYOUT IS KNOWN HERE -- FLD_TAB's was main's, and since D-FLDDESC
; the layout is the variable descriptor's, which is main's too -- so nothing
; needs hand-mirroring in this ROM, the hazard disk/equates.inc's FSECTOR_BUF
; mirror actually caused (D-LRSETMOVE).
; (hk_field's code moved in front of the pinned $53A7 entry when D-DISKREST
; slice 4 gave it FIELD's prologue: this region had no room for it.)

; (hk_lrset -- LSET / RSET's handler -- moved to the hole in front of the pinned
; $53A7 entry when D-DISKREST slice 1 made it parse: ~60 B more than this region had.)



; --- hk_dskf: DSKF's body, RUNNING IN THE DISK ROM --------------------------
; docs/spec-basic-nodisk.md §9 for the hook, and D-DSKFDRV
; (scratchpad/kwt3_dskfchk.py) for the bound below. D-DSKFMOVE, Joost 2026-09-17:
; *"any keyword implemented by the disk rom should go via the hook to the disk
; rom"*.
;
;   in   DAC+2        = the drive, VALTYP 2 -- MS-BASIC's convention on any BASIC (D-FOREIGNBASIC step 2,
;                       2026-12-03; until then FAC, staged by zerobas's chan_gate)
;   out  DAC+2        = the free cluster count, DAC+0..1 = 0, VALTYP 2, back into BASIC's evaluator (hk_fn_exit);
;                       or ERROR (hk_err_exit): 62 `Bad drive name` for a byte past the last drive, 5 `Illegal
;                       function call` for a value that is not a byte (D-DSKFRANGE)
;
; 📏 THE BOUND IS MEASURED, NOT JUDGED, and it moved here with the code it
; guards: on the CF-3300 drives 0, 1 and 2 are ACCEPTED (0 and 1 answer 707; 2
; prompts for the phantom B:) while 3, 4, 8 and 9 all answer `Bad drive name` --
; four points above the line and two below it. So the rule is `drive <= 2`.
; 🔴 THE CHECK WAS MISSING ENTIRELY RATHER THAN TOO WIDE when D-DSKFDRV added
; it: this tree answered the same 707 for 0, 1 AND 9, so nothing was validating
; the argument at all. ⚠️ WHAT DRIVE 2 *DOES* IS STILL UNMEASURED -- on the
; reference it prompts and WAITS, and a row that prompts eats its successors, so
; the probe excludes it and this only places the REFUSAL boundary.
;
; 🎯 THE COUNT ITSELF IS A CALL-BACK, and that is the honest shape today: main's
; `fat_count_free` is a 13 B stub that dispatches DISKOP_SEL_FAT_COUNT_FREE to
; the SUB ROM's fatprim tenant, so the walk is neither here nor in main. Moving
; the walk itself is part of the 2394 B question (TODO), not of this verb.
hk_dskf:
                ; 🏗️ D-FOREIGNBASIC step 2 (2026-12-03): MS-BASIC's convention, on any BASIC -- the drive comes
                ; EVALUATED in DAC+2 (VALTYP 2; measured on the VG-8020: scratchpad/AE_fbhook1.out), the count goes
                ; back there, errors through ERROR. (D-DSKFSLOW's deferred-error skip moved to zerobas's caller:
                ; FPERR is zerobas's own cell.)
                ei                          ; D-HOOKDI: the hook arrives DI (CALSLT);
                                            ; the FAT walk below reads sectors
                ld      de, (FAC + 2)       ; DAC+2: the drive
                ; 🔴 D-DSKFRANGE (2026-09-29): A BYTE FIRST, THEN A DRIVE. On the
                ; CF-3300 `DSKF(-1)` / `DSKF(256)` are 5 and `DSKF(9)` is 62
                ; (scratchpad/t6enum_b3.out); this read 62 for all three.
                ld      a, d
                or      a
                ld      a, 5                ; (flags kept) not a byte -> 5
                jr      nz, hk_err_exit
                ld      a, e
                cp      3                   ; 0..2 accepted, 3+ refused
                ld      a, 62               ; (flags kept) no such drive -> 62
                jr      nc, hk_err_exit
                ld      a, e                ; D-DSKIB: the drive DSKF named -- fat_mount's
                ld      (DK_FCB_DRV), a     ; drv_select prompts for B: (2) or back to A:
                call    fat_count_free      ; DE = free clusters (D-DSKFLOCAL)
                ld      (FAC + 2), de       ; the answer: an integer in DAC+2 -- all BASIC reads for VALTYP 2
                ld      a, 2
                ld      (FACTYP), a         ; VALTYP 2
                jp      hk_fn_exit
; hk_err_exit -- D-FOREIGNBASIC step 2: an error from a hook handler under any BASIC, A = the code: E := it and
; CALBAS ($0159) into ERROR ($406F, MS-BASIC's published entry; zerobas's since step 1b). ERROR resets the stack, so
; the frames above are let go. Measured: scratchpad/AE_fbkill_err.out, AE_fbkill_err_zb.out.
hk_err_exit:
                ld      e, a
                ld      ix, $406F
                jp      $0159               ; CALBAS

; --- hk_cv: CVI/CVS/CVD's conversion, RUNNING IN THE DISK ROM ---------------
; docs/spec-basic-nodisk.md §9 (D-MKHOOK) is where these three are established as
; the DISK ROM's verbs rather than ours -- the same section basic/expr.asm's gate
; cites -- and §13 is the ABI hk_mkfloat above follows. The conversion itself is
; measured, not derived: MKS$/MKD$ emit exactly what the variable store holds
; (docs/spec-basic-faczero.md §0, byte-identical on all three machines), so the
; packed bytes ARE the value and the inverse is a copy, not an algorithm.
; D-CVMOVE (Joost, 2026-09-17: *"any keyword implemented by the disk rom should
; go via the hook to the disk rom"*). The inverse of hk_mkfloat above, and it
; lands here for a COMPATIBILITY reason rather than a byte one: until now these
; three hooks were a PRESENCE TEST ONLY -- main did the whole conversion after
; the call returned, so a foreign disk ROM that claimed H_CVI and computed the
; answer had it overwritten on the way out.
;
; ⚠️ EVERYTHING CROSSES IN RAM, NOT IN REGISTERS -- the same ABI hk_mkfloat
; states, for the same reason (CALSLT is documented to affect most of them).
;   in   FACTYP = the width, 2 / 4 / 8 -- the width IS the FACTYP code, so one
;                 cell carries the argument in and the answer's type out
;        STRPTR = the evaluator's DESCRIPTOR pointer, length-checked main-side
;                 (the D-CVITM check stays there: it must fire BEFORE the
;                 descriptor becomes a body pointer)
;   out  width 2:   FAC = the two bytes, FACTYP = 2
;        width 4/8: FAC = the packed value, FACTYP unchanged (= the width)
;        CF set (handled) in both arms
; 🔴 NOTHING CROSSES THROUGH STRSCR, AND THE FIRST CUT OF THIS ROUTINE DID.
; STRSCR is where MKI$/MKS$/MKD$ STAGE THEIR RESULT, so `CVI(MKI$(258))` hands
; this routine a string whose body IS STRSCR+1 -- and marshalling a pointer
; there wrote over the very value being converted. 12 of 32 rows DIFF; the ones
; that stayed green were the arguments that are not staged strings. A ROUND TRIP
; IS WHERE A SHARED SCRATCH BUFFER ALIASES ITSELF.
; 🎯 So the deref happens HERE instead: `pu_deref_body` is in main's LOW REGION
; ($28C1), which stays mapped while this ROM is, so the body can reach it by
; absolute address and nothing has to cross that was not already across.
hk_cv:
                ld      a,(FACTYP)          ; the width
                ld      c,a
                ld      b,0                 ; BC = the byte count for the ldir
                ld      hl,(STRPTR)         ; the descriptor...
                call    pu_deref_body       ; ...and its body (low region: $28C1)
                ld      a,c                 ; ⚠️ RELOAD: the call clobbers A
                cp      2
                jp      nz,hkcv_float       ; (moved out of jr reach: carve step 4)
                ld      e,(hl)              ; low byte
                inc     hl
                ld      d,(hl)              ; high byte -- DE = the int (LE)
                ld      (FAC),de
                ld      a,2                 ; CVI returns an int; a float nested in
                ld      (FACTYP),a          ; the string arg must not stick
                scf
                ret
; (hkcv_float -- MOVED by D-DISKCARVE6 step 4 to the pad in front of $50A9.)

; --- ; --- install_basic_hooks: claim every BASIC-extension hook this ROM answers --
; Table-driven so init.asm costs ONE call: the pad before its $41EF pin is 31 B
; and seven inline installs need 45. docs/spec-basic-nodisk.md §9.
; Clobbers A, BC, DE, HL.
; --- hk_errp: print the disk error codes this ROM hosts (D-DISKERR) ---------
; Layout source: MSX2 Technical Handbook §2 (the hook table -- H.ERRP $FEFD is the
; error-print hook a disk ROM claims; CALLF stub layout as install_hook) and the
; BIOS entry list (CHPUT $00A2). Texts: black-box CF-3300 (`ERROR 68/69/70`).
; Reached from the errmsg tenant's H_ERRP call with A = ERR code, for codes main
; does not host. Prints the text through CHPUT (BIOS, page 0) and returns CF=1;
; a code that is not ours returns CF=0 and main prints `Unprintable error`.
; Texts measured on the CF-3300 (`ERROR 68/69/70` in a program): `Disk write
; protected`, `Disk I/O error`, `Disk offline`. D-DISKFULL (2026-10-02) adds 66,
; `Disk full`, read off the CF-3300's screen on a disk with no free cluster.
; 💰 D-DSKFMT carve 28 (2026-11-10): "Disk " once, then the code's suffix -- the
; (code - 66)-th 0-terminated string after it; 67 is not a disk message (an empty one
; holds its place). No pointer table.
; 🏗️ D-FOREIGNBASIC step 3a (2026-12-03): MS-BASIC's convention on any BASIC -- the code in E; after the hook BASIC
; prints the E-th 0-terminated string from HL (measured: scratchpad/AE_fberrp.out). A code printed here returns
; E := 0, HL := $FB23 (the second interface's drive count: 0 with one -- scratchpad/AE_fbdrvtbl.out), an empty
; string; any other code returns with E / HL as they came (BASIC prints its own). zerobas (sub/errmsg.asm) reads E.
; (🔁 2026-12-03: hk_errp -- these notes' code -- moved to the run in front of $75A5 and hosts 60..71 now.)

; --- fdc_wp_chkrdy: the write path's NOT READY test (D-DISKERR; the body is in front of $553C) --
; Source: WD2793 data sheet via MSX2 Technical Handbook (type-I status bit 7 =
; NOT READY); the read command reports it on its own, the write command with no
; medium is accepted and completes clean on the emulated FDC (measured, 3/3), so
; the write path asks the seek's status first. Out: CY, A = 2 (not ready) / NC.
; (fdc_wp_chkrdy -- MOVED by D-DISKCARVE6 step 4 to the pad in front of $553C.)

; bdos_dskio -- 🎯 D-DISKVE (2026-11-17): dskio for the BDOS's OWN transfers (write_sector,
; dskio_calslt -> read_sector, RDABS / WRABS; never the published $4010, whose raw codes PHYDIO
; and Disk BASIC expect). Same interface as dskio. On an error, when a disk-error handler is
; installed -- DISKVE ($F323) names a cell holding its address; our init zeroes the high byte
; under BASIC (install_basic_hooks), MSX-DOS's own leaves $D609 on both machines
; (scratchpad/XE3_stock.out, XE3_ours.out) -- the handler is entered as on the CF-3300
; (scratchpad/XE2_ign_stock.out): A = the drive, B = 1, C = DSKIO's code | 1 for a write. Its
; answer in C: 1 Retry (the same transfer again), 2 Abort (a warm boot: the CF-3300 lands at
; COMMAND.COM's prompt, scratchpad/XE4_scr_stock.out), 0 Ignore -- Cy = 0 with A = $FF (dskio's
; own success leaves A = 0), so FMAKE carries on and RDABS / WRABS tell the two apart.
; With no handler: dskio's result, every register as it left it (BASIC's route, unchanged).
bdos_dskio:
                push    hl
                push    de
                push    bc
                push    af
                call    dskio
                jr      nc, bdd_drop
                push    af
                ld      a, (IMG_ST)         ; D-COPYSLOW step 3 S2: a failed transfer (a disk taken out, write-
                and     $80                 ; protected, unreadable) -- the next mount loads in full, not the
                ld      (IMG_ST), a         ; 2-second skip. IMG_ST only: FAT_SECPERCLUS stays, since an Ignore
                                            ; lets the operation carry on with its geometry. S3 (2026-12-01):
                                            ; bit 0 only -- a DIRTY image stays dirty (bit 7), so a failed
                                            ; write-back is written again by the next img_flush, and the full
                                            ; mount keeps it rather than read the disk's older FAT over it.
                ld      a, (DISKVE + 1)     ; the key: a handler cell outside page 0
                or      a
                jr      nz, bdd_hand
                pop     af
bdd_drop:                                   ; drop the saved inputs, nothing else touched
                inc     sp
                inc     sp
                inc     sp
                inc     sp
                inc     sp
                inc     sp
                inc     sp
                inc     sp
                ret
bdd_hand:
                pop     af
                ld      c, a                ; DSKIO's code
                pop     af                  ; A = the drive, Cy = a write
                push    af
                ld      b, a
                sbc     a, a
                and     1
                or      c
                ld      c, a                ; C = the code | the write bit
                ld      hl, (DISKVE)
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                ex      de, hl              ; HL = the handler; DE = the cell + 1, as the CF-3300's
                ld      a, b                ; A = the drive
                ld      b, 1
                push    bc
                call    jp_hl
                ld      a, c                ; the answer
                pop     bc                  ; B = 1, C = the code | write: what Ignore returns
                dec     a
                jr      z, bdd_retry        ; 1 Retry
                jp      p, $0000            ; 2 Abort: the warm boot
                call    bdd_nr              ; D-EMPTYDRV: Ignore on a NOT-READY read into the directory buffer is a
                jr      z, bdd_retry        ; Retry, as the CF-3300 (it asks again, for ever); A = $FF either way
                pop     hl                  ; 0 Ignore: A = $FF already
                pop     hl
                pop     de
                pop     hl
                or      a                   ; Cy = 0, A = $FF: "ignored"
                ret
bdd_retry:
                pop     af
                pop     bc
                pop     de
                pop     hl
                jr      bdos_dskio

; seldsk_set -- BDOS $0E SELDSK: E = the drive (0 A:, 1 B:) -> A = the logical-drive count
; (DRVCNT, $F347). 🎯 D-DOSDRVB part 1 (2026-11-17): the drive is STORED in $F247 (CURDRV_CELL)
; as on the CF-3300, so CURDRV answers it (scratchpad/XB_stock.out); it only returned the count.
; An E past the count leaves $F247 alone (not measured on the reference). Every register but
; A / F as before.
seldsk_set:
                ld      a, (DRVCNT)
                cp      e
                ret     c
                ret     z               ; E >= the count: not a drive
                push    af
                ld      a, e
                ld      (CURDRV_CELL), a
                pop     af
                ret

; dsel_bdos -- 🎯 D-DOSDRVB part 2 (2026-11-17): fat_mount's drive select (mnt_keep's since D-COPYSLOW step 3
; S2, fat_geom_read's before; the DOS arm's swap invalidates the FAT image before its prompt, S2). A = the drive the
; operation named (DK_FCB_DRV: 0 the default, 1 A:, 2 B:). The default is the CURRENT drive,
; $F247 + 1 -- 0 under BASIC unless a $F37D SELDSK moved it, so BASIC's paths are unchanged.
; With the BIOS in page 0 (BASIC) it is drv_select, the D-DSKIB prompt. Under MSX-DOS (RAM in
; page 0; a machine with its RAM in primary slot 0 would read as BASIC here) the CF-3300 prints,
; after a CR LF even at a line's start, "Insert diskette for drive B:" / "and strike a key when
; ready", CR LF, and waits for a key (scratchpad/XB2_stock.out) -- through the BDOS console
; here, since CHPUT and drv_select's calbak into main's page 1 are not there. Drives past B:
; under MSX-DOS are left alone. D-DOSDRVBX (2026-12-02): under MSX-DOS DK_FCB_DRV is the FCB's own
; drive now (fcb_drv, at every BDOS FCB body's head) -- it was SELDSK's default only, so `DIR B:` at
; A> listed drive A with no prompt.
dsel_bdos:
                or      a
                jr      nz, dsb_named
                ld      a, (CURDRV_CELL)
                inc     a                   ; the default: the current drive
dsb_named:
                push    af
                in      a, ($A8)
                and     3                   ; page 0's primary slot: 0 = the BIOS
                jr      nz, dsb_dos
                pop     af
                jp      drv_select          ; BASIC: D-DSKIB's prompt
dsb_dos:
                pop     af
                cp      3
                ret     nc
                dec     a                   ; 0 A:, 1 B:
                ld      hl, DSK_CURDRV
                cp      (hl)
                ret     z                   ; the drive already holds it: silent
                ld      (hl), a
                push    af
                call    img_inval           ; D-COPYSLOW step 3 S2: the other disk -- BEFORE the prompt
                ld      hl, dsl_text_nl
                call    fmt_pr              ; CR LF first, even at a line's start
                ld      hl, dsl_text_1
                call    fmt_pr
                pop     af
                add     a, 'A'
                ld      e, a
                call    conout_emit_e       ; the drive letter
                ld      hl, dsl_text_2
                call    fmt_pr              ; ":" CR LF "and strike a key when ready"
                jp      dsb_key             ; the key, no echo, THEN CR LF (D-SWAPCRLF)

; 🔴 D-ALIASWCELL (2026-09-23): THE RAW-SECTOR BUFFER IS ~~FSECTOR_BUF~~ FWBUF.
; It named FSECTOR_BUF -- main's FILE DATA sector -- so with a file open, DSKI$
; read a raw sector straight over the channel's staged data and DSKO$ wrote the
; channel's data back out over whatever sector it was given. Measured: with
; `chan_gate` re-staging the channel after every crossing, `DSKO$ 0,0` wrote the
; open file's records over SECTOR 0 and the disk lost its boot record entirely.
; 🔬 AND THIS IS THE REFERENCE'S OWN GEOMETRY, NOT AN INVENTION. The CF-3300
; answers this same cell with $EB95, which is its DIRECTORY/RAW sector buffer --
; disjoint from its file-data buffer at $ED95 (scratchpad/refbuf_*.out). FWBUF
; is our directory/metadata buffer, so pointing the cell there puts DSKI$/DSKO$
; on the same tier the reference puts them on.
; ⚠️ NOTHING PINS THE VALUE: every probe and gate row reaches the buffer through
; `PEEK(&HF351)+256*PEEK(&HF352)`, which is the MSX idiom and the point of the
; cell. ⚠️ The buffer stays volatile across a later disk operation -- a re-stage
; may re-read the FAT through FWBUF -- exactly as the reference's raw buffer is
; volatile across directory work.
install_basic_hooks:
                ; 🏗️ D-DISKROMHOST step 2b (2026-11-24, Joost: "do the two-step claim NOW, matching
                ; the reference cartridges"): THE CLAIM IS IN TWO STEPS, AS THE STOCK DISK ROMS
                ; MAKE IT, AND EACH STEP REBUILDS MS-BASIC'S LAYOUT UNDER THE NEW HIMEM
                ; (layout_rebuild below). Measured black box (scratchpad/diskhost2_ref.py ->
                ; AE_diskhost2_ref.out): the CF-3300's INIT lowers HIMEM $F380 -> $F195 (the
                ; VG-8020 + HBD-F1's $F196), its H.RUNC handler to $DF93 (/ $DF94), and both
                ; rewrite MEMSIZ / STKTOP / SAVSTK / FILTAB + its table / NULBUF by MS-BASIC's
                ; rule at each step. This INIT step reserves our cells from INIT_HIMEM up
                ; (DRVA_DPB $F195 is the lowest); hrunc_h makes the second, to the
                ; CF-3300's $DE77 (D-DISKHIMEM; CTRL held: $E48D, D-BOOTKEYS), which keeps
                ; the engine table rows 1..FCH_CEIL reserved (D-FCBSHAPE S2 / D-ENGROW0;
                ; asserted there). Before: ONE step to $DE77 here and no rebuild, so an
                ; MS-BASIC host kept the layout of HIMEM $F380 inside the claim.
                ; Scheme D (D-DISKROMHOST 4 (d)): every HIMEM is passed as an offset from
                ; GETWRK_AREA; layout_rebuild adds CLAIM_D (= GETWRK_AREA - N).
                ; 🔴 D-STKEDRV (2026-12-02): set_ramad (the drive count, DRVINT $FB21, DSKIO's
                ; seating, the RAMAD / DRVTBL cells) HERE TOO, in phase 1 -- C-BIOS calls
                ; H.STKE BEFORE H.RUNC, and a cartridge whose INIT points H.STKE at its own
                ; code found DRVINT 0 / 0 (no disk) where the CF-3300's disk ROM under the same
                ; C-BIOS has 2 / $87 (scratchpad/stkedrv_before.out). init_p2 still calls it
                ; on the first H.RUNC. Paid by hkk_done's tail `jp` -> `jr` (1 B).
                call    set_ramad
                ld      hl, INIT_HIMEM - GETWRK_AREA
                call    layout_rebuild
                ld      hl, FWBUF           ; D-DSKIO: publish the DSKI$/DSKO$ buffer at the
                ld      (DSKBUF_PTR), hl    ; cell the MSX idiom PEEKs (docs/spec-basic-dskio.md)
                xor     a                   ; D-DISKVE: no disk-error handler under BASIC --
                ld      (DISKVE + 1), a     ; bdos_dskio's key (it held $C9C9 here)
                ld      hl, hook_tab
ibh_lp:
                ld      a, (hl)             ; the hook cell's index ((cell - HOOK_LO) / 5)
                inc     a
                ret     z                   ; $FF terminates the table
                dec     a
                inc     hl
                ld      e, (hl)             ; ...and ITS OWN handler: the table is
                inc     hl                  ; pairs, because MKS$/MKD$ answer with a
                ld      d, (hl)             ; real body while the rest only report
                inc     hl                  ; presence
                push    hl
                ld      l, a
                ld      h, 0
                ld      b, h
                ld      c, l
                add     hl, hl
                add     hl, hl
                add     hl, bc              ; x 5: the MSX hooks are 5 B apart
                ld      bc, HOOK_LO
                add     hl, bc              ; HL = the hook cell
                call    install_hook
                pop     hl
                jr      ibh_lp
; The seven conversion hooks, each one of the 35 slots the CF-3300's disk ROM
; claims (scratchpad/hookdiff_probe.py) and each named in the MSX2 TH table.
; 💰 D-DSKFMT carve 27 (2026-11-10): a row is the cell's INDEX in the hook area (one
; byte; every cell here is an MSX hook, 5 B apart, $FDEF..$FFAC) and the handler --
; 3 B a row, not 4. tools/check_dead_code.py reads the `hookrow` lines.
HOOK_LO         equ     H_DSKO              ; the lowest cell in the table
hookrow         MACRO   cell, handler
    IF (cell - HOOK_LO) - ((cell - HOOK_LO) / 5) * 5
                db      HOOKROW_CELL_NOT_ON_A_5_BYTE_STEP
    ENDIF
    IF cell < HOOK_LO || (cell - HOOK_LO) / 5 > 254
                db      HOOKROW_CELL_OUT_OF_RANGE
    ENDIF
                db      (cell - HOOK_LO) / 5
                dw      handler
                ENDM
hook_tab:
                hookrow H_DSKF, hk_dskf     ; D-DSKFMOVE: body here, not just
                                             ; its presence
                hookrow H_MKI,  hk_mki       ; DE crosses in STRSCR+1; a FLOAT
                                             ; argument is converted HERE (D-MKIRANGE)
                hookrow H_MKS,  hk_mkfloat   ; the float coercion LIVES HERE now
                hookrow H_MKD,  hk_mkfloat
                hookrow H_CVI,  hk_cv       ; D-CVMOVE: the conversion lives HERE
                hookrow H_CVS,  hk_cv       ; now, not just its presence -- so a
                hookrow H_CVD,  hk_cv       ; claiming ROM's answer is not overwritten
                hookrow H_NAME, hk_name      ; D-DISKVERB2: body here too
                hookrow H_KILL, hk_kill      ; D-DISKVERB: the FIRST verb whose
                                             ; BODY lives here, not just its gate
                hookrow H_FILE, hk_files     ; D-DISKVERB4: FILES + LFILES
                hookrow H_LSET, hk_lrset     ; D-LRSETMOVE: both bodies HERE now
                hookrow H_RSET, hk_lrset     ; (one body; LRSET_JUST says which)
                hookrow H_FIELD, hk_field    ; D-FIELDMOVE: the trio is complete --
                                             ; body here, not just its presence
                hookrow H_DSKO, hk_dsko      ; D-DSKLOCAL: the sector I/O runs HERE now
                hookrow H_DSKI, hk_dski      ; (MS-BASIC's convention since D-FOREIGNBASIC slice B)
                hookrow H_COPY, hk_copy      ; D-DISKVERB3: body here too
                hookrow H_ERRP, hk_errp      ; D-DISKERR: the disk codes' messages live HERE
                hookrow H_FORM, hk_format_gate ; D-FMTHOOK: CALL FORMAT's menu + tenant -- zerobas BASIC's only
                                             ; dispatch live HERE (main keeps the gate)
                hookrow H_SYST, hk_system    ; D-CALLSYSTEM: CALL SYSTEM, back to MSX-DOS
                hookrow H_CHOUT, hk_chout_e  ; S10.B: PRINT# to an OUTPUT channel, a byte
                                             ; (and SAVE ,A's, increment 3: _e below)
                hookrow H_CHCLOSE, hk_chclose_e ; S10.B: its CLOSE (likewise; S10.D:
                                             ; a RANDOM channel's too, A = its mode)
                hookrow H_DGET, hk_dget      ; S10.D: GET / PUT's record I/O
                hookrow H_CHIN, hk_chin      ; S10.C: an INPUT channel's byte / EOF /
                                             ; numeric item (disk/fat.asm)
                hookrow HPHYD, DSKIO_ENTRY  ; so a foreign MSX-BASIC / MSX-DOS host reaches our
                                             ; DSKIO (it was 9 B inline in INIT's pinned pad)
                hookrow H_RUNC, hrunc_h      ; D-DISKROMHOST: phase 2 + the DOS boot (disk/init.asm)
                ; --- H_FOPEN: INSTALLED 2026-09-20 (D-STOPRELATCH) --------
                ; 🏗️ Joost ruled §6.6m, re-affirmed in §6.7's *"we do as the
                ; reference does"*: LOAD arrives at the cell the REFERENCE uses,
                ; and which verb is asking comes from a SELECTOR in RAM (§6.6n).
                ;
                ; 🟢 THREE EXPLANATIONS FOR WHY THIS ROW COULD NOT EXIST WERE
                ; RETRACTED IN TURN, AND THE LAST ONE WAS REAL AND IS FIXED.
                ; §6.6p blamed the CELL ($FE5D is H.NULO, a file-buffer-0
                ; subsystem cell). §6.6t retracted that and blamed the hook
                ; COUNT -- "we cannot install an 18th". §6.6af withdrew that
                ; too: the row carrying it reads RED on the UNMODIFIED ROM at
                ; 15 of 20 timing configurations. §6.6ag then installed the row
                ; and ran a full battery -- 129/132, the only behavioural red
                ; being that same row. §6.6ah fixed the divergence underneath
                ; it (a held Ctrl-STOP now re-fires, `basic/traps.asm`), and
                ; the row is green at 20 of 20 with a 127x margin.
                ;
                ; ⚠️ MAIN DOES NOT CALL THIS YET. The main-ROM side (write
                ; FOPEN_SEL, call the cell, decode DISKOP_STATUS) is the next
                ; slice. Until it lands this row is inert on this machine:
                ; nothing enters $FE5D -- C-BIOS defines the name and never
                ; references it -- so every path behaves exactly as before.
                ; 🔴 AND THE SELECTOR IS WHY IT IS SAFE EVEN IF IT IS ENTERED:
                ; FOPEN_SEL_LOAD is $4C, outside DISKOP_SEL_*'s whole 0..7
                ; range, so a call arriving with the cell merely idle takes
                ; hk_dpload's `ret nz` and answers CF=0 -- "not mine" -- without
                ; touching the drive. That is the fix §6.6p's own footnote
                ; records, and it is what makes landing the row ahead of its
                ; caller a safe intermediate state rather than a half-wired one.
                hookrow H_FOPEN, hk_dpload
                db      $FF                 ; the end

