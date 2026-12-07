; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; Random block read, the MKS$ / CVI / FIELD / DSKF hooks and the hook table.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== k47b2_body: BDOS RDBLK ($27), tier2-m31-rdblk-randrecord-spec.md §3.2 =====
; Reached only via the k_47B2 veneer's `jp`.
;
; Positions to the FCB's random-record field (FCB+33..35), then transfers up to HL records of the FCB's record
; size (FCB+14..15, 0 -> 128), zero-padding a final partial record, and reports the true delivered count. RR is
; advanced by the delivered count on return (both boot loaders, at RR=0/RS=1/huge-HL, and any user-level $27
; caller, §2/§3.2). Entry DE = FCB ptr, HL = requested record count: both are needed after HL/DE are reused for
; FCB-field reads, so the count is parked in RDBLK_REQ and the FCB ptr stays on the stack (popped for the RR
; write-back and the IY return at the end).
k47b2_body:
                call    fcb_drv             ; selects the FCB's drive (mnt_if may mount)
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
                ; the kernel's SETDTA touches only DOS_DTAPTR, never BDOS_DTA
                call    dta_from_dos
                ld      (RDBLK_DST), hl
                ; --- steps 6+7: position from the FCB ------------------------------------
                ; No re-mount, re-find or per-byte skip: the CF-3300 keeps a running cluster in the FCB (published layout, read
                ; as data after FOPEN / block 0 / block 5): +26 first cluster, +28 the last cluster accessed, +30 its index in the
                ; chain (disk_probe_wrblk_alt.py --seek). Size from +16..19, first cluster from +26 (both filled by FOPEN, so two
                ; FCBs stay two files); start offset O = RR x RS, target cluster index ci = O / (512 x spc); walk the chain from
                ; +28/+30 when that is at or before ci (else from +26), write ci's cluster back to +28/+30, prime the iterator at
                ; O's sector. Geometry is mounted only when it has never been read.
                ld      hl, 0
                ld      (RDBLK_DONE), hl    ; no records delivered yet (also the count
                                            ; the EOF exits below write back)
                pop     ix
                push    ix                  ; IX = the FCB (k47b2_seek's input)
                call    k47b2_seek          ; Cy = 1 -> nothing to deliver
                jr      c, k47b2_eof
k47b2_pos_done:
                ; --- step 8: transfer loop (zero-pad variant of rdb_recloop_body) --
                ; "Partial record" (>= 1 byte already copied this record) is recovered by comparing RDBLK_CNT (bytes still owed)
                ; against RDBLK_RECSIZE: CNT < RECSIZE iff at least one byte already landed, so no flag cell is needed.
k47b2_xfer_rec:                             ; no `or a`: CF = 0 on both
                ld      hl, (RDBLK_DONE)    ; entries (the fall-through after `jr c, k47b2_eof`;
                ld      de, (RDBLK_REQ)     ; recdone, reached only by `jr z` after `or l`)
                sbc     hl, de
                jr      z, k47b2_ok         ; delivered every requested record -> A=0
                ld      hl, (RDBLK_RECSIZE)
                ld      (RDBLK_CNT), hl     ; bytes still to copy for this record
k47b2_xfer_byteloop:
                ld      hl, (RDBLK_CNT)
                ld      a, h
                or      l
                jr      z, k47b2_xfer_recdone       ; whole record copied -> next record
                call    k47b2_run           ; Cy = 0: a run of buffered bytes went in
                jr      nc, k47b2_xfer_byteloop     ; (every counter moved); Cy = 1 -- one byte, below
                call    k47b2_nextbyte      ; A = next byte / Cy=1 EOF-or-chain-end
                jr      c, k47b2_xfer_eofcheck
                call    dta_put_cnt
                jr      k47b2_xfer_byteloop
k47b2_xfer_eofcheck:
                ; EOF or chain end, treated alike. A partial record (RDBLK_CNT < RDBLK_RECSIZE: a byte already copied) is zero-padded
                ; and counted as any record; a clean boundary (CNT == RECSIZE, no bytes copied) is EOF, uncounted.
                ld      hl, (RDBLK_CNT)
                ld      de, (RDBLK_RECSIZE)
                or      a
                sbc     hl, de
                jr      z, k47b2_eof        ; clean boundary -> EOF, uncounted
k47b2_xfer_padloop:
                ld      hl, (RDBLK_CNT)
                ld      a, h
                or      l
                ; The padded record counts as an ordinary one: back to k47b2_xfer_rec, which answers A 0 when it was the last asked
                ; for and A 1 when the next one meets the clean end. The VG-8020 + NMS 1200 and the CF-3300 answer A 1 only when HL
                ; comes back short (docs/bdos/BLOCKS.md R-BK-RDBLK, R-BK-ROUND2, R-BK-FOPENRS; XK4 9: 3 asked over 50 bytes, HL 1, A 1).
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
                ld      e, a                ; E = the 0/1 result (A is clobbered by the 24-bit add; DE is otherwise dead here)
                ; RR := entry-RR + HL (delivered), written to FCB+33..35 (24-bit, carry via ADC); HL = 0 at/past EOF leaves RR
                ; unchanged (§3.2 step 9). The entry FCB ptr is still on the stack: popped into IY, which satisfies the IY-return
                ; contract and gives iy+33..35 addressing for the write-back.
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
                ; BC = HL = records delivered (the $47B2-boundary count, §1-Q3); HL is still RDBLK_DONE (only A was used above).
                ld      b, h
                ld      c, l
                ld      ix, (DPBLIST)       ; IX = the drive-A DPB (§8.50), as published at $F355
                call     clr_f306   ; dispatcher-flag rule
                ld      a, e                ; A = the 0/1 EOF result (restored)
                ret

; k47b2_nextbyte: the transfer loop's shared byte-fetch-or-EOF helper.
;   out: Cy = 0, A = the next file byte (BDOS_BYTESLEFT > 0; rdblk_getbyte advances BDOS_BYTESLEFT and the sector buffer)
;        Cy = 1  BDOS_BYTESLEFT == 0 (clean EOF) or rdblk_getbyte's own chain end (defensive; the caller treats both
;        alike, §3.2 step 7/8)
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

