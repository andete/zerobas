; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; Relocated Disk-BASIC bodies, the date and time entries, MKI$'s coercion and COPY's sector loop.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== Tier-2 3b: relocated Disk-BASIC routine bodies ($5456-$5FE4 gap) =====
; Each colliding routine's body lives here; its low-region slot holds `entry:
; jp entry_body` + the ds-anchored veneer(s) + padding, sized to exactly fill the
; original span (net-zero — nothing downstream shifts). Each body ends with a `jp`
; back to the label that followed it, so fall-through is preserved. Callers reach
; the routine through its unchanged low-region entry label.
; (fat_find_body relocated to runtime.asm, M22a — its old span here collided
; with the $5462 DIRIN canonical entry above, tier2-m22-cpmver-spec.md §4.6.)

; (callf_body_body, the $0030 CALLF handler, was here: D-TPAP1 moved the page-0
; entries to page-3 bridges into the main BIOS -- br1_tmpl, pageenv.asm.)

; boot_call0 -- step 5: the boot sector's code at $C01E with Cy = 0 ("custom boot"),
; under the DOS_TRY mark. 🔴 D-BASENTRUN's other half (2026-10-22): a boot loader may
; fall back to $4022 from THIS call too, not only from dos_handoff's -- facdemo5's
; does, and the references ask the date. Without the mark, $4022 took it for a
; running program and asked nothing (scratchpad/diskcorpus_rerun2.out). The same
; window as dos_handoff's: the mark as it was comes back if the code returns.
; Sited here (the old CALLF handler's hole) by D-BOOTREGS, whose DE / HL overflowed the
; driver.asm fill it had moved to from init.asm.
boot_call0:
                ld      hl, (BASENT_REQ)
                push    hl
                ld      hl, DOS_TRY
                ld      (BASENT_REQ), hl
                ld      de, $F368       ; D-BOOTREGS: DE / HL as the CF-3300 hands them
                ld      hl, $F323       ; to the boot code at both steps (fray_c01e.out)
                or      a               ; Cy = 0 -> step-5 "custom boot" call
                ; the boot sector's step-5 call, as at hsy_boot
                ; z80flow: targets external reads=DE,HL,F
                call    BOOT_ENTRY      ; (data-disk default RET NC returns here)
bt_req:                                         ; (dos_boot's tail too, disk/runtime.asm)
                pop     hl
                ld      (BASENT_REQ), hl
                ret
; (br3 -- br_bdos_tmpl, D-BOOTREGS: the page-3 BDOS bridge $F37D's old stub took with RAM in page 0,
; for a boot code that puts RAM into page 1 and calls the BDOS, as frayd1.dsk's does -- removed by
; D-COPYSLOW 2.2: the door is the CF-3300's CALLF now, and BR_CALLF -> BR_CALS gives the caller's page 1
; back the same way; frayd1.dsk still BOTH-RUN.)

; --- S10.D: the RANDOM record engine's multiply (hk_dget). Moved from below the $7F7C
; pin (runtime.asm) by D-TPAP1, then from the $4E7E hole by D-BOOTREGS: both needed room.

; mul_reclen -- A:HL := HL * GP_RECLEN, a 24-bit product (D-PUTU32: k is 0..65535
; and reclen 1..256, so the product is < 2^24). Two cases, because 256 does not
; fit an 8-bit multiplier: reclen == 256 is k << 8, moved by bytes; reclen < 256
; is 8 MSB-first steps with k FIXED in BC and the product doubling in A:HL.
; Clobbers BC, DE (the sub-ROM copy kept BC; no caller here needs it).
mul_reclen:
                ld      b, h
                ld      c, l                ; BC = k
                ld      de, (GP_RECLEN)
                ld      a, d
                or      a
                jr      z, mr_lt256
                ld      a, b                ; reclen == 256: A:HL = k << 8
                ld      h, c
                ld      l, e                ; 💰 D-AUXOUT: E = 0 here (DE = 256), 1 B
                ret                         ; under `ld l, 0`, for the $5474 veneer's room
mr_lt256:                                   ; A = 0; E = reclen (1..255)
                ld      h, a
                ld      l, a
                ld      d, 8
mr_loop:
                add     hl, hl
                rla                         ; A:HL <<= 1
                sla     e                   ; reclen's top bit -> CF
                jr      nc, mr_skip
                add     hl, bc
                adc     a, 0                ; A:HL += k
mr_skip:
                dec     d
                jr      nz, mr_loop
                ret

bdos_seqread_body:                      ; [bdos_seqread, bsr_have) -> falls into bsr_have
                ; EOF once every file byte has been delivered (BYTESLEFT == 0).
                ld      hl, (BDOS_BYTESLEFT)        ; low word
                ld      de, (BDOS_BYTESLEFT + 2)    ; high word
                ld      a, h
                or      l
                or      d
                or      e
                jp      z, bsr_eof                  ; no bytes left -> EOF (jr->jp: relocated)
                jp      bsr_have        ; D-COPYSLOW S2: RDRND, its one caller, positioned
                                        ; the sector and RECIDX itself (rrnd_pos_hl); the
                                        ; refill for SEQREAD's own iterator is gone

bdos_create_body:                       ; [bdos_create, bdos_create_failpop) — ends in ret
                call    fcb_drv         ; D-DOSDRVBX (2026-12-02): the FCB's drive
                push    de              ; FCB across fat_mount
                call    fat_mount
                pop     hl              ; HL = FCB (pop leaves the flags alone)
                jp      c, bsw_err      ; A = $FF (D-DISKCARVE 2026-12-02: the shared `ld a,$FF / ret`)
                call    fcb_clear_tail  ; D-WRBLKSEEK: +16..31 := 0 (HL kept)
                push    hl
                inc     hl              ; HL = FCB+1 = 8.3 name
                call    fat_dir_create  ; find/make a dir slot, write the entry
                pop     hl              ; HL = FCB (pop leaves the flags alone)
                jp      c, bsw_err                  ; A = $FF
                call    fmake_fcb_fill  ; D-WRBLKSEEK (b): +20..21, +24, +25 as stock
                ; D-COPYSLOW S3 / S4: SEQWRITE derives its state per call (swr_pos) and
                ; there is no write mode, so neither wr_reset nor BDOS_WRMODE := 1 is
                ; here any more (nor the BDOS_SEQREC := 0 store: no user).
                xor     a                   ; A = $00 success
                ret


; --- MSX-DOS-1 kernel _GDATE entry: $553C ($4000 + $153C; M9 date slice) ----
; The kernel BDOS dispatcher ($D831; table $D8BE + 3*C) routes _GDATE ($2A) here
; after paging in the disk ROM via the $F368 hook. CF-3300 and C-BIOS are
; clock-less MSX1, so _GDATE returns the documented MSX-DOS-1 default date
; 1984-01-01 (a Sunday) -- a constant, NOT a reproduction of stock's stored
; day-count -> Y/M/D math. Return contract (observed black-box at the GDATE
; return $CC04): HL=year, D=month, E=day, A=day-of-week(0=Sun), BC=0, F=$44.
; `xor a` yields A=$00 and F=$44 (Z|P/V) exactly; the preceding loads do not
; disturb the flags. CLEAN-ROOM: documented default + black-box return contract;
; no stock bytes. $553C fell inside fac_loop_body; that body is relocated just
; below (label-referenced via fat.asm `jp fac_loop_body`; net-zero -- the tail
; `ds $5FE5 - $` absorbs the shift). See docs/tier2-gdate-spec.md.
; (moved here from runtime.asm by the D-DSKFMT defrag)
; (moved here from kernel.asm by the D-DSKFMT defrag)
; 🎯 D-DISKRUN mb.dsk (Joost 2026-10-27: "Start BASIC (NMS 1200)"): $5E10 IS PINNED.
; mb.dsk's boot code CALLs this fixed address in its step-5 call (scratchpad/mb_5e10.out,
; DE = $7368, HL = $E646 on both machines). On the VG-8020 + NMS 1200 it starts BASIC
; and AUTOEXEC.BAS runs, with no date question (scratchpad/mbtime_run.out: the banner
; at T6, AUTOEXEC.BAS's own `Illegal function call in 20` by T9); the CF-3300 hangs
; there. Here $5E10 was the middle of basent_body and the machine rebooted for ever.
; It is basent_body itself: under boot_call0's DOS_TRY mark that is the boot-loader
; restart ('B','D'), which skips the DOS boot and asks the date only when the disk has
; no AUTOEXEC.BAS -- mb.dsk has one. A pad, then the jump: no new behaviour.
; cr_copy1 / cr_copy2 -- D-WRBLKDIR's third part: fat_dir_update writes FWR_FIRST /
; FWR_BYTES (BDOS_WRFIRST / BDOS_WRBYTES), which still hold the LAST-WRITTEN file's
; values at a close -- so the closed FCB's (wrblk_fcbstate loaded them into
; FAT_FIRSTCLUS / FAT_FILESIZE) go there first. 🔴 Without it the first run gave ALT1
; ALT2's cluster (wrblkalt-acceptance). Split across two holes, for room; cr_copy1 is
; here since D-AUXIN, which needed $546E -- inside cr_copy1's old span -- for AUXIN.
; Entered only by `call` (cr_dir).
cr_copy1:
                call    wrblk_set_wrfirst   ; BDOS_WRFIRST := FAT_FIRSTCLUS (💰 FB-ROOM (2026-12-03), 3 B)
                jp      cr_copy2            ; disk/runtime.asm
; fdc_wp_chkrdy -- the write path's NOT READY test, CY / A = 2 or NC (MOVED here by D-DISKCARVE6 step 4 (2026-11-17)).
fdc_wp_chkrdy:
                ld      a, (FDC_STATUS)
                and     ST_NOTRDY
                ret     z
                ld      a, 2
                scf
                ret
; dpb_ptr -- HL = the mounted drive's DPB: drive A at (DPBLIST) ($F195), B 21 bytes above ($F1AA) --
; the CF-3300's two 21-byte DPBs (D-COPYSLOW 2.4b-1b, from its boot values). A = DSK_CURDRV, the drive
; the physical drive holds (0 A:, 1 B:) -- dsel_bdos / drv_select set it from the operation's drive. (Not
; DK_FCB_DRV: that is the FCB's numbering, 0 = default / 1 A: / 2 B:.) Trashes F, DE.
dpb_ptr:
                ld      hl, (DPBLIST)
                ld      a, (DSK_CURDRV)
                or      a
                ret     z
                ld      de, 21
                add     hl, de
                ret
; swr_grow -- 🔨 D-COPYSLOW 2.4b-2 S4: the record (FCB record R) ended past the file's bytes
; in its sector: the pad starts at its end (HL, BDOS_WRBUFLEN), and the size becomes
; (R + 1) * 128 (BDOS_WRBYTES, 3 bytes: a 720 KB disk; byte 3 stays the FCB's 0). Never
; called for a record inside the file, whose size stands (W1: 4 records, two rewritten,
; 512 B). Here for room (bdos_seqwrite_body's region had 4 B). Clobbers A, DE, HL.
swr_grow:
                ld      (BDOS_WRBUFLEN), hl
                call    swr_r
                inc     hl
                xor     a
                call    hl_shr1
                rra                         ; H:L:A = (R + 1) * 128
                ld      (BDOS_WRBYTES), a
                ld      (BDOS_WRBYTES + 1), hl
                ret
; (moved here from the $607B..$75A5 region by D-DISKCARVE, 2026-12-02 -- D-WPFILE (a) S4's room; this pad is entered by nothing: scratchpad/AE_dc_padwatch.out)
; dskio_verify -- D-VERIFYREAD (2026-11-26): with BDOS VERIFY on (VERIFY_F), read the sector just written back
; and hand its result to the write: the CF-3300 reads back every sector it writes under VERIFY ON (BDOSXE-style
; FDC log, scratchpad/AE_verify1.out: +9 READs to 9 WRITEs; its order WWW RRR, here W R per sector -- the
; count is what the gate scores). The data lands at $4000.. -- this ROM's own page, mapped during DSKIO, so
; the stores are dropped and no buffer is touched. Not measured: what the CF-3300 answers when the read-back
; FAILS (here: that read's error code, as the write's).
; CLEAN-ROOM: the published VERIFY function, the FDC's command register watched; no stock routine read.
; In: HL = the buffer + 512 (fdc_write_phys's). Out: Cy / A = the read's result; HL kept.
verify_body:                                ; BDOS $2E VERIFY ($55FF's and bdos_tab's): A = E, and
                ld      a, e                ; D-VERIFYREAD: E kept for DSKIO's write
                ld      (VERIFY_F), a
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/driver.asm (the $461D pad's region), for the room in front of $75A5.
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
; 📍 D-RECBIG (2026-11-04): rnd_loc and fac_mag moved here from the $5602..$5E10 fill, which the 32-bit record outgrew.
; rnd_loc -- D-LOC: the row's random record +33..36 := GP_RECNO (32 bits; out: DE
; = row+33). 🏗️ D-RECBIG (2026-11-04): LOC is the ROW's random record, where the
; CF-3300's FCB keeps it (+33 = 2 after `GET#1,2`), read UNSIGNED by main's LOC
; through H_CHIN op 8 (din_lofloc) and by D-RECAUTO's bare form (hdg_next). hk_dget
; sets it to n - 1 before the I/O and to n after it succeeds -- the CF-3300's rule
; (PUT #1,1E9: Disk full, LOC 999999999; PUT 5 then GET 9: Input past end, LOC 8).
; The record's own k = n - 1 is therefore what frnd_off reads during the I/O.
; IX = the row. Clobbers BC, HL.
rnd_loc:
                push    ix
                pop     hl
                ld      bc, 33
                add     hl, bc
                push    hl
                ex      de, hl
                ld      hl, GP_RECNO
                ld      c, 4
                ldir
                pop     de                  ; DE = row+33 (CF = 0: add's)
                ret
                ds      $553C - $, $00      ; pad to the canonical _GDATE entry
gdate_handler:
                jp      gdate_body          ; D-DOSDATE: the STORED date, not a constant
                ; --- MSX-DOS-1 kernel _SDATE entry: $5552 (D-DOSDATE, 2026-10-01) ------
                ; Measured, not assumed: the first page-1 PC during SDATE on ours is
                ; $5552 (scratchpad/sdatemem.out). It was zero padding here, so ours
                ; NOP-slid into the pinned `jp gtime_body` at $55DB and returned A = 0
                ; for every date, valid or not.
; 📍 D-LOADRUN (2026-11-06): MOVED HERE from the $782B..$7F7C region, which LOAD's
; hdl_run outgrew by 48 B; entered only by call / jp, so it can live in any hole.
; install_f365 — copies f365_iord_tmpl to the fixed address $F365. Lives in the
; free tail (no budget limit) and is reached by a single 3-byte `call` from
; build_resident's cramped pre-$41FD path (see init.asm) instead of inlining the
; ld/ld/ld/ldir sequence there, which overflows that region's canonical-address
; budget (M15 §7.1/§7.2: verified — an inline second copy there makes 3-pass/
; symbol-table assembly silently emit an empty object file, no error printed).
install_f365:
                ld      hl, f365_iord_tmpl
                ld      de, F365_STUB
; ldir3 -- (HL..) -> (DE..), 3 bytes: install_f365's tail (the template IS 3 bytes: asserted at
; f365_iord_end), and k47b2_body's RR copy (D-FOREIGNBASIC step 1a, 2026-12-04: 2 B)
ldir3:
                ld      bc, f365_iord_end - f365_iord_tmpl
                ldir
                ret
; (💰 FB-ROOM (2026-12-03): setdta_cache_body is dpp_set's label now -- the same `ld (DOS_DTAPTR),de / ret`, 5 B.)
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $77B8 pad's region), for the room in front of $75A5.
; fmt_bkey -- CALL FORMAT's key, through main's CHGET (MOVED here by D-DISKCARVE6 step 4 (2026-11-17)).
fmt_bkey:
                ld      ix,chget_getbyte
                jp      calbak
                ds      $5552 - $, $00
k_5552:         jp      sdate_body
; (D-BDOSFCB stage C, 2026-11-10: bb_delete / bb_rename / bb_name11, the $F37D BDOS's
; own DELETE and RENAME, are gone -- bdos_tab sends $13 / $17 to the kernel's fdel_body
; and fren_wild, which take the same DE = FCB and match every entry as the CF-3300:
; a '?' in RENAME's new name keeps the entry's own byte, where bb_rename copied it.)

; --- MSX-DOS-1 kernel GTIME/STIME/VERIFY entries: $55DB/$55E6/$55FF (M22a) ----
; While processing BDOS GTIME ($2C) / STIME ($2D) / VERIFY ($2E) the relocated
; kernel CALLs these page-1 disk-ROM entries. All three fell inside the
; fdc_entloop_body/fdc_useslot_body span (now relocated above): STIME executed
; FDC-flavored retry-loop code (wrong exit registers), and GTIME's walk ended in
; a WARM BOOT — killing whatever program was running (the M22a root cause;
; tier2-m22-cpmver-spec.md §4.2). Bodies (gtime_body/stime_body/verify_body,
; free tail) reproduce the pinned oracle contracts (§5.1); none clear $F306 —
; every exit HL is the kernel's own H:=B,L:=A mirror (§5.2, the M20 rule
; inverted for this tier).
; CLEAN-ROOM: published GTIME/STIME/VERIFY contracts (map.grauw.nl, MSX2 TH
; §BDOS) + the black-box-pinned oracle register buffer; no stock CODE decoded.
; 📍 D-RECBIG (2026-11-04): frnd_off and rnd_tab, out of the $5602..$5E10 fill.
; frnd_off -- A:HL := k * GP_RECLEN, k the row's +33..36 (= n - 1 during the I/O,
; rnd_loc); CF = 1 when the product passes 2^24. k's low word goes through
; mul_reclen (exact: < 2^24); its third byte adds k2 * reclen into A, which must
; not carry. IX = the row. Clobbers BC, DE.
frnd_off:
                ld      a, (ix+36)
                or      a
                scf
                ret     nz                  ; k >= 2^24
                call    get_rr
                call    mul_reclen          ; A:HL = k[0..15] * reclen
                ld      b, (ix+35)
                inc     b
                dec     b
                ret     z                   ; k < 2^16: done (CF = 0, mul_reclen's)
                ld      de, (GP_RECLEN)
                dec     d
                scf
                ret     z                   ; reclen 256 and k >= 2^16: past 2^24
fof_add:
                add     a, e
                ret     c                   ; past 2^24
                djnz    fof_add
                ret                         ; CF = 0

; rnd_tab -- HL = DE + 2*A. Clobbers A.
rnd_tab:
                add     a, a
                ld      l, a
                ld      h, 0
                add     hl, de
                ret

; choice_txt -- CHOICE's menu (disk/driver.asm `choice`): the CF-3300's text, 82 bytes
; with the $00. D-DSKFMT, 2026-11-10. The CR LF in front is fmt_dlg's, after the drive echo (choice_txt - 2):
; the CF-3300 leaves a blank line there (D-FOREIGNBASIC slice C, scratchpad/AE_sliceC_fmtrow.out).
                db      13, 10
choice_txt:
                db      13, 10, "1 - 1 side"
                db      13, 10, "2 - 2 sides"
                db      13, 10, "3 - 1 side, double track"
                db      13, 10, "4 - 2 sides,double track"
                db      13, 10, 13, 10, 0
; (srd_size0 -- D-BDOSUNOP's "a size of 0 is end of file" for SEQREAD -- went with
; D-COPYSLOW S2: srd_pos's "R x 128 >= size" test answers it, and a size of 0 with it.)
; dta_rec_w -- D-WPFILE (a) S4: WRSEQ's record copy. A record that starts a NEW sector (no bytes of it buffered:
; BDOS_WRBUFLEN 0, so bsw read nothing) writes the held sector first -- the CF-3300's call at that WRSEQ. HL kept.
dta_rec_w:
                push    hl
                ld      hl, (BDOS_WRBUFLEN)
                ld      a, h
                or      l
                call    z, dbuf_flush
                pop     hl
                jp      dta_rec
                ds      $55DB - $, $00  ; pad up to the pinned $55DB GTIME entry (M22a)
k_55DB:
                jp      gtime_body      ; $55DB: BDOS $2C GTIME canonical entry (M22a)
; 📍 FB-ROOM (2026-12-03): moved here from disk/driver.asm (the $4462 pad's region), for the room in front of $75A5.
; hl_x128 / hl_x32 -- HL := HL x 128 / x 32 (MOVED here by D-DISKCARVE6, 2026-11-17).
hl_x128:
                add     hl, hl
                add     hl, hl
hl_x32:
                add     hl, hl
                add     hl, hl
                add     hl, hl
                add     hl, hl
                add     hl, hl
                ret
                ds      $55E6 - $, $00  ; pad up to the pinned $55E6 STIME entry (M22a)
k_55E6:
                jp      stime_body      ; $55E6: BDOS $2D STIME canonical entry (M22a)
; 📍 D-COPYALL (2026-11-06): MOVED HERE from the $5602..$5E10 fill, which COPY's
; every-match walk outgrew by 56 B; entered only by call / jp, so it can live
; in any hole.
; dout_row -- A = channel (1..6) -> HL = its FCB slot. Clobbers A, DE.
; 🔁 D-COPYSLOW step 1b (2026-11-28, scratchpad/AE_bfiles_u1.out / AE_bfiles_u2.out): the CF-3300's SIX 37-byte FCB
; slots, slot n = (the disk claim) + 62 + 37*(n-1) -- $DEB5.. on a plain boot, $E4CB.. with CTRL held, both measured;
; the slot IS the file number. The 50 B rows of DSK_ENGTAB (TXTMAX-based, 15 of them) are gone.
; (💰 FB-ROOM (2026-12-03): dout_row is dout_row_b's label now, disk/fat.asm; it was a lone `jp` there, 3 B.)
; verify_body -- BDOS $2E VERIFY (M22a): A = E. Moved here from disk/runtime.asm's
; $782B..$7F7C region (D-DISKCARVE, 2026-11-07); this pad was empty and never
; entered (scratchpad/padwatch_4ede.out).
; (verify_body moved in front of $75A5 by D-VERIFYREAD: it keeps the flag now, and this pad was full)
; (wrseq_body_write moved here by D-RNDFCB from the $7F7C region; entered only by
; driver.asm wrseq_body's `jp nz`.)
; (moved here from runtime.asm by the D-DSKFMT defrag)
cr_copy2:                                   ; (cr_copy1's second half, disk/kernel.asm)
                ld      hl, FAT_FILESIZE
                call    to_wrbytes
                jp      fat_dir_patch       ; D-WPFILE (b): patch only -- close_read writes once (fdu_write)
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $553C pad's region), for the room in front of $75A5.
; dpb_copy -- getdpb's tail (D-COPYSLOW 2.4b-1b): the mounted drive's DPB +1 .. +18 into the caller's
; DE = its DPB +1; Cy = 0. Here for room (getdpb's region had 9 B).
dpb_copy:
                push    de                  ; dpb_ptr trashes DE on drive B (test_getdpb caught it)
                call    dpb_ptr             ; HL = the mounted drive's DPB
                pop     de
                inc     hl                  ; +1 .. +18: media through the first root sector
                ld      bc, 18
                ldir
                or      a                   ; Cy = 0 success
                ret
                ds      $55FF - $, $00  ; pad up to the pinned $55FF VERIFY entry (M22a)
k_55FF:
                jp      verify_body     ; $55FF: BDOS $2E VERIFY canonical entry (M22a)

; ===== Tier-2: COMMAND.COM-load kernel entries — veneer scaffold (milestone 3a) =====
; The relocated MSX-DOS-1 kernel + COMMAND.COM call back into ~21 disk-ROM entry
; points at fixed page-1 addresses (the de-facto-standard shared-kernel ABI;
; spec-diskrom-kernel.md §5). zerobas exposes each as a 3-byte `jp k_XXXX` veneer
; at its canonical address, with the contract body in this free-tail region.
; This 3a pass places the FIVE free-region entries (no relocation needed); $402D
; (in the $4022-$402F pad) is the sixth non-colliding entry, wired above. Bodies
; are register-preserving stubs for now — our ROM does not yet reach the
; COMMAND.COM-load phase — so this scaffold changes no current behaviour; the 14
; entries that collide with active code arrive in the 3b relocation pass, and
; milestone 4 fills each contract. CLEAN-ROOM: exposing ABI entry points + own
; contract code, never shared-kernel bytes — same legitimacy class as the $4010
; BIOS jump table. Veneer safety confirmed by disk_probe_dosboot_veneer.py.
; --- hk_mki: MKI$'s float coercion (D-MKIRANGE; own code, spec-basic-mksd.md) ---
; Sources: the MK$ contract of docs/spec-basic-mksd.md; the DAC float layout as
; documented in the MSX2 Technical Handbook's Math-Pack section; the range and
; truncation rules are black-box CF-3300 oracle readings. Our own code.
; MKI$ packs main's DE, which `eval` leaves as the argument truncated to 16 bits
; -- right for an INTEGER, and wrong at the edges for a FLOAT: `MKI$(32768)` gave
; -32768 here and Overflow on the CF-3300, `MKI$(-32769)` 32767 against Overflow,
; and `MKI$(-32768.4)` 32767 against -32768 (scratchpad/mkirange_run.out). The
; reference TRUNCATES toward zero (1.5 -> 1, -1.5 -> -1, measured to agree) and
; overflows outside -32768..32767. So for a float this recomputes the value from
; FAC's BCD digits (sign|exp-64, then two digits a byte, high nibble first) and
; stores it over main's DE in STRSCR+1; out of range defers Overflow through
; FPERR (1 -> ERR 6), first error wins, as every other factor refusal does.
; Everything crosses in RAM (hk_mkfloat's ABI). 📍 In the $5602 fill: the tail
; is full.
hk_mki:
                ld      a,(FACTYP)
                cp      2
                jr      z,hkmi_done         ; an INTEGER: main's DE is already right
                call    fac_mag             ; HL = |x| truncated, CF = past 65535
                jr      c,hkmi_ovf
                ld      a,(FAC)
                rla                         ; CF = the sign
                jr      c,hkmi_neg
                bit     7,h                 ; positive: at most 32767
                jr      nz,hkmi_ovf
                jr      hkmi_store
hkmi_neg:
                xor     a                   ; HL = -HL
                sub     l
                ld      l,a
                sbc     a,a
                sub     h
                ld      h,a                 ; (A = H)
                ; negative: magnitude at most 32768. D-DISKREREAD (2026-11-26):
                ; negate FIRST, then check -- |x| 1..32768 is $FFFF..$8000 (bit 15
                ; set), 0 stays 0, 32769..65535 is $7FFF..$0001: overflow; 4 B
                bit     7,h
                jr      nz,hkmi_store
                or      l
                jr      nz,hkmi_ovf
hkmi_store:
                ld      (STRSCR+1),hl       ; low byte then high: MKI$'s packed form
hkmi_done:
                scf                         ; claimed
                ret
hkmi_ovf:
                ld      hl,FPERR            ; (HL: hkmi_zero loads it; 1 B)
                ld      a,(hl)
                or      a
                jr      nz,hkmi_zero        ; an earlier error wins
                inc     a
                ld      (hl),a              ; 1 = Overflow -> ERR 6, deferred
hkmi_zero:
                ld      hl,0
                jr      hkmi_store

; fac_mag32 -- DE:HL = |FAC| TRUNCATED toward zero, for a FLOAT FAC: the integer
; digits of FAC's BCD (sign|exp-64, then two digits a byte, high nibble first).
; CF = 1 when the magnitude passes 2^32 - 1 (11+ integer digits, or a carry out
; of DE:HL*10+d); |x| < 1 (zero included) is 0, CF = 0. Split out of hk_mki
; (D-RECBIG, 2026-11-04) and widened for GET / PUT's 32-bit record number
; (rnd_parse; the CF-3300's record is 1 .. 2^32-1, measured 2026-11-04). The digit
; cursor lives in the ALTERNATE set (HL' the byte, C' the nibble, B' the count).
; Clobbers A, BC, BC', DE', HL'.
fac_mag32:
                ld      hl,0
                ld      d,h
                ld      e,l
                ld      a,(FAC)
                and     $7F
                sub     $41                 ; A = integer digits - 1
                ccf
                ret     nc                  ; |x| < 1 (zero included): 0, CF = 0
                cp      10
                ccf
                ret     c                   ; 11+ integer digits: out of range
                inc     a
                exx
                ld      b,a                 ; B' = digits to take
                ld      hl,FAC+1
                ld      c,0                 ; C' bit 0 clear = high nibble next
fmg_dig:
                ld      a,(hl)
                bit     0,c
                jr      nz,fmg_lo
                rrca
                rrca
                rrca
                rrca
                jr      fmg_nib
fmg_lo:
                inc     hl                  ; low nibble: this byte is done
fmg_nib:
                inc     c
                and     $0F
                exx
                push    de
                push    hl                  ; x
                add     hl,hl
                rl      e
                rl      d
                jr      c,fmg_ovf2
                add     hl,hl
                rl      e
                rl      d                   ; 4x
                jr      c,fmg_ovf2
                pop     bc
                add     hl,bc
                ex      de,hl
                pop     bc
                adc     hl,bc
                ex      de,hl               ; 5x
                jr      c,fmg_ovf
                add     hl,hl
                rl      e
                rl      d                   ; 10x
                jr      c,fmg_ovf
                ld      c,a
                ld      b,0
                add     hl,bc               ; + the digit
                jr      nc,fmg_next
                inc     de
                ld      a,d
                or      e
                jr      z,fmg_ovf           ; a carry out of the top
fmg_next:
                exx
                djnz    fmg_dig
                exx                         ; CF = 0: `jr nc` / `or e` on both ways in (1 B)
                ret
fmg_ovf2:
                pop     bc
                pop     bc                  ; x, discarded
fmg_ovf:
                scf
                ret

; --- hkc_body: COPY's sector loop, IN THIS ROM ------------------------------
; 📍 SITED IN THE $5602..$5FE4 FILL with hkc_resolve (D-DSKFLOCAL, 2026-09-29):
; the tail after runtime.asm is full, and fat_count_free's local body needed
; its room. Entered by hk_copy's absolute `call`, so it can live anywhere.
; D-COPYLOCAL (disk/docs/spec-diskcode-eviction.md §6.6az). The `tnt_copy` body
; verbatim, less its DISKOP_STATUS store; every routine it calls was ALREADY in
; this assembly (basic/fat-prim-body.inc, included above), and every write-cursor
; cell it uses -- FWR_SECIDX / FWR_CLUS / FWR_FIRST / FWR_BYTES / FWR_BUFLEN --
; was already declared disk-local in disk/equates.inc. Only COPY's own three
; cells had to be published.
; Sources: our own FAT12 engine and our own COPY semantics (basic/PROVENANCE.md
; §COPY, docs/spec-basic-copy.md §3); the refusals are black-box readings on the
; CF-3300, not decoded code.
;
;   in : COPY_SRC = the source 8.3 name, DISK_FCB_NAME = the destination
;   out: A = 0 source not found (ERR 53) / 1 copied / 2 mount, full or I-O
;        (load_error) / 3 refused (ERR 5)
;
; The order is forced and each step says by what: mount; hand a wildcard source
; to hkc_resolve, which runs this same path once per match (D-COPYALL; it used
; to be refused with ERR 5); refuse a self-copy (measured, ERR 5); `fat_find`
; the SOURCE FIRST --
; it records the entry location in FWR_DIRSEC/FWR_DIROFF, which the destination's
; create must own afterwards -- and stash its first cluster and size, because the
; destination's delete and create clobber FAT_FIRSTCLUS/FAT_FILESIZE through
; fat_find; delete an old destination (the reference overwrites); create the new
; one and reset the write cursor exactly as fat_io_create does; reopen the
; source; then per sector read, clamp to what is left, and flush. The read
; iterator (FAT_CURCLUS/FAT_CLUSSEC) and the write cursor (FWR_*) are disjoint
; cells; FAT_DBUF is the one shared buffer and that is the point.
; 🔴 `FAT_DBUF`, NOT `FSECTOR_BUF`: the sub-ROM body's comment named the
; per-ROM spelling, which in THIS ROM is main's buffer at $E5C0 rather than ours
; at $E2A0 (§6.6c) -- one address since D-BUFMERGE, the spelling stays neutral.
; The primitives themselves are already neutral (§6.6ax).
hkc_body:
                call    fat_mount
                jp      c,hkc_io            ; A = 2
                ; 🟢 D-COPYWILD (2026-09-28): a '?' SOURCE is RESOLVED, no longer
                ; refused. Measured on the CF-3300 (scratchpad/copywild_run6.out):
                ; ONE match copies (`A1.*` / `A1.T?T`), NO match is 53.
                ; 🟢 D-COPYALL (2026-11-06, Joost: "copy every match like the
                ; reference"): two or more copy EVERY match -- hkc_resolve walks the
                ; directory live (scratchpad/copymulti_run1..4.out). The old line here
                ; said "the reference never returns there"; it did, ~10 s later, and
                ; the probe had stopped looking at 8 s.
                ld      hl,COPY_SRC
                ld      b,11
hkc_wild:       ld      a,(hl)
                cp      '?'                 ; pdfcb turns '*' into '?'s too
                jp      z,hkc_resolve
                inc     hl
                djnz    hkc_wild
hkc_fill:
                ; ...and every '?' in the DESTINATION takes the source's character
                ; at that position -- the CF-3300 does it for a PLAIN source too:
                ; `COPY "A1.TXT" TO "H?.TXT"` makes H1.TXT, where this made a file
                ; literally named `H?.TXT` (copywild_run6.out s_plainq).
                ld      hl,COPY_SRC
                ld      de,DISK_FCB_NAME
                ld      b,11
hkc_df:         ld      a,(de)
                cp      '?'
                jr      nz,hkc_dk
                ld      a,(hl)
                ld      (de),a
hkc_dk:         inc     hl
                inc     de
                djnz    hkc_df
                ld      b,11                ; D-DISKREREAD (2026-11-26): compare BACKWARDS
                                            ; from where hkc_df left HL / DE (+11 each) --
                                            ; "all 11 equal" has no order; 6 B
hkc_same:       dec     hl
                dec     de
                ld      a,(de)              ; CASE-FOLDED (OPEN twice, 2026-10-28): the
                call    toupper_cmp
                jr      nz,hkc_differ
                djnz    hkc_same
                jp      hkc_ill             ; all 11 bytes equal: a self-copy
hkc_differ:     ld      hl,COPY_SRC
                call    fat_find
                jp      c,hkc_nf            ; A = 0
                ld      de,22               ; D-COPYDATE: keep the SOURCE's time/date
                add     hl,de               ; (+22..25) for the destination
                ld      de,COPY_STAMP
                call    copy4               ; (its ldir leaves B = 0)
                ld      hl,FAT_FIRSTCLUS    ; D-DISKREREAD (2026-11-26): first cluster +
                ld      de,COPY_CLUS        ; 32-bit size in ONE block copy (both pairs
                ld      c,6                 ; are 2 + 4 contiguous -- guarded below),
                ldir                        ; not three word copies; 8 B
    IF (FAT_FILESIZE - FAT_FIRSTCLUS - 2) or (COPY_LEFT - COPY_CLUS - 2)
                db      HKC_BLOCK_COPY_NEEDS_CLUS_THEN_SIZE_CONTIGUOUS
    ENDIF
                call    fat_delete          ; an old destination; Cy = 1 "none" is fine
                ld      hl,DISK_FCB_NAME
                call    fat_dir_create
                jp      c,hkc_io
                call    wr_reset            ; D-WRRESET (+ FWR_BUFLEN := 0: a fresh destination)
                ld      hl,(COPY_CLUS)
                ld      (FAT_FIRSTCLUS),hl
                call    fat_open
hkc_loop:
                ld      hl,(COPY_LEFT)
                ld      a,(COPY_LEFT+2)
                or      h
                or      l
                jr      z,hkc_fin
                call    fat_read_file_sector    ; -> FAT_DBUF
                jr      c,hkc_fin           ; chain ended before the size did:
                                            ; stamp what arrived
                ld      de,512
                ld      hl,(COPY_LEFT)
                ld      a,(COPY_LEFT+2)
                or      a
                jr      nz,hkc_n            ; >= 65536 left: a whole sector
                or      a
                sbc     hl,de
                jr      nc,hkc_n            ; >= 512 left: a whole sector
                ld      de,(COPY_LEFT)      ; the tail: n = left
hkc_n:          ld      (FWR_BUFLEN),de
                ld      hl,(COPY_LEFT)      ; left -= n
                or      a
                sbc     hl,de
                ld      (COPY_LEFT),hl
                jr      nc,hkc_nb
                ld      hl,COPY_LEFT+2
                dec     (hl)
hkc_nb:         ld      hl,(FWR_BYTES)      ; FWR_BYTES += n
                add     hl,de
                ld      (FWR_BYTES),hl
                jr      nc,hkc_fl
                ld      hl,FWR_BYTES+2
                inc     (hl)
hkc_fl:         call    fat_flush_data_sector   ; allocates/extends, writes FAT_DBUF
                jp      c,hkc_io
                jr      hkc_loop
hkc_fin:        call    fat_dir_update      ; true size + first cluster
                jp      c,hkc_io
                ; 🔴 D-COPYDATE (2026-10-01): the CF-3300's COPY carries the SOURCE's
                ; time/date to the destination (disk_probe_savedate.py: a source dated
                ; 0 copies as 0), where fat_dir_update just stamped 0821h. Patch the
                ; entry in the buffer fat_dir_update wrote, and write it once more.
                ld      hl,(FWR_DIROFF)
                ld      de,FAT_MBUF+22
                add     hl,de
                ex      de,hl               ; DE -> the entry's +22
                ld      hl,COPY_STAMP
                call    copy4
                ld      de,(FWR_DIRSEC)
                ld      hl,FAT_MBUF
                call    write_sector
                jp      c,hkc_io
bsr_eof:                                    ; (SEQREAD's end-of-file, disk/driver.asm -- 💰 FB-ROOM (2026-12-03))
                ld      a,1                 ; copied
                ret

; hkc_resolve -- D-COPYALL (2026-11-06): copy EVERY root entry the '?' source
; matches, the way the CF-3300 does (scratchpad/copymulti_run1..4.out, Fable
; agent, 30 cases; Joost's ruling of the same day). The reference walks the root
; directory in slot order and copies each match through the ordinary one-file
; path; the walk is LIVE, so a destination appended AFTER the cursor is visited
; again, and when its name also matches the source pattern the per-position fill
; maps it onto itself -- the self-copy refusal, `Illegal function call`, AFTER
; every real copy (`*.BAS` -> `Z.BAS`, `*.*` -> `N*.*`). A destination that lands
; in a freed slot BEFORE the cursor is never revisited and the same statement
; ends without an error (copymulti_run4.out sm_slot). Both fall out of this walk
; with no special case: it re-reads the directory from the top after each copy
; and takes the first match at or after `next`.
; No new RAM: the two patterns, the cursor and the found flag live in a 24-byte
; frame on the stack for the length of the statement.
;   frame +0..10 the source pattern, +11..21 the destination pattern (as typed,
;   restored before each copy: hkc_fill fills it in place), +22 next slot, +23 1
;   once anything matched (0 at the end -> 53, A = 0).
; Out (to hk_copy, via the frame-freeing ret): A = 0 no match / 1 all copied /
; 2 mount, full or I-O / 3 refused (ERR 5) -- hkc_body's own contract.
; 📍 SITED IN THE $5602..$5FE4 FILL, not beside hkc_body: the tail region after
; runtime.asm reached the ROM's end with D-NOASTO (an empty disk.rom), and code
; placed above `ds $5FE5 - $` shifts nothing downstream. Entered by `jp`, so it
; returns straight to hkc_body's caller.
hkc_resolve:
                ld      hl,-24
                add     hl,sp
                ld      sp,hl               ; SP = the frame
                ex      de,hl
                ld      hl,COPY_SRC
                call    ldir_11
                ld      hl,DISK_FCB_NAME
                call    ldir_11             ; +11: the destination pattern
                xor     a
                ld      (de),a              ; +22: next slot = 0
                inc     de
                ld      (de),a              ; +23: nothing matched yet
hkm_walk:       call    fat_dir_start       ; DIRSEC / DIRREM: the whole root
                ld      c,0                 ; C = the slot index of HL's entry
hkm_sec:        call    dirrem_z
                jr      z,hkm_end           ; every root sector scanned
                push    bc
                ld      de,(FAT_DIRSEC)
                call    rs_dbuf
                pop     bc
                jr      c,hkm_io
                ld      hl,FAT_DBUF
                ld      b,16                ; 512 / 32 entries per sector
hkm_ent:        ld      a,(hl)
                or      a
                jr      z,hkm_end           ; $00 = end of directory
                cp      $E5
                jr      z,hkm_next          ; deleted entry
                push    hl
                ld      hl,22+2             ; frame +22, past the pushed HL
                add     hl,sp
                ld      a,c
                cp      (hl)
                pop     hl
                jr      c,hkm_next          ; before the cursor: already visited
                push    bc
                push    hl
                ld      hl,4                ; the frame, past BC and HL
                add     hl,sp
                ex      de,hl               ; DE = the source pattern
                pop     hl
                push    hl
                call    name_cmp            ; trashes A, BC, DE, HL
                ld      a,(hl)              ; on a MATCH name_cmp has walked all 11
                pop     hl                  ; bytes: HL = the attribute (+11); the
                pop     bc                  ; flags are name_cmp's
                jr      nz,hkm_next
                and     $18                 ; volume label / directory: skip
                jr      z,hkm_hit
hkm_next:       ld      de,32
                add     hl,de
                inc     c
                djnz    hkm_ent
                call    dir_nextsec         ; 💰 D-DISKCARVE6: FAT_DIRSEC += 1, FAT_DIRREM -= 1
                jr      hkm_sec
hkm_hit:        ld      a,c                 ; SP = the frame again
                inc     a
                push    hl
                ld      hl,22+2
                add     hl,sp
                ld      (hl),a              ; next = this slot + 1
                inc     hl
                ld      (hl),1              ; something matched
                pop     hl
                ld      de,COPY_SRC
                call    ldir_11
                ld      hl,11
                add     hl,sp
                ld      de,DISK_FCB_NAME
                call    ldir_11             ; the destination pattern, afresh (HL = SP+11 taken before the call)
                call    hkc_fill            ; ONE copy: A = 1 ok / 2 / 3 / 0
                dec     a
                jr      z,hkm_walk          ; copied: on from the next slot
                inc     a
                jr      hkm_out             ; the first failure ends the statement
hkm_io:         ld      a,2
                jr      hkm_out
hkm_end:        ld      hl,23
                add     hl,sp
                ld      a,(hl)              ; 1 = copied, 0 = no match -> 53
hkm_out:        ld      hl,24
                add     hl,sp
                ld      sp,hl               ; free the frame (A, flags aside, kept)
                ret


; close_read -- FCLOSE of a file written since FOPEN / FMAKE (D-CLOSESTAMP, 2026-10-01;
; D-COPYDATE, 2026-11-25). The CF-3300 writes the FCB's OWN date and time (+20 / +22)
; into the entry at FCLOSE, and every write stamps the current date into the FCB first
; (probes/bios/spec/xbfile5.asm, scratchpad/XB5_cf.out: a date poked AFTER the write
; reaches the entry, one poked BEFORE it is overwritten by the write, an unwritten close
; writes nothing). So a plain write still dates the file today (D-CLOSESTAMP: FIXD.TXT,
; dated 0, FOPEN + WRRND + FCLOSE reads 0821h, probes/disk/disk_probe_dosdate.py), and
; COMMAND.COM's COPY -- which sets the source's date in the FCB after its last write --
; keeps it. The FCB says whether a write happened (+24's 40h cleared, fcb_mark_written).
; cr_chkdir has just written the entry's size and first cluster through fat_dir_update,
; whose sector is still in FAT_MBUF at FWR_DIROFF: the FCB's time and date go there and
; the sector goes back (fdir_wrback). One exit for all three ends, A := 0 - carry: the
; `add hl, de` of 24 to an FCB address leaves the carry clear for "not written", and
; cr_chkdir's failure and fdir_wrback's I/O error both come with it set.
;   in: DE = the FCB; out: A = $00 ok / $FF I/O error
close_read:
                ld      hl, 24
                add     hl, de              ; Cy = 0
                bit     6, (hl)
                jr      nz, cr_end          ; not written since FOPEN: nothing to do (A 0)
                call    cr_chkdir_f         ; D-BDOSUNOP: the entry must carry the FCB's name (D-WPFILE (a) S4:
                                            ; the held WRSEQ sector goes out first);
                                            ; then D-WRBLKDIR's size + first cluster; HL = +25
                jr      c, cr_end           ; (A $FF)
                dec     hl
                dec     hl
                dec     hl                  ; HL = the FCB + 22 (its time)
                ex      de, hl
                ld      hl, (FWR_DIROFF)
                ld      bc, FAT_MBUF + 22
                add     hl, bc              ; HL = the entry + 22 (its time)
                ex      de, hl
                call    ldi2                ; entry +22..23 := FCB +22..23, the time
                dec     hl
                dec     hl
                dec     hl
                dec     hl                  ; HL = the FCB + 20
                call    ldi2                ; entry +24..25 := FCB +20..21, the date
                call    fdu_write           ; D-WPFILE (b): the ONE entry write, then the FAT; Cy = an I/O error
cr_end:
                sbc     a, a                ; A = $00, or $FF with the carry
                ret