; k47b2_run: the transfer loop's run copy. COMMAND.COM loads a .COM with one $27 at RS = 1 (count = the size, DTA $0100);
; the byte path costs ~750 T a byte (xfer_rec's record compare and CNT reload, nextbyte's 4-byte test, rdblk_getbyte's
; 4-byte decrement, dta_put_cnt), ~110 ms of CPU a sector, so every next sector's slot is missed and waits a revolution
; (a 53376 B .COM took 19.26 s against the CF-3300's 7.75, scratchpad/AE_comload.out). This copies n = min(255,
; BDOS_BYTESLEFT, the bytes still in SECTOR_BUF, the bytes owed) in one LDIR, owed being this record's RDBLK_CNT or, at
; RS = 1, the records still asked for (REQ - DONE), each one byte. It moves every counter the byte path moves:
; BYTESLEFT (bl_sub_a), CNT and DONE (at RS = 1: DONE += n - 1 and CNT := 0, so k47b2_xfer_recdone counts the last),
; RDBLK_BUFPOS and RDBLK_DST. n = 0 leaves everything to the byte path: the buffer used up (the refill is
; rdblk_getbyte's), BYTESLEFT = 0 (the EOF and zero-pad tail), or the DTA in the last 256 bytes of a 16 KB page (no run
; crosses a page). A page-1 DTA goes through P1_BLIT (dta_put's rule); any other is a plain LDIR.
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
                jp      kr_copy

; setrnd_body: BDOS $24 SETRND ($50C8's body; $F37D's through bb_setrnd). Measured on three disk systems (the CF-3300,
; the VG-8020 + NMS 1200 and the NMS 8250 (MSX2)) through $F37D and, on the CF-3300, through MSX-DOS's $0005 too
; (scratchpad/setrnd_probe.py, setrnd_dos_probe.py): RR := 1 + (RS >> 1) x 65536: r0 = 1, r1 = 0, r2..r3 = RS / 2 (only
; RS's low byte counts, r3 = 0: below), whatever EX (+12), CR (+32), +13, +24 or the previous RR, and after any
; sequential reads. It does not compute the current record (the CP/M rule).
; Entry DE = the FCB (the kernel's copy). Exit A = L = $25, H = 0 (the CF-3300's, through MSX-DOS: the dispatcher's
; value passed through), $F306 cleared.
setrnd_body:
                push    de
                pop     ix
                ; r2 = RS's low byte / 2 and r3 = 0, not the 16-bit RS / 2: on the CF-3300 RS = $0181 / $0200 / $0400 / $1234 / $FFFF give
                ; r2 = $40 / 0 / 0 / $1A / $7F and r3 = 0 every time (scratchpad/setrnd_rs_probe.py, F7_rs2.out).
                ld      a, (ix+14)
                srl     a                   ; A = RS's low byte / 2
                ld      (ix+35), a          ; r2
                ld      hl, 1
                call    set_rr              ; r0 = 1, r1 = 0
                call    clr_f306            ; dispatcher-flag rule (A = 0)
                ; +36 is left: both references through $F37D, and the CF-3300 through $0005 too (AE_setrnd_dos.out)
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

; wrrnd_extend: WRRND ($22) past-EOF file-size extension. Called by wrrnd_body right after the record's write_sector
; succeeds, before the CR side effect: grows the file's recorded size when a random-record write lands past the previous
; end of file.
;
; in:  IX = kernel FCB-copy pointer ($DA40); ix+16..19 = current size (LE), ix+33 = r0 (the record just written,
;      0..255), ix+1 = the 11-byte 8.3 name.
; out: ix+16..19 updated in place if the write extended the file; Cy = 0 (the directory entry is written at FCLOSE).
; Trashes AF/BC/DE/HL; IX preserved.
;
; newsize = max(oldsize, (r0+1)*RECSIZE). (r0+1) is computed as a 16-bit value before the x128 shift (r0+1 <= 256);
; the product is <= 32768 ($8000), so it fits 16 bits and its high word is 0. If the current size's high word
; (ix+18/19) is nonzero, oldsize is already >= 65536 > any possible newsize, so old wins outright. Otherwise a
; 16-bit unsigned compare of newsize against oldsize's low word decides: newsize <= oldsize skips the extension (this
; keeps every within-file WRRND, including BDOSX3 rec18-20, byte-unchanged).
wrrnd_extend:
                ld      a, (ix+18)
                or      (ix+19)
                ret     nz                  ; oldsize >= 65536 -- old wins, no extension
                ; A = 0 from here: the `ret nz` proved +18/+19 are zero, so they are not stored. old - new answers both
                ; no-extension cases with one `ret nc`; the new size is stored from DE.
                ld      l, (ix+33)          ; L = r0
                ld      h, a
                inc     hl                  ; HL = r0+1 (<= 256, safe before the x128 shift)
                call    hl_x128            ; HL = (r0+1)*RECSIZE = newsize (<= 32768)
                jp      dwr_szcmp           ; dout_write's own size := max(size, HL), then `xor a / ret`: A = 0, Cy = 0 on both exits
                ; The directory entry is not written here: the CF-3300 leaves it alone until FCLOSE (FSIZE of an open file it grew by
                ; random writes answers the entry's old size, probes/disk/dosl/d6rand.asm, scratchpad/dosl_d6_3.out), and FCLOSE writes
                ; the size from the FCB (the same rung reads 2048 back after a close and re-open).

; --- the disk ROM's banner line (docs/disk-rom-layout.md) -------------------
; Own text, own code: nothing here is derived from any reference ROM. The only external facts are documented
; BIOS/cartridge interface points: CHPUT ($00A2) and the disk-ROM entry table, MSX2 Technical Handbook (see
; disk/PROVENANCE.md). The CF-3300 prints `Disk BASIC version 1.0` from its disk ROM under the main banner. No version
; number: the main banner already carries one, and a second would have to be kept in step with it.
; CHPUT direct: during the boot scan page 0 is still the main ROM, so conout_emit_e's page-0 swap is not needed.
; Every register is preserved because `init` falls through into boot_disk.
disk_show_banner:
                push    af
                push    bc
                push    de
                push    hl
                ld      hl, disk_banner
                call    hke_pr              ; the print loop is hke_pr's (CHPUT, 0-terminated); the pops below restore every register and the flags
                jp      wfk_pops            ; pop hl / de / bc / af, ret
disk_banner:
                db      "ZB Disk BASIC 1.0"  ; both hosts print it
disk_crlf:      db      13,10,0             ; (also the hand-over's CR LF, hrunc_tail)

; --- hk_mkfloat: MKS$/MKD$'s conversion, run in the disk ROM -----------------
; (docs/spec-basic-nodisk.md §13)
;
; This is a page-1 ROM: while it is mapped at $4000-$7FFF, page 0 still holds slot 0, so main's low region is callable
; by absolute address. The addresses come from disk/basic-resident-abi.inc, generated per build from
; build/basic-reloc.sym (`make diskrom-abi-check`).
;
; Everything crosses in RAM, not in registers: CALSLT is documented to affect most of them, so the width arrives in
; STRSCR, the value in FAC/FACTYP, and the result goes back into STRSCR.
;   in   STRSCR = the width (4 or 8); FAC/FACTYP = the evaluated argument
;   out  STRSCR+1.. = the packed bytes; CF set (handled)
hk_mkfloat:
                ; The widen is here: main stores DE at STRSCR+1 unconditionally, so an integer argument crosses in RAM (CALSLT does not
                ; preserve DE): reload it, dispatch on FACTYP as widen_rhs_operand does (not callable: its factyp_is2 is page 1) and widen
                ; into ARGA with the low-region bodies. For a float argument DE is junk and widen_fac_to ignores it.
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
                jp      hkcv_ldir           ; ldir / scf / ret (hkcv_float's tail)

; --- hk_field: FIELD's body, run in the disk ROM -----------------------------
; docs/spec-basic-nodisk.md §9 for the hook; disk/docs/spec-diskcode-eviction.md §7.3-§7.5 for the slice.
;
; The thinnest handler in the ROM: FIELD is a parse, a channel classify and a write into each variable's own descriptor,
; none of it disk work, so what moves here is the decision to run, not a body. It is here because main gating on
; H_FIELD and then doing the job anyway would discard the answer of any ROM that claims the cell.
;
; The loop exists because the item bundle returns a carry: main's field_item parses one `w AS v$`, checks the ERR 50
; bound, stores it and reports whether a comma followed, so the crossings scale with the item count (1 + N), unlike
; LSET/RSET's fixed three.
;
;   in   FN_RESUME = the statement cursor, just past the FIELD token
;   out  the statement is done; FN_RESUME = the resume cursor
;        CF = 1 (claimed), which is what chan_gate tests
;
; No FIELD layout is known here: the layout is the variable descriptor's, which is main's, so nothing needs
; hand-mirroring in this ROM (the hazard disk/equates.inc's FSECTOR_BUF mirror caused).

; --- hk_dskf: DSKF's body, run in the disk ROM ------------------------------
; docs/spec-basic-nodisk.md §9 for the hook; the drive bound below is measured (scratchpad/kwt3_dskfchk.py).
;
;   in   DAC+2        = the drive, VALTYP 2 -- MS-BASIC's convention on any BASIC
;   out  DAC+2        = the free cluster count, DAC+0..1 = 0, VALTYP 2, back into BASIC's evaluator (hk_fn_exit);
;                       or ERROR (hk_err_exit): 62 `Bad drive name` for a byte past the last drive, 5 `Illegal
;                       function call` for a value that is not a byte
;
; The bound is measured: on the CF-3300 drives 0, 1 and 2 are accepted (0 and 1 answer 707; 2 prompts for the phantom
; B:) while 3, 4, 8 and 9 all answer `Bad drive name`, so the rule is `drive <= 2`. What drive 2 does is unmeasured: on
; the reference it prompts and waits, and a row that prompts eats its successors, so the probe excludes it and this
; only places the refusal boundary.
;
; The count is a call-back: main's `fat_count_free` is a stub that dispatches DISKOP_SEL_FAT_COUNT_FREE to the SUB
; ROM's fatprim tenant, so the walk is neither here nor in main.
hk_dskf:
                ; MS-BASIC's convention on any BASIC: the drive comes evaluated in DAC+2 (VALTYP 2; measured on the VG-8020:
                ; scratchpad/AE_fbhook1.out), the count goes back there, errors through ERROR.
                ei                          ; the hook arrives DI (CALSLT); the FAT walk below reads sectors
                ld      de, (FAC + 2)       ; DAC+2: the drive
                ; A byte first, then a drive: on the CF-3300 `DSKF(-1)` / `DSKF(256)` are 5 and `DSKF(9)` is 62
                ; (scratchpad/t6enum_b3.out).
                ld      a, d
                or      a
                ld      a, 5                ; (flags kept) not a byte -> 5
                jr      nz, hk_err_exit
                ld      a, e
                cp      3                   ; 0..2 accepted, 3+ refused
                ld      a, 62               ; (flags kept) no such drive -> 62
                jr      nc, hk_err_exit
                ld      a, e                ; the drive DSKF named: fat_mount's
                ld      (DK_FCB_DRV), a     ; drv_select prompts for B: (2) or back to A:
                call    fat_count_free      ; DE = free clusters
                ld      (FAC + 2), de       ; the answer: an integer in DAC+2 -- all BASIC reads for VALTYP 2
                ld      a, 2
                ld      (FACTYP), a         ; VALTYP 2
                jp      hk_fn_exit
; hk_err_exit: an error from a hook handler under any BASIC, A = the code: E := it and CALBAS ($0159) into ERROR ($406F,
; MS-BASIC's published entry). ERROR resets the stack, so the frames above are let go. Measured:
; scratchpad/AE_fbkill_err.out, AE_fbkill_err_zb.out.
hk_err_exit:
                ld      e, a
                ld      ix, $406F
                jp      $0159               ; CALBAS

; --- hk_cv: CVI/CVS/CVD's conversion, run in the disk ROM ------------------
; docs/spec-basic-nodisk.md §9 establishes these three as the disk ROM's verbs, the same section basic/expr.asm's gate
; cites; §13 is the ABI hk_mkfloat above follows. The conversion is measured, not derived: MKS$/MKD$ emit exactly what the
; variable store holds (docs/spec-basic-faczero.md §0, byte-identical on all three machines), so the packed bytes are the
; value and the inverse is a copy, not an algorithm. This is the inverse of hk_mkfloat above, here so that a foreign disk
; ROM that claims H_CVI and computes the answer does not have it overwritten by main's conversion after the call returns.
;
; Everything crosses in RAM, not in registers, as in hk_mkfloat (CALSLT is documented to affect most of them).
;   in   FACTYP = the width, 2 / 4 / 8 -- the width is the FACTYP code, so one cell carries the argument in and the
;                 answer's type out
;        STRPTR = the evaluator's descriptor pointer, length-checked main-side (that check stays there: it must fire
;                 before the descriptor becomes a body pointer)
;   out  width 2:   FAC = the two bytes, FACTYP = 2
;        width 4/8: FAC = the packed value, FACTYP unchanged (= the width)
;        CF set (handled) in both arms
; Nothing crosses through STRSCR: MKI$/MKS$/MKD$ stage their result there, so `CVI(MKI$(258))` hands this routine a
; string whose body is STRSCR+1, and marshalling a pointer there would overwrite the value being converted. So the deref
; happens here: `pu_deref_body` is in main's low region ($28C1), which stays mapped while this ROM is, so it is reached
; by absolute address.
hk_cv:
                ld      a,(FACTYP)          ; the width
                ld      c,a
                ld      b,0                 ; BC = the byte count for the ldir
                ld      hl,(STRPTR)         ; the descriptor...
                call    pu_deref_body       ; ...and its body (low region: $28C1)
                ld      a,c                 ; reload: the call clobbers A
                cp      2
                jp      nz,hkcv_float       ; out of jr reach
                ld      e,(hl)              ; low byte
                inc     hl
                ld      d,(hl)              ; high byte -- DE = the int (LE)
                ld      (FAC),de
                ld      a,2                 ; CVI returns an int; a float nested in
                ld      (FACTYP),a          ; the string arg must not stick
                scf
                ret

; --- install_basic_hooks: claim every BASIC-extension hook this ROM answers --
; Table-driven (hook_tab below). docs/spec-basic-nodisk.md §9. Clobbers A, BC, DE, HL.
; --- hk_errp: print the disk error codes this ROM hosts ---------------------
; Layout source: MSX2 Technical Handbook §2 (the hook table: H.ERRP $FEFD is the error-print hook a disk ROM claims; CALLF
; stub layout as install_hook) and the BIOS entry list (CHPUT $00A2). Texts: black-box CF-3300 (`ERROR 66/68/69/70` in a
; program: `Disk full`, `Disk write protected`, `Disk I/O error`, `Disk offline`; `Disk full` read off the CF-3300's screen on
; a disk with no free cluster). "Disk " once, then the code's suffix: the (code - 66)-th 0-terminated string after it; 67
; is not a disk message (an empty one holds its place). No pointer table.
; MS-BASIC's convention on any BASIC: the code in E; after the hook BASIC prints the E-th 0-terminated string from HL
; (measured: scratchpad/AE_fberrp.out). A code printed here returns E := 0, HL := $FB23 (the second interface's drive
; count: 0 with one -- scratchpad/AE_fbdrvtbl.out), an empty string; any other code returns with E / HL as they came
; (BASIC prints its own). zerobas (sub/errmsg.asm) reads E. The code of hk_errp is elsewhere in this ROM and hosts 60..71.

; --- fdc_wp_chkrdy: the write path's NOT READY test ---------------------------
; WD2793 data sheet via MSX2 Technical Handbook (type-I status bit 7 = NOT READY); the read command reports it on its
; own, the write command with no medium is accepted and completes clean on the emulated FDC (measured, 3/3), so the
; write path asks the seek's status first. Out: CY, A = 2 (not ready) / NC.

; bdos_dskio: dskio for the BDOS's own transfers (write_sector, dskio_calslt -> read_sector, RDABS / WRABS; never the
; published $4010, whose raw codes PHYDIO and Disk BASIC expect). Same interface as dskio. On an error, when a
; disk-error handler is installed (DISKVE ($F323) names a cell holding its address; our init zeroes the high byte under
; BASIC (install_basic_hooks), MSX-DOS's own leaves $D609 on both machines: scratchpad/XE3_stock.out, XE3_ours.out) the
; handler is entered as on the CF-3300 (scratchpad/XE2_ign_stock.out): A = the drive, B = 1, C = DSKIO's code | 1 for a
; write. Its answer in C: 1 Retry (the same transfer again), 2 Abort (a warm boot: the CF-3300 lands at COMMAND.COM's
; prompt, scratchpad/XE4_scr_stock.out), 0 Ignore: Cy = 0 with A = $FF (dskio's own success leaves A = 0), so FMAKE
; carries on and RDABS / WRABS tell the two apart. With no handler: dskio's result, every register as it left it
; (BASIC's route).
bdos_dskio:
                push    hl
                push    de
                push    bc
                push    af
                call    dskio
                jr      nc, bdd_drop
                push    af
                ; A failed transfer (a disk taken out, write-protected, unreadable): the next mount loads in full, not the 2-second skip.
                ; IMG_ST only: FAT_SECPERCLUS stays, since an Ignore lets the operation carry on with its geometry. Bit 0 only: a dirty
                ; image (bit 7) stays dirty, so a failed write-back is written again by the next img_flush, and the full mount keeps it
                ; rather than read the disk's older FAT over it.
                ld      a, (IMG_ST)
                and     $80
                ld      (IMG_ST), a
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
                call    bdd_nr              ; Ignore on a NOT-READY read into the directory buffer is a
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

; seldsk_set: BDOS $0E SELDSK: E = the drive (0 A:, 1 B:) -> A = the logical-drive count (DRVCNT, $F347). The drive is stored in
; $F247 (CURDRV_CELL) as on the CF-3300, so CURDRV answers it (scratchpad/XB_stock.out). An E past the count leaves $F247
; alone (not measured on the reference). Every register but A / F kept.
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

; dsel_bdos: fat_mount's drive select (mnt_keep's; the DOS arm's swap invalidates the FAT image before its prompt). A = the drive
; the operation named (DK_FCB_DRV: 0 the default, 1 A:, 2 B:). The default is the current drive, $F247 + 1: 0 under BASIC
; unless a $F37D SELDSK moved it. With the BIOS in page 0 (BASIC) it is drv_select, the DSKIB prompt. Under MSX-DOS (RAM
; in page 0; a machine with its RAM in primary slot 0 would read as BASIC here) the CF-3300 prints, after a CR LF even at
; a line's start, "Insert diskette for drive B:" / "and strike a key when ready", CR LF, and waits for a key
; (scratchpad/XB2_stock.out) -- through the BDOS console here, since CHPUT and drv_select's calbak into main's page 1 are
; not there. Drives past B: under MSX-DOS are left alone. Under MSX-DOS DK_FCB_DRV is the FCB's own drive (fcb_drv, at every
; BDOS FCB body's head).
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
                jp      drv_select          ; BASIC: the DSKIB prompt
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
                call    img_inval           ; the other disk: before the prompt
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
                jp      dsb_key             ; the key, no echo, then CR LF

; The raw-sector buffer cell (DSKBUF_PTR) points at FWBUF, not FSECTOR_BUF (main's file-data sector): otherwise, with a file
; open, DSKI$ would read a raw sector over the channel's staged data and DSKO$ would write the channel's data over whatever
; sector it is given (DSKO$ 0,0 wrote the open file's records over sector 0). This is the reference's own geometry: the
; CF-3300 answers the same cell with $EB95, its directory/raw sector buffer, disjoint from its file-data buffer at $ED95
; (scratchpad/refbuf_*.out); FWBUF is our directory/metadata buffer. Nothing pins the value: every probe and gate row
; reaches the buffer through `PEEK(&HF351)+256*PEEK(&HF352)`, the MSX idiom. The buffer stays volatile across a later disk
; operation (a re-stage may re-read the FAT through FWBUF), as the reference's raw buffer is across directory work.
install_basic_hooks:
                ; The claim is in two steps, as the stock disk ROMs make it, and each step rebuilds MS-BASIC's layout under the new HIMEM
                ; (layout_rebuild below). Measured black box (scratchpad/diskhost2_ref.py -> AE_diskhost2_ref.out): the CF-3300's INIT
                ; lowers HIMEM $F380 -> $F195 (the VG-8020 + HBD-F1's $F196) and its H.RUNC handler to $DF93 (/ $DF94), and both rewrite
                ; MEMSIZ / STKTOP / SAVSTK / FILTAB + its table / NULBUF by MS-BASIC's rule at each step. This INIT step reserves our
                ; cells from INIT_HIMEM up (DRVA_DPB $F195 is the lowest); hrunc_h makes the second, to the CF-3300's $DE77 (CTRL held:
                ; $E48D), which keeps the engine table rows 1..FCH_CEIL reserved (asserted there). Every HIMEM is passed as an offset from
                ; GETWRK_AREA; layout_rebuild adds CLAIM_D (= GETWRK_AREA - N).
                ; set_ramad (the drive count, DRVINT $FB21, DSKIO's seating, the RAMAD / DRVTBL cells) runs here in phase 1 too: C-BIOS
                ; calls H.STKE before H.RUNC, and a cartridge whose INIT points H.STKE at its own code found DRVINT 0 / 0 (no disk) where
                ; the CF-3300's disk ROM under the same C-BIOS has 2 / $87 (scratchpad/stkedrv_before.out). init_p2 still calls it on
                ; the first H.RUNC.
                call    set_ramad
                ld      hl, INIT_HIMEM - GETWRK_AREA
                call    layout_rebuild
                ld      hl, FWBUF           ; publish the DSKI$/DSKO$ buffer at the
                ld      (DSKBUF_PTR), hl    ; cell the MSX idiom PEEKs (docs/spec-basic-dskio.md)
                xor     a                   ; no disk-error handler under BASIC:
                ld      (DISKVE + 1), a     ; bdos_dskio's key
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
; The conversion and verb hooks, each one of the 35 slots the CF-3300's disk ROM claims (scratchpad/hookdiff_probe.py)
; and each named in the MSX2 TH table. A row is the cell's index in the hook area (one byte; every cell here is an MSX hook,
; 5 B apart, $FDEF..$FFAC) and the handler. tools/check_dead_code.py reads the `hookrow` lines.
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
                hookrow H_DSKF, hk_dskf
                hookrow H_MKI,  hk_mki       ; DE crosses in STRSCR+1
                hookrow H_MKS,  hk_mkfloat
                hookrow H_MKD,  hk_mkfloat
                hookrow H_CVI,  hk_cv        ; the conversion is done here, so a claiming
                hookrow H_CVS,  hk_cv        ; ROM's answer is not overwritten
                hookrow H_CVD,  hk_cv
                hookrow H_NAME, hk_name
                hookrow H_KILL, hk_kill
                hookrow H_FILE, hk_files     ; FILES and LFILES
                hookrow H_LSET, hk_lrset     ; one body for both; LRSET_JUST says which
                hookrow H_RSET, hk_lrset
                hookrow H_FIELD, hk_field
                hookrow H_DSKO, hk_dsko
                hookrow H_DSKI, hk_dski
                hookrow H_COPY, hk_copy
                hookrow H_ERRP, hk_errp      ; the texts of the disk error codes
                hookrow H_FORM, hk_format_gate ; CALL FORMAT's menu and dispatch
                hookrow H_SYST, hk_system    ; CALL SYSTEM
                hookrow H_CHOUT, hk_chout_e  ; a byte to an OUTPUT channel (PRINT#, SAVE ,A)
                hookrow H_CHCLOSE, hk_chclose_e ; CLOSE of an OUTPUT or RANDOM channel (A = its mode)
                hookrow H_DGET, hk_dget      ; GET / PUT's record I/O
                hookrow H_CHIN, hk_chin      ; an INPUT channel's byte, EOF or numeric item
                hookrow HPHYD, DSKIO_ENTRY   ; a foreign MSX-BASIC or MSX-DOS host reaches DSKIO here
                hookrow H_RUNC, hrunc_h      ; phase 2 and the DOS boot
                ; --- H_FOPEN: LOAD's cell ---------------------------------------
                ; LOAD arrives at the cell the reference uses (§6.6m, §6.7), and which verb is asking comes from a selector in RAM
                ; (§6.6n). The row is inert until main's side calls the cell (write FOPEN_SEL, call, decode DISKOP_STATUS): nothing enters
                ; $FE5D (C-BIOS defines the name and never references it). FOPEN_SEL_LOAD is $4C, outside DISKOP_SEL_*'s 0..7, so a call
                ; arriving with the cell idle takes hk_dpload's `ret nz` and answers CF=0, "not mine", without touching the drive.
                hookrow H_FOPEN, hk_dpload
                db      $FF                 ; the end

