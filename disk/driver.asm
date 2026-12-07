; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm (build with `pasmo -I disk`).
; The sector engine and the BDOS front door. dskio is the sector read/write
; engine behind the $4010 entry (the DSKIO register contract is documented at
; its label); fdc_read_phys, fdc_write_phys and the fdc_cmd / fdc_wait_ready /
; fdc_settle helpers drive the WD2793 FDC. bdos_entry is the BDOS dispatcher
; (it hands the function number to bdos_tab in kernel.asm), with dta_init and
; dta_set for the DTA cells. calbak is the one inter-slot call back into the
; main ROM's page 1, and install_p1blit lays down the page-1 bounce for dskio.
; DSKCHG, GETDPB and DSKFMT are not here: see dskchg_body and dskfmt_body
; (kernel.asm), getdpb (fat.asm) and gdp_ext (runtime.asm).
; The ROM is laid out around pinned addresses, so this file also holds
; unrelated routines that were sited where they fit: a few BASIC hook handlers
; (hk_chout, hk_frnd, hk_ochk, hkn_stamp), the MSX-DOS kernel worker entries
; $456F and $461D, and block-read byte helpers.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- Disk entry-point handlers ---------------------------------------------

; dskio — physical sector read/write (disk-ROM entry +$10; also the H.DSKIO
; hook target). MSX2 TH disk ROM interface:
;   in:  Cy = 0 read / 1 write; A = drive; B = sector count; C = media byte;
;        DE = start logical sector; HL = transfer address
;   out: Cy = 0 ok; Cy = 1 error with A = error code, B = sectors not done
; Single-drive machine: the drive number is ignored (always drive A); the media
; byte sets the seating (D-SIDES, below). Both directions are implemented: read via fdc_read_phys, write via
; fdc_write_phys. See PROVENANCE.md §FDC / §DSKIO interface.
dskio:
                ; D-SIDES (2026-10-21): the MEDIA BYTE (C) decides the seating -- bit 0
                ; two sides, bit 1 eight sectors a track -- as on both references, which
                ; read a single-sided disk past its first tracks (bpbrule_p8f.out). A
                ; C below $F8 is not a media ID: our own FAT layer passes 0 for "the
                ; mounted disk's" (fat_geom_read records it), so the last one stays.
                push    af                  ; Cy = the direction
                ld      a, c
                cp      $F8
                jr      c, dskio_keep
                ld      (DSK_MEDIA), a
dskio_keep:
                ; 💰 D-DSKFMT carve 16: one setup for both directions (no `ld` touches
                ; the flags); a zero count leaves by the loop head's own test.
                ld      a, b
                ld      (FDC_CNT), a
                ld      (FDC_LSEC), de
                ld      (FDC_DEST), hl
                call    dbt_clr         ; D-COPYSLOW 2.4b-2 S1: any transfer -- either direction, any buffer --
                                        ; invalidates SEQREAD's data-buffer tag (A is dead until the pop)
                pop     af              ; Cy = the direction
                jr      c, dskio_write
                ; --- read path ---
dskio_next:
                call    dskio_head      ; count 0: leaves DSKIO; else C/D/E = CHS, HL = dest
                ld      a, d            ; D-DSKIOCYL (2026-11-26): a READ on a track past the drive's 80 answers
                cp      80              ; 2 (NOT READY) at once, as the CF-3300 -- sectors 1440 / 1500 / 2000 of
                jr      nc, dr_far      ; a 720 KB disk; $FFFF wraps in range on both (8-bit q). D-DSKIOCYLW
                                        ; (2026-12-03): a WRITE there goes on to the FDC -- 8, as the CF-3300's
                ; page-1 bounce: if destination in $4000-$7FFF (page 1 = our disk
                ; ROM under DOS) read into FAT_MBUF then blit to the real target
                ; with page 1 remapped to RAM (a3 §8.35 / p1_blit_tmpl below).
                ld      a, h
                and     $C0
                cp      $40             ; $4000-$7FFF: bit7=0, bit6=1
                jr      nz, dskio_rd    ; not page 1 -> direct path
                ld      (P1_DEST), hl   ; save real page-1 destination
                ld      hl, FAT_MBUF    ; D-WPFILE (a) S3: bounce through $EB95 -- $ED95 may hold a WRSEQ's
                ld      (FDC_DEST), hl  ; dirty sector (the CF-3300's RDABS leaves it); redirect FDC to the bounce
                call    fdc_read_phys
                jr      c, dskio_err
                call    fdc_di_save     ; a3 §8.36: mask across the page-1 blit too
                ld      hl, FAT_MBUF    ; D-P1RDBLK: P1_BLIT takes HL / DE / BC now
                ld      de, (P1_DEST)
                ld      bc, 512
                call    P1_BLIT         ; copy the bounce -> P1_DEST with page1=RAM
                call    fdc_io_done     ; restore caller IFF after the blit
                ld      hl, (P1_DEST)
                ld      de, 512
                add     hl, de
                jr      dr_bump         ; dskio_rd's tail (D-DSKIOCYLW's room, 2026-12-03: 3 B)
dskio_rd:
                call    fdc_read_phys
                jr      c, dskio_err
dr_bump:
                call    dskio_bump      ; HL = buf+512, advance for next sector
                jr      dskio_next
; dskio_head -- 💰 D-DISKREREAD (2026-11-26): both loop heads, once (6 B), and the
; old dskio_ok tail folded into dskio_err (7 B). Count left: C = sector, D = track,
; E = side (lsec_chs), HL = FDC_DEST, return. Count 0: DROP the loop's return and
; leave DSKIO through dskio_err with A = 0 and F from `or a` on 0 (Z, NC, PE) --
; there FDC_CNT = 0 gives B = 0, which is exactly what the old dskio_ok returned
; (mtoff's `xor a`, `ld b,0`, `or a`).
dskio_head:
                ld      a, (FDC_CNT)
                or      a
                jr      z, dh_none
                ld      hl, (FDC_LSEC)
                call    lsec_chs        ; C = sector, D = track, E = side (D-SIDES)
                ld      hl, (FDC_DEST)  ; (the track >= 80 test is the read path's: D-DSKIOCYLW)
                ret
dr_far:
                ld      a, 2            ; NOT READY, Cy: out through dskio_err like a failed transfer
                scf
                jr      dskio_err
dh_none:
                inc     sp
                inc     sp              ; drop the loop's return (flags kept): DSKIO ends
dskio_err:
                push    af              ; save error code + carry
                call    mtoff
                ld      a, (FDC_CNT)
                ld      b, a            ; B = sectors not transferred
                pop     af
                ret                     ; Cy still set, A = error code (dh_none: A = 0, NC)
; --- write path -------------------------------------------------------------
; Mirrors the read loop's structure exactly: loop the sector count, convert each
; logical sector -> CHS via lsec_chs, and call fdc_write_phys (the write twin of
; fdc_read_phys). Entered from dskio's shared setup (carve 16), Cy = 1.
dskio_write:
                call    dskio_head      ; count 0: leaves DSKIO; else C/D/E = CHS, HL = dest
                call    fdc_write_phys
                jr      c, dskio_err
                call    dskio_verify    ; D-VERIFYREAD: VERIFY on -> the sector read back; Cy its error
                jr      c, dskio_err
                call    dskio_bump      ; HL advanced by 512 on success
                jr      dskio_write

; fdc_read_phys — read one physical sector into (HL).
;   in:  D = track, E = side (0/1), C = sector (1..9), HL = buffer
;   out: Cy = 0 ok, HL advanced 512; Cy = 1 error, A = DSKIO error code
; Selects drive A + side + motor, then seeks and reads, retrying once via a
; restore if the first attempt fails (recovers a stale Track register).
fdc_read_phys:
                call    fdc_prep        ; DI, select, settle, two attempts (D-DISKCARVE2)
fdc_rp_attempt:
                call    fdc_seek        ; seek to target track
                ; issue read-sector and transfer the data
                ld      a, c
                ld      (FDC_SECTOR), a
                ld      hl, (FDC_DEST)  ; reload buffer start each attempt
                ld      a, CMD_READ
                ld      (FDC_STATUS), a
                call    fdc_read_data_body
                jr      nc, fdc_io_done ; success: Cy = 0, HL = buffer + 512
                ; failure: A = error code, Cy = 1
                call    fdc_again       ; last try: ends at fdc_io_done; else restored
                jr      fdc_rp_attempt

; 💰 D-DISKCARVE2 (2026-11-08): the three pieces fdc_read_phys and fdc_write_phys
; both carried, once. fdc_prep: interrupts masked (fdc_di_save), drive A + side
; (E bit 0) + motor, settle, FDC_TRY = 2. fdc_seek: seek to track D, wait.
; fdc_again: A / Cy = a failed attempt's result; with a try left, recalibrate and
; return (the caller re-attempts); on the last, DROP the caller's return and end
; the transfer through fdc_io_done with that result -- what the two tails did.
fdc_prep:
                call    fdc_di_save     ; mask interrupts across the transfer
                ld      a, CTRL_DRIVE_A + CTRL_MOTOR
                bit     0, e
                jr      z, fdc_pp_nos
                or      CTRL_SIDE
fdc_pp_nos:
                ld      (FDC_CTRL), a
                call    fdc_settle      ; motor spin-up / head settle
                ld      a, 2
                ld      (FDC_TRY), a    ; up to two attempts
                ld      hl, (JIFFY)     ; 🔴 D-DSKCHG: the clock DSKCHG reads -- every sector
                ld      (DSK_STAMP), hl ; command starts here (HL is free: both callers
                ret                     ; reload it from FDC_DEST)
fdc_again:
                push    af
                ld      a, (FDC_TRY)
                dec     a
                ld      (FDC_TRY), a
                jr      z, fdc_ag_last
                pop     af
                                            ; falls into fdc_restore: recalibrate; the caller retries
; fdc_restore — recalibrate the head to track 0 (Type I restore).
fdc_restore:
                ld      a, CMD_RESTORE
fdc_cmd:                                ; (fdc_seek's command store too)
                ld      (FDC_STATUS), a
                ; fall through to fdc_wait_ready

; fdc_wait_ready — wait for the WD2793 to finish (BUSY clear).
fdc_wait_ready:
                call    fdc_settle      ; let BUSY assert before polling
fdc_wr_loop:
                ld      a, (FDC_STATUS)
                bit     0, a            ; BUSY?
                jr      nz, fdc_wr_loop
                ret
fdc_ag_last:
                pop     af              ; the error code + carry
                inc     sp
                inc     sp              ; drop the caller's return: the transfer ends
fdc_io_done:
                push    af              ; preserve result (A error code + Cy)
                ld      a, (FDC_IFF)
                or      a
                jr      z, fdc_iod_x    ; caller had interrupts masked: leave masked
                ei                      ; restore the caller's enabled interrupts
fdc_iod_x:
                pop     af
                ret

; fdc_read_data — transfer 512 bytes of a read-sector command into (HL).
;   in:  HL = buffer; a READ command has just been written
;   out: Cy = 0 ok, HL += 512; Cy = 1 error with A = DSKIO error code
; Polled transfer: 512 = 2 x 256 (E = block counter, B = byte counter), so the
; sector (C) and track (D) registers survive for a possible retry.
; RELOCATED (M26, tier2-m26-spec.md): this 74-byte body used to live here
; in full, but 56 bytes in (the fdc_rd_n1/fdc_rd_n2 status-decode tail) it
; collided with the real kernel's canonical $17 FREN dispatch entry, $4392
; (confirmed via trace --resync: stock's real disk ROM jumps to its own
; FREN body from that exact address; ours fell through into this unrelated
; FDC code instead -- the same address-collision shape as M21's $4462 and
; M24's $456F). Only ONE caller (`call fdc_read_data` in fdc_rp_attempt
; above), self-contained, no external refs into its middle -- so it
; relocates cleanly. Real body now fdc_read_data_body (kernel.asm free
; tail); this span is net-zero pad with the fren_body veneer planted at
; the pinned offset so fdc_write_phys below stays at its exact address.
; (fdc_read_data -- a `jp fdc_read_data_body` veneer -- retired by D-DSKFMT carve 32: its callers jump there)
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
; (fname_ev -- the file-name expression through calbak into zerobas's fname_expr -- is gone: KILL, NAME, COPY and
; FILES take their names through fb_fname / fb_fstr, MS-BASIC's FRMEVL / FRESTR, D-FOREIGNBASIC step 3b.)
; 📍 FB-ROOM (2026-12-03): moved here from disk/init.asm (the $41EF pad's region), for the room in front of $75A5.
; page0_ram_out — restore the original page-0 mapping (BIOS ROM back in page 0).
page0_ram_out:
                ld      a, (BOOT_SV_SEC)
                call    sltt_set            ; $FFFF and its mirror (D-DISKMSX2HOST)
                ld      a, (BOOT_SV_A8)
                out     ($A8), a
; wa_stub — the no-op body for the $F368 segment-switch hooks (RET; see build_wa_table).
; D-DISKREREAD (2026-11-26): it is page0_ram_out's own RET (1 B) -- the slots need only
; *a* RET in this ROM. Keep this label on a bare `ret`.
wa_stub:
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $5C11 pad's region), for the room in front of $75A5.
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $5C11 pad's region), for the room in front of $75A5.
; 📍 FB-ROOM (2026-12-03): moved here from disk/runtime.asm (the $7F7C pad's region), for the room in front of $75A5.
                ds      $436C - $, $00      ; pad remainder up to the pinned canonical entry
k_436C:
                jp      fdel_body           ; $436C: BDOS $13 FDEL canonical entry (M26)
                                            ; (re-characterised 2026-07-03: this address used
                                            ; to sit mid-body inside fdc_read_data's OLD span;
                                            ; landing FREN's relocation above turned it into
                                            ; dead pad -- but before this fix, the un-wired
                                            ; FDEL call NOP-slid straight through into
                                            ; fren_body with FDEL's own FCB, corrupting the
                                            ; target directory entry. See tier2-m26-spec.md
                                            ; sec 2.2.)
; --- install_hook: write one 5-byte CALLF stub into a hook slot ---
; (MSX2 TH §2) The stub is `RST 30H ; slot byte ; addr-lo ; addr-hi ; RET`, as in all 35 hook
; slots of the CF-3300 (scratchpad/hookdiff_probe.py, docs/spec-basic-nodisk.md §5.2).
; in:  HL = hook address (a RAM cell in $FD9A..$FFE7); DE = target address in THIS ROM
; out: HL advanced past the stub. A = the slot byte (ibh_lp reloads it).
install_hook:
                ld      (hl), $F7           ; +0: RST 30h (CALLF)
                inc     hl
                ld      a, (HOOK_SLOT)      ; +1: this ROM's slot byte
                ld      (hl), a
                inc     hl
                call    st_de_inc           ; +2 / +3: the target (basic/fat-prim-body.inc)
                ld      (hl), $C9           ; +4: RET
                ret
; 📍 D-FOREIGNBASIC step 3b (2026-12-03): moved here from the $4C29 hole (disk/fat.asm), which KILL's parser needs.
; (sited in the $4C29 fill for room) dout_slot0 -- HL = slot 0, 37 B below channel 1's FCB slot: the disk claim + 62 - 37, the claim being HIMEM as
; this ROM set it -- CLAIM_D (GETWRK_AREA - N, so a foreign claim N moves it, as on the CF-3300) + the boot's
; offset, DISK_HIMEM's or, with one logical drive (DRVCNT 1: CTRL held at power-on), CTRL_HIMEM's. Clobbers A, DE.
dout_slot0:
                ld      hl, (CLAIM_D)
                ld      de, DISK_HIMEM - GETWRK_AREA + 62 - 37
                ld      a, (DRVCNT)
                dec     a
                jr      nz, dso_add
                ld      de, CTRL_HIMEM - GETWRK_AREA + 62 - 37
dso_add:
                add     hl, de
                ret
; 📍 D-FOREIGNBASIC step 1a (2026-12-04): moved here from the $501E..$504E region (kernel.asm), for the room in front of $75A5.
fmt_echo:
                ld      e,a
                jp      conout_emit_e
                ds      $4392 - $, $00      ; pad remainder up to the next canonical entry
k_4392:
                jp      fren_wild           ; $4392: BDOS $17 FREN canonical entry (M26; D-FRENWILD)
; (fdc_seek moved to disk/kernel.asm's $75A5 hole by D-COPYSLOW, 2026-11-27 -- entered only by `call`.)
; fcf_zero -- fat_count_free's DE := 0 exit (MOVED here by D-DISKCARVE6 step 4 (2026-11-17)).
fcf_zero:
                ld      de, 0
                ret
; (moved here from the $607B..$75A5 region by D-DISKCARVE, 2026-12-02 -- D-WPFILE (a) S4's room; this pad is entered by nothing: scratchpad/AE_dc_padwatch.out)
; (fat_wclus_x15 -- the free count's cluster * 3/2 -- went with its sector reads, D-COPYSLOW step 3 S1.)
; dta_put_cnt -- D-DISKROMHOST step 2b: the run it replaces stood at 2 sites (kernel.asm)
dta_put_cnt:
                call    dta_put             ; D-P1DOS: a page-1 DTA under MSX-DOS too
                ld      hl, (RDBLK_CNT)
                dec     hl
                ld      (RDBLK_CNT), hl
                ret
                ds      $43A4 - $, $00      ; net-zero: fdc_write_phys stays at $43A4

; fdc_write_phys — write one physical sector from (HL).
;   in:  D = track, E = side (0/1), C = sector (1..9), HL = buffer
;   out: Cy = 0 ok, HL advanced 512; Cy = 1 error, A = DSKIO error code
; The write twin of fdc_read_phys: selects drive A + side + motor, seeks to the
; target track, then issues the WD2793 Write Sector command (CMD_WRITE = $A0,
; single record) and feeds the 512-byte payload to the data register on DRQ.
; Retries once via a restore if the first attempt fails (recovers a stale Track
; register after a reset), exactly like the read path. A genuine write-protected
; disk is reported up front (no retry) by fdc_write_data's status check.
fdc_write_phys:
                call    fdc_prep        ; DI, select, settle, two attempts (D-DISKCARVE2)
fdc_wp_attempt:
                call    fdc_seek        ; seek to target track
                ; D-DISKERR (docs/spec-basic-diskerr.md): an EMPTY drive must fail a
                ; write the way it fails a read -- the seek's type-I status carries
                ; NOT READY; the body is in the kernel's corridor (this span has 7 B
                ; before the $4462 pin).
                call    fdc_wp_chkrdy   ; CY, A=2 when the drive is not ready
                jr      c, fdc_io_done
                ; issue write-sector and transfer the data
                ld      a, c
                ld      (FDC_SECTOR), a
                ld      hl, (FDC_DEST)  ; reload buffer start each attempt
                ld      a, CMD_WRITE
                ld      (FDC_STATUS), a
                call    fdc_write_data_body
                jp      nc, fdc_io_done ; success: Cy = 0, HL = buffer + 512
                ; failure: A = error code, Cy = 1
                ; 🔴 D-WPROTECT (2026-09-28): THIS WAS `cp 0`, AND IT CLEARED THE CARRY
                ; ON EVERY FAILED WRITE -- nothing is below 0, so `cp 0` always leaves
                ; Cy = 0. Write-protect (A = 0) left here "successful"; every other
                ; error was pushed below with that cleared carry and popped back at
                ; fdc_wp_fail2 as a success too. So no disk WRITE error ever reached
                ; BASIC: SAVE / BSAVE / OPEN FOR OUTPUT on a protected disk answered
                ; OK where the CF-3300 raises 68 (scratchpad/errkeep2_run3.out), and
                ; scratchpad/wptrace_probe.py saw ST_WP set after all 5 writes with
                ; dc_result reached at Cy = 0 every time. `inc a / dec a` tests
                ; A = 0 in the same 2 bytes and leaves Cy alone.
                inc     a
                dec     a               ; Z iff A = 0 (write protected); Cy KEPT
                jp      z, fdc_io_done
                call    fdc_again       ; last try: ends at fdc_io_done; else restored
                jr      fdc_wp_attempt
; (fdc_wp_fail -- a `jp fdc_io_done` veneer -- retired by D-DSKFMT carve 32: its callers jump there)

; fdc_write_data — transfer 512 bytes from (HL) to a write-sector command.
;   in:  HL = buffer; a WRITE command has just been written
;   out: Cy = 0 ok, HL += 512; Cy = 1 error with A = DSKIO error code
; Polled transfer, the exact write twin of fdc_read_data: 512 = 2 x 256
; (E = block counter, B = byte counter), so the sector (C) and track (D)
; registers survive for a possible retry. The WD2793 asserts DRQ when it is ready
; for the next data byte; the driver polls the status register at $7FB8 and writes
; each byte to the data register. After the last byte it polls for BUSY-clear and
; reads the result-phase status: bit 6 ($40) on a Type-II write is WRITE FAULT /
; write-protect -> DSKIO write-protected (code 0); RNF/CRC/LOST/NOTRDY map exactly
; as the read path does.  (WD2793 DS: Write Sector, status register Type II.)
; (fdc_write_data -- a `jp fdc_write_data_body` veneer -- retired by D-DSKFMT carve 32: its callers jump there)
                                            ; it waits for its first DRQ with interrupt
                                            ; windows (fdc_fdrq)


; fdc_settle — short busy-wait (~0.9 ms) for command latency / motor spin-up.
fdc_settle:
                push    bc
                ld      b, 0            ; 256 iterations
fdc_st_loop:
                djnz    fdc_st_loop
                pop     bc
                ret

; fdc_di_save/fdc_io_done/div9/dskchg/getdpb relocated to disk/fat.asm's free
; tail (M21a, disk/docs/tier2-m21-spec.md §5.3): $4462 — a byte inside the old
; fdc_di_save body — collided with the kernel's FOPEN dir-fill entry point
; (RC-1). Vacating this span lets a real veneer sit exactly at $4462; every
; caller of the moved routines resolves by symbol (grep-confirmed, §5.3), so
; no repoint is needed anywhere but here.
; drv_select's text (D-DSKIB, disk/kernel.asm): sited in this fill for room.
dsl_text_1:     db      "Insert diskette for drive ",0
dsl_text_2:     db      ":",13,10,"and strike a key when ready",0     ; D-SWAPCRLF: the wait comes BEFORE the CR LF
dsl_text_nl:    db      13,10,0
; 📍 D-COPYALL (2026-11-06): MOVED HERE from the $5602..$5E10 fill, which COPY's
; every-match walk outgrew by 56 B; entered only by call / jp, so it can live
; in any hole.
; hoc_dout -- hkk_open_check's arm for a DOUT_MODE channel B -- or, since S10.D,
; a RANDOM one, and since S10.C an INPUT one (the same FCB row): its name is the
; FCB's +1..11, no sector to read. CF=1 a match.
hoc_dout:
                push    bc
                ld      a, b
                call    dout_row
                inc     hl                  ; the FCB's name
                ld      de, DISK_FCB_NAME
                call    hoc_cmp             ; Z = it matches the pattern, CASE KEPT
                pop     bc
                scf
                ret     z
                jp      hoc_next
; (dc_unk moved in front of $7F7C, D-DSKCHGFF 2026-12-03: it grew)
; 🐌 D-WRBLKFAT (2026-11-08): WRBLK's chain extension (wroe_need_extend, disk/kernel.asm):
; the new cluster's EOC mark and the link from the previous cluster. D-WRBLKFAT deferred both
; and wrote the sector once per cluster (it was written after the mark AND after the link,
; scratchpad/fdclog7_1108.out: 4 FAT writes a cluster). 🔨 D-COPYSLOW step 3 S3 (2026-12-01):
; both only dirty the RAM image; the FAT goes out once, at the end of the WRBLK call
; (rrnd_finish -> img_flush), as the CF-3300's (M1). frl_defer / frl_flush / frl_xfail are gone.
;   out: HL = the new cluster; Cy = 1 disk full / I/O (A = the code)
wroe_ext:
                ld      hl, (WRBLK_PREVCLUS) ; Q4: from the chain's last cluster
                call    fat_alloc_cluster   ; HL = the new cluster, its EOC in the image
                ret     c
                ld      de, (WRBLK_PREVCLUS)
                ld      a, d
                or      e
                ret     z                   ; the file's first cluster: nothing to link (Cy = 0)
                push    hl
                ex      de, hl              ; HL = the previous cluster, DE = the new one
wroe_link:                                  ; (fac_claim's tail too, basic/fat-prim-body.inc)
                call    fat_write_fat_entry ; link it (in the image)
                pop     hl
                ret
; (moved here from the $607B..$75A5 region by D-DISKCARVE, 2026-12-02 -- D-WPFILE (a) S4's room; this pad is entered by nothing: scratchpad/AE_dc_padwatch.out)
; (seq_k_adv -- BDOS_SEQREC += 1 = K, then fcb_setrec -- and seq_k30 are gone, D-COPYSLOW
; S3 (2026-11-30): both write-backs set CR / EX := fcb_rec + 1 of their own FCB, and the
; writer's +30 comes from the sector it wrote (wfk_cache). BDOS_SEQREC has no user left.)
; fcb_setrec -- +32 CR := HL AND $7F, +12 EX := HL >> 7 (IX = the FCB; HL kept, A
; clobbered). D-COPYSLOW S2 / S3: SEQREAD's and SEQWRITE's write-backs call it with HL = R + 1.
fcb_setrec:
                ld      a, l
                and     $7F
                ld      (ix+32), a
                ld      a, l                ; D-DISKREREAD (2026-11-26): A = low byte of K >> 7 =
                rla                         ; H << 1 | L's bit 7, two rotates, not a 7-step shift
                ld      a, h                ; of a saved HL (HL kept; B no longer clobbered;
                rla                         ; neither caller tests a flag), 7 B
                ld      (ix+12), a
                ret
; div_hl_bc -- DE := HL / BC by subtraction (HL ends one BC past the remainder, Cy set);
; wrblk_shrink's. Clobbers A, BC, HL.
div_hl_bc:
                ld      de, 0
dhb_lp:
                or      a
                sbc     hl, bc
                ret     c
                inc     de
                jr      dhb_lp
; f83_chk -- CF = A is not allowed in a name: below $20, or one of fcbname-body.inc's bn_badchars.
f83_chk:
                cp      ' '
                ret     c
                push    bc
                push    hl
                ld      hl, f83_bad
                ld      bc, 10
                cpir
                pop     hl
                pop     bc
                scf
                ret     z
                or      a
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/pageenv.asm (the $41EF pad's region), for the room in front of $75A5.
                ds      $4462 - $, $00      ; pad to the collision point
                jp      fopen_fill_body     ; M21a: real FOPEN dir-fill (disk/fat.asm)
; dta_put -- store A at (RDBLK_DST) and advance it: the block reads' one store.
; 🔴 D-P1RDBLK / D-P1DOS (2026-10-22): a DTA in page 1 is RAM UNDER this ROM, and
; `ld (hl),a` wrote into the disk ROM -- the data was lost. starsh2's loader (through
; $F37D, scratchpad/starsh2_p1.out) and an MSX-DOS program of our own (through
; $0005, scratchpad/p1dta_run.out) both read to $4000: the CF-3300 has the record
; there, zerobas had $FF. A page-1 byte goes through P1_BLIT with page 1 = RAM.
; P1_DEST is dskio's bounce word, idle while a block read copies out of the buffer.
;   in: A = the byte   out: RDBLK_DST advanced   clobbers A, BC, DE, HL
dta_put:
                ld      hl, (RDBLK_DST)
                ld      c, a
                ld      a, h
                and     $C0
                cp      $40
                ld      a, c
                jr      nz, dp_plain        ; not page 1: a plain store
                ex      de, hl              ; DE = the destination
                call    blit1               ; D-DISKREREAD (2026-11-26): the shared
                                            ; one-byte P1_BLIT (bsr_have's) -- 9 B
                ex      de, hl              ; HL = past the destination
                jr      dp_done
dp_plain:
                ld      (hl), a
                inc     hl
dp_done:
                ld      (RDBLK_DST), hl
                ret
; install_p1blit -- D-P1RDBLK (2026-10-22): put P1_BLIT in page-3 RAM on EVERY host.
; It was installed only by install_resident, inside the $FF-gated block, so on the
; C-BIOS target any DSKIO into page 1 called whatever RAM held at P1_BLIT.
; 🔴 D-P1NONEXP (2026-12-03): AND THE BODY FOR THE SLOT -- p1_sel. One test picks the body and the patch: LDIR
; keeps Z. (27 B copied either way: p1n_tmpl's 23 and 4 that nothing runs.)
install_p1blit:
                call    p1_sel              ; HL = the body; Z: p1_blit_tmpl, else p1n_tmpl and A = its operand
                ld      de, P1_BLIT
                ld      bc, p1_blit_end - p1_blit_tmpl
                ldir
                jp      z, p1_patch         ; the expander's operand (D-DISKMSX2HOST)
                ld      (P1_BLIT + (p1n_flip - p1n_tmpl) + 1), a
                ret
; (boot_call0 moved to the kernel's old CALLF-handler hole, D-BOOTREGS.)
; (hdl_scan, D-LOADBASE's first-line scan, became D-LOADDIRECT's hdl_walk, now sub/loadwalk.asm.)
; (tok_payload left with the post-LOAD walk: sub/loadwalk.asm, D-FOREIGNBASIC step 3.)
; 📍 D-LOADRUN (2026-11-06): MOVED HERE from the $782B..$7F7C region, which LOAD's
; hdl_run outgrew by 48 B; entered only by call / jp, so it can live in any hole.
; fat_mount_tail — verbatim relocation of disk/fat.asm's fat_mount continuation
; (from the numFATs*secPerFAT multiply setup through the final `ret`,
; unchanged). Moved here only because the multiply's `ld hl,0` tail byte
; collided with the new $477D WRSEQ-worker canonical entry; reached solely by
; fat_mount's own `jp fat_mount_tail` fall-through (position-free, no
; external caller). The diversion point had to move one instruction earlier
; than the collision itself (to `ld b,a`) to leave enough room for the
; 3-byte veneer to land exactly at $477D (a 3-byte-for-3-byte swap at the
; collision point alone leaves zero slack).
; wrseq_body — MSX-DOS-1 kernel per-record sequential-I/O worker entry
; $477D's body. CORRECTED (M25, tier2-m24-fclose-multicluster-spec.md
; "UPDATE 2"): the RAM kernel CALLs $477D for EVERY sequential record
; access -- BOTH BDOS $15 WRSEQ *and* BDOS $14 RDSEQ share this ONE page-1
; entry (confirmed black-box via `callwatch --in-func 0x14`; no register at
; entry distinguishes direction -- BC/DE/HL/AF identical in shape between a
; genuine WRSEQ hit and a RDSEQ hit), so direction is read from OUR OWN
; BDOS_WRMODE cell instead: nonzero forwards to bdos_seqwrite (unchanged);
; zero forwards to bdos_seqread. The companion fix in fopen_fill_body
; (disk/fat.asm) seeds the read-iterator state (fat_open, BDOS_RECIDX,
; BDOS_BYTESLEFT) that bdos_seqread depends on and that a real kernel-driven
; FOPEN never populated before -- without it bdos_seqread ran but always
; reported false EOF.
; DTA staleness (M21b lesson, see k_47B2 above): the kernel's real SETDTA
; only ever writes DOS_DTAPTR ($F23D), never our own mini-BDOS's BDOS_DTA
; cell, so BDOS_DTA must be reseeded from DOS_DTAPTR before EITHER
; bdos_seqread or bdos_seqwrite consumes it -- both directions need the
; reseed, not just write. DE (=IY=$DA40 kernel FCB pointer) is not consumed
; by either -- both are single-open-file global state, same as Tier-1. Exit
; A=$00/$01/$FF passes straight through from whichever real routine ran.
; $F306 left untouched (M24 spec §5 item 4: no observed load-bearing exit HL
; for this entry family -- default to the kernel's own H:=B,L:=A mirror
; unless the acceptance diff proves otherwise).
;
; M33 (tier2-m33-m32-fcb-position-spec.md §2.2) added the RDSEQ FCB position
; write-back HERE, in the read branch only -- NOT inside bdos_seqread_body,
; which is a SHARED routine also reached by RRND $21 (rdrnd_body, kernel.asm
; ~2697, which does its own M26 copy+32:=copy+33 bookkeeping) and by the boot
; mini-BDOS (driver.asm bdos_entry, which must stay byte-identical). Putting
; the write-back inside bdos_seqread_body would corrupt those other callers'
; FCBs / the boot path, so instead the read branch's tail-jump becomes a call
; + inline write-back + ret. Only on a DELIVERED record (A=$00 on return; on
; A=$01 EOF, §2.3, skip it -- stock's position stops at/after EOF). Body =
; wrseq_writeback (free tail): writes copy+32/+12/+28/29/+30 into the FCB in IX
; (it was the fixed base $DA40 until D-BDOSFCB stage B -- the same address under
; MSX-DOS, where DE = $DA40 -- and is DE at entry, popped into IX after the
; body, so a $F37D caller's own FCB gets it). A is stashed across the write-back and restored before ret so
; bdos_seqread's pass-through A/HL exit contract is unchanged.
; 🔴 D-SEQTWO (2026-11-09): THE BRANCH IS THE ENTRY, NOT BDOS_WRMODE. This picked
; read or write by BDOS_WRMODE -- "a file is open for writing" -- so once a program
; FMAKE'd a copy, every SEQREAD ($4775) of its source ran the WRITE branch and the
; copy never ended (probes/disk/dosl/d3copy.asm; the CF-3300 copies it). $4775 is
; SEQREAD's entry and $477D SEQWRITE's (callwatch, per call): each its own branch.
; D-BDOSFCB stage B (2026-11-10): the write-backs address the FCB in IX -- DE at entry,
; kept across the body -- not the fixed $DA40. Under MSX-DOS DE IS $DA40, so nothing
; changes there; from $F37D (bdos_entry now routes $14 / $15 here) they reach the
; caller's own FCB, as the CF-3300's do (scratchpad/bdosfcb_run3.out: CR and the size).
; 🔨 D-COPYSLOW 2.4b-2 S2 (2026-11-30): SEQREAD positions itself from the FCB on EVERY
; call, as RDBLK does -- srd_pos (kernel.asm) walks to record R = EX * 128 + CR through
; k47b2_at and loads its sector unless DBUF_TAG says SECTOR_BUF holds it. No private
; iterator survives between calls any more (BDOS_SEQREC, srd_same and the refill are
; gone from this path), so a call in between -- FSIZE, SFIRST, another file's read --
; cannot hand this one a stale buffer. The size-0 test (D-BDOSUNOP) is srd_pos's
; "R x 128 >= size" now. The write-back is CR / EX := R + 1 alone: k47b2_at already
; wrote +28 / +30 (the cluster holding R and its index -- the values wrseq_writeback
; wrote after the record). B = 0 on a delivered record (bsr_borrow's djnz), as the old
; write-back's recperclus_div left it: the kernel mirrors H := B, L := A.
wrseq_rd:                                   ; $4775: BDOS $14 SEQREAD
                call    fcb_ix              ; D-DOSDRVBX (2026-12-02): IX = the FCB, its drive
                push    de
                call    srd_pos             ; Cy: end of file (or unreadable): nothing changes
                call    nc, bsr_have        ; the record to the DTA; A = 0, Cy = 0
                pop     ix                  ; IX = the FCB (POP keeps the flags)
                ld      a, 1
                ret     c
                call    fcb_rec
                inc     hl
                call    fcb_setrec          ; CR / EX := R + 1
                xor     a                   ; A = $00 delivered
                ret
; rh_check -- D-PUTCACHE, read_sector's first act (basic/fat-prim-body.inc). The
; sector a PUT left unwritten in FAT_MBUF (RND_HSEC) is either the one being read
; INTO FAT_MBUF -- then the buffer already holds it: read_sector returns at once,
; CF = 0 -- or it is written out first (rh_flush, disk/fat.asm) and the read goes on.
; A failed write returns read_sector's CF / A to its caller.
;   in DE = the sector, HL = the destination. Keeps DE, HL.
rh_check:
                push    hl
                ld      hl, (RND_HSEC)
                ld      a, h
                or      l
                jr      z, rhc_go           ; nothing held
                sbc     hl, de              ; (CF = 0)
                jr      nz, rhc_flush       ; another sector
                pop     hl
                push    hl
                ld      a, h
                cp      high FAT_MBUF
                jr      nz, rhc_flush
                ld      a, l
                cp      low FAT_MBUF
                jr      nz, rhc_flush
                pop     hl                  ; a HIT: FAT_MBUF holds it already
                xor     a                   ; CF = 0, A = 0 (DSKIO's success)
                jr      rhc_drop            ; past read_sector itself (inc sp keeps the flags; slice B's room, 1 B)
rhc_flush:
                call    rh_flush
rhc_go:
                pop     hl
                ret     nc                  ; on to the read
rhc_drop:
                inc     sp
                inc     sp                  ; a failed write: read_sector's caller
                ret                         ; gets its CF and A
; dta_80 -- D-F37DDTA (2026-12-02): DSKRST's DTA reset, both cells := $0080 (DTA_DEFAULT). Clobbers HL. Entered
; only by `call` (bb_dskrst, dskrst_fl); rhc_go's `ret` above.
dta_80:
                ld      hl, DTA_DEFAULT
                jr      dta_set             ; (jr: D-P1NONEXP's room)
; (D-FOREIGNBASIC slice B: hk_dski / hk_dsko's CALBAS helpers and fb_int's digit step, here for the room)
fbi_add:                                    ; HL = HL * 10 + (A & 15)
                push    de
                and     $0F
                add     hl, hl
                ld      d, h
                ld      e, l
                add     hl, hl
                add     hl, hl
                add     hl, de
                ld      e, a
                ld      d, 0
                add     hl, de
                pop     de
                ret
; hkd_chr -- CHRGTR ($4666, through CALBAS): HL past blanks to the next byte, A = it.
hkd_chr:
                ld      ix, $4666
                jr      hkd_calbas
hkd_frm:                                    ; FRMEVL ($4C64) at HL (fb_fstr's too)
                ld      ix, $4C64
hkd_calbas:
                call    $0159               ; CALBAS
                ei                          ; C-BIOS's CALSLT returns DI: the clock runs during the I/O
                ret
                ds      $44F4 - $, $00      ; pad the rest of the vacated span (net-zero)

; choice — format-choice string (CHOICE entry point): HL -> the menu FORMAT prints,
; $00-terminated. D-DSKFMT (2026-11-10): the CF-3300's four choices, measured as the
; text a program is handed (scratchpad/dskfmt_stock2.out, _c2 .. _c4: 82 bytes, CR LF
; first, ",double track" with no space, CR LF CR LF last). The text is in kernel.asm's
; hole before $55DB (choice_txt). DSKFMT itself is still the stub below.
choice:
                ld      hl, choice_txt
                ret

; dskfmt — format disk: the CF-3300's four choices (D-DSKFMT, kernel-dskfmt.asm dskfmt_body).
; (dskfmt -- a `jp dskfmt_body` veneer -- retired by D-DSKFMT carve 32: its callers jump there)

; mtoff — turn off disk motor(s).
; Clear the National control latch: deselect the drive and drop the motor line.
; MSX2 TH: MTOFF has no error-return convention; the BIOS ignores the return state.
mtoff:
                xor     a
                ld      (FDC_CTRL), a
                ret

; bdos_entry — BDOS dispatcher (written into the SYSTEM sysvar by INIT).
; CP/M-compatible calling convention (MSX2 TH, MSX-DOS BDOS conventions):
;   in:  C = call number, DE = FCB pointer (for FCB calls)
;   out: A = result
; Every function goes through ONE table, bdos_tab (disk/kernel.asm); one not in it
; answers A = $FF. 💰 D-DSKFMT carve 19 (2026-11-10): the ten functions this entry and
; bdos_more tested one `cp` / `jp` at a time are rows of that table now (3 B a row
; against 5). The table scan hands the handler DE, C and the caller's HL; A and B
; are the scan's -- every handler loads them before use.
; The file state lives in the caller's FCB, as MSX-DOS keeps it (D-BDOSFCB stages A-C:
; FOPEN fills +12..31, SEQREAD / SEQWRITE keep CR / EX and the size there).
; See disk/PROVENANCE.md §BDOS interface.
bdos_entry:
                ld      a, c
                jp      bdos_more2          ; bdos_tab's scan (disk/kernel.asm)

; (SETDTA $1A is bdos_tab's row for bdos_setdta_body, disk/kernel.asm: DE -> BDOS_DTA
; and DOS_DTAPTR.)
; dta_init -- INIT: the DTA defaults to $0080 in BOTH cells: BDOS_DTA, which this
; ROM's sequential bodies read, and DOS_DTAPTR, which the kernel's random and block
; bodies read (they reseed BDOS_DTA from it). D-BDOSFCB, 2026-11-10: the $F37D BDOS
; reaches those bodies now, and DOS_DTAPTR was never set before a program's SETDTA
; ($FFFF on a cold boot here). The CF-3300's own default is $DC6E, a buffer in its
; disk work area (scratchpad/bdosfcb_run1.out era reading, TODO D-BDOSFCB); ours
; keeps the documented $0080. Here and not in INIT: INIT's region had no room.
; 🔨 D-F37DDTA (2026-12-02): the cells START at $0000 -- both references' $F23D before any SETDTA -- and DSKRST sets
; $0080 (dta_80, in front of $44F4: the CF-3300's, through $F37D and $0005, scratchpad/AE_dskrst_dta.out). Only BDOS
; bodies read them.
dta_init:
                ld      hl, 0
dta_set:
                ld      (BDOS_DTA), hl
                ld      (DOS_DTAPTR), hl
                ret
; bdos_open ($0F) -- open the file named in the FCB (bdos_tab's row).
;   in:  DE = FCB pointer
;   out: A = $00 opened / $FF not found or I/O error (MSX2 TH, BDOS conventions)
                ; D-BDOSFCB (2026-11-10): the FCB is filled as the kernel's FOPEN fills
                ; it -- +14..31, size, first cluster, the cluster cache, +24 / +25 --
                ; so the kernel's random and block bodies work on a file opened from
                ; BASIC, as on the CF-3300 (scratchpad/bdosfcb_run1.out). (It seeded
                ; this ROM's sequential state too until D-COPYSLOW S2: SEQREAD now
                ; positions from the FCB per call.) IX is clobbered. (It cleared BDOS_WRMODE
                ; until D-COPYSLOW S4: there is no write mode.)
                ; (💰 FB-ROOM (2026-12-03): the label is fopen_fill_body's now, disk/fat.asm; it was a lone `jp` there, 3 B.)

; bdos_seqread ($14) — read the next 128-byte record into the DTA (BDOS_DTA).
; The record stream is bounded by the true file size in BDOS_BYTESLEFT (seeded
; from FAT_FILESIZE by Open, decremented per record): once it reaches 0 every
; further read returns EOF, and the final partial record is delivered with only
; n = min(RECSIZE, BYTESLEFT) real bytes followed by RECSIZE-n zero bytes, the
; whole record returned with code $00; EOF ($01) comes on the NEXT read.
;   out: A = $00 record delivered / $01 end-of-file (MSX2 TH, BDOS conventions)
; Partial-record zero-fill provenance: ORACLE OBSERVATION of real MSX-DOS 1.03 on
; a 1500-byte file (probes/disk/disk_probe_bdos.py) — the last record is
; 92 real bytes + 36 bytes of $00 (confirmed by pre-filling the DTA with $FF: the
; tail still returns $00, so MSX-DOS actively zero-fills, not Ctrl-Z/stale data),
; code $00; the following read returns $01. CP/M FCB sequential-I/O record model
; (MSX2 TH, FCB sequential I/O) supplies the record framing.
; (bdos_seqread -- a `jp bdos_seqread_body` veneer -- retired by D-DSKFMT carve 32: its callers jump there)
; (moved here from kernel.asm by the D-DSKFMT defrag)
; --- hkn_stamp: overwrite the located dir entry's 8.3 name, IN THIS ROM ------
; D-NAMESTAMP (disk/docs/spec-diskcode-eviction.md §6.6aw). This was
; `ld a,DISKOP_SEL_NAME_STAMP / ld ix,dirverb_op / call calbak` -- a call-back
; into MAIN that marshalled on to `sub.rom`'s dirverb tenant, so a NAME crossed
; main -> disk.rom -> main -> sub.rom. Steps 9/11/12 gave this ROM its own
; read_sector / write_sector / FAT_DBUF, so the stamp is thirteen instructions
; here and the round trip is gone.
; Sources: the dir-entry layout is FAT12's published one (the 8.3 name is the
; entry's first 11 bytes -- disk/docs/spec-diskbasic-verbs.md, and the same
; DIRENT_* constants disk/equates.inc already declares); read_sector /
; write_sector take DE = logical sector, HL = buffer (basic/fat-prim-body.inc).
; Clean-room: our own FAT12 engine throughout; no reference ROM byte is read.
;
;   in : FWR_DIRSEC / FWR_DIROFF -- where THIS ROM's fat_find found the OLD
;        entry (hk_name); DISK_FCB_NAME -- the NEW 8.3 name
;   out: CF = 0 stamped, CF = 1 a DSKIO failure (DISKOP_ERR carries the code)
; 🔴 THE BARE NAMES ARE RIGHT NOW, AND UNTIL 2026-10-19 THEY WOULD HAVE BEEN THE
; BUG. disk.rom declares FWR_DIRSEC/FWR_DIROFF itself (BDOS_DIRSEC / BDOS_DIROFF,
; disk/equates.inc) -- its own FAT's scratch, a DIFFERENT address from main's.
; While hk_name found the old entry with MAIN's fat_find, this read the aliased
; import main_FWR_DIRSEC / main_FWR_DIROFF, and the bare spelling would have
; assembled cleanly and written a valid sector at the WRONG OFFSET -- the class
; that cost step 12 a day (§6.6ao). hk_name's lookups are this ROM's own now, so
; the position is in this ROM's cells, and the import is gone from the ABI
; (tools/gen_resident_abi.py).
; 🔴 AND `FAT_DBUF`, NEVER `FSECTOR_BUF`: the sub-ROM body this replaces spells
; `FSECTOR_BUF`, which in THIS ROM is main's buffer at $E5C0 rather than ours at
; $E2A0. Copying it verbatim is the bug it would have been. (D-BUFMERGE made
; them one address on 2026-09-24; the neutral spelling stays right either way.)
hkn_stamp:
                ld      de,(FWR_DIRSEC)
                call    rs_dbuf
                ret     c
                ld      hl,FAT_DBUF
                ld      de,(FWR_DIROFF)
                add     hl,de               ; HL -> the entry in the buffer
                ex      de,hl               ; DE -> its 11-byte name field
                ld      hl,DISK_FCB_NAME    ; source = the NEW 8.3 name, typed case:
                call    cpy_up11            ; the entry is upper case (OPEN twice)
                ld      de,(FWR_DIRSEC)
                jp      wsb_hl              ; HL = FAT_DBUF, write_sector: its CF is our answer (💰 FB-ROOM (2026-12-03), 3 B)
; D-DSKFMT: one sector of the track -- sync, the ID mark ($F5 writes A1), C H R
; (set per track by fmt_track) N = 2, the CRC ($F7), gap 2, sync, the data mark,
; 512 x $E5, the CRC, gap 3. 14 runs; read by address (kernel-dskfmt.asm dskfmt_body).
fmt_sec:
                db      12, $00, 3, $F5, 1, $FE, 3, $00, 1, $02, 1, $F7, 22, $4E
                db      12, $00, 3, $F5, 1, $FB, 0, $40, 0, $40, 1, $F7, 80, $4E  ; data $40: the CF-3300's (D-FMTFILL)
; (moved here from kernel.asm by the D-DSKFMT defrag)
set_rr:
                ld      (ix+33), l
                ld      (ix+34), h
                ret
; cr_chkdir_f -- D-WPFILE (a) S4: FCLOSE writes the held WRSEQ sector, then the entry (cr_chkdir, kernel.asm).
cr_chkdir_f:
                call    dbuf_flush
                jp      cr_chkdir
; 📍 FB-ROOM (2026-12-03): moved here from disk/driver.asm (the $461D pad's region), for the room in front of $75A5.
; op_lfiles -- D-DISKROMHOST step 2b: the run it replaces stood at 5 sites (kernel.asm)
op_lfiles:
                ld      a,(DISKOP_OP)
                cp      DISKOP_SEL_LFILES
                ret
                ds      $4558 - $, $00      ; anchor the canonical address
                jp      k_4558              ; $4558: COMMAND.COM-load kernel veneer
; --- MSX-DOS-1 kernel FCLOSE-finaliser entry: $456F (M24 slice A;
; tier2-m24-fclose-multicluster-spec.md) --------------------------------------
; The RAM kernel implements the FCB write tier (FMAKE/WRSEQ/FCLOSE) itself and
; CALLs three page-1 canonical worker entries for it; pre-M24 all three were
; un-wired. This one ($456F, the FCLOSE finaliser) fell on a lone $00 pad byte
; that NOP-slid into bsr_have (the Sequential-Read record copier): with the
; ambient BDOS_BYTESLEFT left at 0 after a completed .COM load, bsr_have's
; n := min(RECSIZE, BYTESLEFT) computed 0, and its LDIR ran with BC=0 -- a
; 65536-byte block move that sprayed the whole RAM map, crashing every write-mode
; Close of a file needing real flush/FAT/dir work (BDOSX3 record 10 exposed
; it; earlier FCLOSE calls survived only by luck, hitting this fall-in with a
; nonzero ambient BYTESLEFT that made the same LDIR a harmless copy).
; Reproduces stock's finaliser contract with OUR already-proven bdos_close
; (BDOS_WRMODE-gated: cheap no-op for a read-close, flush + fat_dir_update for
; a dirty write-close) -- no stock algorithm decoded, only the call-target
; address pinned black-box (ret=$D88A dispatcher class, DE=IY=$DA40 kernel FCB
; pointer). bsr_have is NOT itself a canonical address (only $4558/$456F are);
; shifting it by 2 bytes here is safe (M15 SS7.3 free-fall convention).
; 📍 D-COPYALL (2026-11-06): MOVED HERE from the $5602..$5E10 fill, which COPY's
; every-match walk outgrew by 56 B; entered only by call / jp, so it can live
; in any hole.
; --- hk_ochk: OPEN's same-file check (D-OPENSAME, FOPEN_SEL_OCHK) ----------
; The CF-3300 refuses a second OPEN of one file with `File already open` (54)
; in every mode -- OUTPUT, INPUT, RANDOM, APPEND-then-INPUT -- and the refused
; OPEN leaves the first channel's data intact (scratchpad/opensame_before.out,
; oracle). Main asks before it claims the channel: DISKOP_STATUS non-zero back
; means "open elsewhere". The walk is hkk_open_check, the one KILL / NAME /
; COPY already use (Joost's rule 3: no private copy). A mount failure answers
; 0 -- say nothing -- so OPEN's own path meets and reports the same drive.
hk_ochk:
                ei                          ; D-FWDWIN (2026-11-12): a hook arrives through an
                                            ; inter-slot call, interrupts OFF -- as hk_fmake
                                            ; does, give the mount's reads their windows
                                            ; (scratchpad/FW5_stack.out: masked here)
                call    fat_mount           ; LOCAL, for hkk_open_check's reads
                ld      a,0                 ; (flags kept)
                jp      c,hdl_answer        ; no mount: nothing to say
                call    hkk_open_check      ; CF=1: an open file matches
                sbc     a,a                 ; $FF open / 0 not
                jp      hdl_answer          ; stores it, disarms, claims
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $504E pad's region), for the room in front of $75A5.
; fmt_key / fmt_echo -- FORMAT's key read / echo (MOVED here by D-DISKCARVE6 step 2, 2026-11-17).
fmt_key:
                ld      hl,(FDC_DEST)
jp_hl:                                      ; (D-DISKVE: bdos_dskio's call into the handler)
                jp      (hl)
                ds      $456F - $, $00      ; pad up to the pinned $456F FCLOSE-finaliser entry
k_456F:                                     ; $456F: BDOS $10 FCLOSE canonical entry
; bdos_close: FCLOSE's body.
bdos_close:
                call    fcb_drv             ; the FCB's drive
; close_read -- FCLOSE of a file written since FOPEN / FMAKE. The CF-3300 writes the FCB's own
; date and time (+20 / +22) into the entry at FCLOSE, and every write stamps the current date into
; the FCB first (probes/bios/spec/xbfile5.asm, scratchpad/XB5_cf.out: a date poked after the write
; reaches the entry, one poked before it is overwritten by the write, an unwritten close writes
; nothing). So a plain write still dates the file today (FIXD.TXT, dated 0, FOPEN + WRRND +
; FCLOSE reads 0821h, probes/disk/disk_probe_dosdate.py), and COMMAND.COM's COPY, which sets the
; source's date in the FCB after its last write, keeps it. The FCB says whether a write happened
; (+24's 40h cleared, fcb_mark_written).
; cr_chkdir has just written the entry's size and first cluster through fat_dir_update, whose
; sector is still in FAT_MBUF at FWR_DIROFF: the FCB's time and date go there and the sector goes
; back (fdir_wrback). One exit for all three ends, A := 0 - carry: the `add hl, de` of 24 to an
; FCB address leaves the carry clear for "not written", and cr_chkdir's failure and fdir_wrback's
; I/O error both come with it set.
;   in: DE = the FCB; out: A = $00 ok / $FF I/O error
close_read:
                ld      hl, 24
                add     hl, de              ; Cy = 0
                bit     6, (hl)
                jr      nz, cr_end          ; not written since FOPEN: nothing to do (A 0)
                call    cr_chkdir_f         ; the entry must carry the FCB's name (the held WRSEQ sector goes out first);
                                            ; then the size + first cluster; HL = +25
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
                call    fdu_write           ; the one entry write, then the FAT; Cy = an I/O error
cr_end:
                sbc     a, a                ; A = $00, or $FF with the carry
                ret
; (💰 FB-ROOM (2026-12-03): bsr_eof -- A = $01 end-of-file -- is hkc_one's `ld a,1 / ret`, disk/kernel.asm, 3 B.)
; blit1 -- D-DISKREREAD (2026-11-26): ONE byte, A, to (DE) through P1_BLIT (page 1 =
; RAM), DE advanced. P1_DEST is dskio's bounce word, idle here. Clobbers A, BC, HL.
; dta_put and bsr_padloop each had it inline (net 6 B, one extra stack level).
blit1:
                ld      (P1_DEST), a
                ld      hl, P1_DEST
                ld      bc, 1
                jp      P1_BLIT

; bdos_rdblk ($27) is gone (D-BDOSFCB, 2026-11-10): the $F37D RDBLK is the kernel's
; k47b2_body -- RR-positioned, the zero-padded last record, RR written back -- on
; the FCB bdos_open now fills, as the CF-3300 answers it from BASIC
; (scratchpad/bdosfcb_run1.out). The boot loader's RR 0 / RS 1 / huge-count call is
; that same contract (k47b2_body's header). It re-primed from record 0 every call.
; rdblk_rs -- RDBLK_REQ := HL (the requested record count); RDBLK_RECSIZE := the
; FCB's (DE) record size at +14..15, 0 -> 128 (MSX-DOS block I/O). Shared with
; k47b2_body, which carried the same 29 B (D-WRZER's carve, 2026-11-09).
rdblk_rs:
                ld      (RDBLK_REQ), hl
                ld      hl, 14
                add     hl, de
                ld      a, (hl)
                inc     hl
                ld      h, (hl)
                ld      l, a                ; HL = the FCB's record size
                ld      a, h
                or      l
                jr      nz, rrs_st
                ld      hl, RECSIZE         ; 0 -> 128
rrs_st:
                ld      (RDBLK_RECSIZE), hl
                ret
; a0_ix -- IX = FCB #0 (dout_slot0), channel #0's FCB (D-COPYSLOW 2.4b-5: ASCII LOAD / MERGE / SAVE ,A).
; Clobbers A, DE, HL.
a0_ix:
                call    dout_slot0
                push    hl
                pop     ix
                ret
; cc_basic -- D-CTLOUTPUT (2026-12-02): ^C at a $F37D line input under Disk BASIC: to READYR ($409B), the BASIC
; ROM's published warm start (MSX2 TH ch. 2), in the main ROM's slot (EXPTBL's first byte -- an expanded slot 0
; too). It never returns: READYR rebuilds the stack and prints the prompt.
cc_basic:
                ld      iy, (EXPTBL - 1)    ; IYh = the main ROM's slot
                ld      ix, $409B           ; READYR
                jp      CALSLT
fbi_ovf:
                ld      a, 6                ; Overflow
                jp      fbi_raise           ; (hkd_raise's error exit)
; rnd_loc -- the row's random record +33..36 := GP_RECNO (32 bits; out: DE = row+33). LOC is the
; row's random record, where the CF-3300's FCB keeps it (+33 = 2 after `GET#1,2`), read unsigned by
; main's LOC through H_CHIN op 8 (din_lofloc) and by the bare GET / PUT form (hdg_next). hk_dget
; sets it to n - 1 before the I/O and to n after it succeeds, as the CF-3300 (PUT #1,1E9: Disk
; full, LOC 999999999; PUT 5 then GET 9: Input past end, LOC 8). The record's own k = n - 1 is
; therefore what frnd_off reads during the I/O.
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
; swr_grow -- the record (FCB record R) ended past the file's bytes in its sector: the pad starts
; at its end (HL, BDOS_WRBUFLEN), and the size becomes (R + 1) * 128 (BDOS_WRBYTES, 3 bytes: a
; 720 KB disk; byte 3 stays the FCB's 0). Never called for a record inside the file, whose size
; stands (4 records, two rewritten: 512 B). Clobbers A, DE, HL.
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
; dpb_ptr -- HL = the mounted drive's DPB: drive A at (DPBLIST) ($F195), B 21 bytes above ($F1AA),
; the CF-3300's two 21-byte DPBs. The drive is DSK_CURDRV (0 A:, 1 B:), set by dsel_bdos / drv_select
; from the operation's drive; not DK_FCB_DRV, whose numbering is 0 = default / 1 A: / 2 B:.
; Trashes F, DE.
dpb_ptr:
                ld      hl, (DPBLIST)
                ld      a, (DSK_CURDRV)
                or      a
                ret     z
                ld      de, 21
                add     hl, de
                ret
; --- MSX-DOS-1 kernel FMAKE-worker entry: $461D (M24 slice B;
; tier2-m24-fclose-multicluster-spec.md) --------------------------------------
; The RAM kernel's BDOS $16 FMAKE handling CALLs this page-1 entry with the
; same convention our own bdos_create already expects (DE = FCB pointer,
; FCB+1 = 11-byte 8.3 name; pinned black-box, ret=$D88A dispatcher class,
; DE=IY=$DA40 kernel FCB pointer) -- so the body is a direct tail-call, no
; wrapper needed. Pre-M24 this fell on a byte inside rdb_byteloop's
; predecessor instruction (the M21b RDBLK loop), producing the harmless-but-
; wrong A=$01 exit (the "n=37" register oddity) instead of ever creating a
; file. rdb_recloop..rdb_eof (unchanged, M21b) are relocated below to make
; room -- position-free, reached only by label from bdos_rdblk's own
; `jp rdb_recloop_body` fall-through above.
; (seq_flush -- the buffered SEQWRITE records out before a random positioning -- is gone:
; D-SEQMIX, 2026-11-14, SEQWRITE writes through and nothing stays buffered.)
; (seq_load -- D-SEQMIX2's reload of WRFIRST / WRBYTES from +26 / +16..19 -- became swr_pos: D-COPYSLOW S3.)
; (bb_dskrst -- $F37D's DSKRST -- moved to img_flush's side in disk/kernel.asm by D-COPYSLOW step 3 S3: its
; write-back call did not fit this pad.)
; (moved here from the $607B..$75A5 region by D-DISKCARVE, 2026-12-02 -- D-WPFILE (a) S4's room; this pad is entered by nothing: scratchpad/AE_dc_padwatch.out)
; (dta_put_cnt moved in front of the $43A4 pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: room before $75A5)
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $55FF pad's region), for the room in front of $75A5.
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $75A5 pad's region), for the room in front of $75A5.
                ds      $461D - $, $00      ; pad up to the pinned $461D FMAKE-worker entry
k_461D:                                     ; $461D: BDOS $16 FMAKE canonical entry
bdos_create_body:                       ; [bdos_create, bdos_create_failpop) — ends in ret
                call    fcb_drv         ; the FCB's drive
                push    de              ; FCB across fat_mount
                call    fat_mount
                pop     hl              ; HL = FCB (pop leaves the flags alone)
                jp      c, bsw_err      ; A = $FF
                call    fcb_clear_tail  ; FCB +16..31 := 0 (HL kept)
                push    hl
                inc     hl              ; HL = FCB+1 = 8.3 name
                call    fat_dir_create  ; find/make a dir slot, write the entry
                pop     hl              ; HL = FCB (pop leaves the flags alone)
                jp      c, bsw_err                  ; A = $FF
                call    fmake_fcb_fill  ; FCB +20..21, +24, +25
                ; SEQWRITE derives its state per call (swr_pos) and has no write mode: no cursor reset here.
                xor     a                   ; A = $00 success
                ret

; rdblk_getbyte — deliver the next byte of the open file in A, refilling
; SECTOR_BUF from the cluster chain when exhausted and decrementing BDOS_BYTESLEFT.
;   out: Cy = 0 ok (A = byte) / Cy = 1 chain ended (caller guards with BYTESLEFT).
; Uses RDBLK_BUFPOS (0..512). Clobbers A + flags only (works through HL/DE/C via the
; helper, which the caller does not rely on across the call).
; D-DISKREREAD (2026-11-26): BUFPOS < 512 is H < 2 (unsigned), and HL stays the
; position on both arms (the refill's 0 goes straight into the `inc`/store, not
; through the cell) -- 9 B.
rdblk_getbyte:
                ld      hl, (RDBLK_BUFPOS)
                ld      a, h
                cp      2
                jr      c, rgb_have         ; BUFPOS < 512 -> a byte is buffered
                call    fat_read_file_sector ; refill SECTOR_BUF with the next sector
                ret     c                   ; chain ended -> Cy = 1
                ld      hl, 0
rgb_have:
                inc     hl
                ld      (RDBLK_BUFPOS), hl  ; advance for next time
                dec     hl                  ; HL = the byte's index
                call    hl_plus_dbuf    ; HL += SECTOR_BUF
                ld      c, (hl)             ; C = the file byte
                ; BDOS_BYTESLEFT -= 1 (4-byte LE): the borrow rides the carry (DEC E
                ; leaves it alone). Written out it was 19 B, the loop is 11 (D-DSKFMT's
                ; carve, 2026-11-10); every caller saves or reloads DE, which now ends
                ; with E = 0.
                ld      hl, BDOS_BYTESLEFT
                ld      e, 4
                scf
rgb_dec:
                ld      a, (hl)
                sbc     a, 0
                ld      (hl), a
                inc     hl
                dec     e
                jr      nz, rgb_dec
                ld      a, c                ; A = the byte
                or      a                   ; Cy = 0 success
                ret

; bdos_close ($10) — close the file. (📍 the body sits in front of $546E, disk/kernel.asm: D-FOREIGNBASIC step 1a.)
;   out: A = $00 ok / $FF error (MSX2 TH, BDOS conventions)
; Every FCLOSE closes from ITS OWN FCB (close_read): nothing written since FOPEN /
; FMAKE (+24 bit 6) -> nothing to do; else the entry gets +16..19 / +26 / the date and
; time (D-WRBLKDIR, D-CLOSESTAMP). SEQWRITE writes through, so nothing is buffered.
; 🔨 D-COPYSLOW 2.4b-2 S4 (2026-11-30): the BDOS_WRMODE test is gone with the cell --
; there is no write mode (the CF-3300 writes on an FOPEN'd FCB, scratchpad/
; AE_s4wrmode.out). Its write-mode path (bdos_close_wm -> bcw_own, D-SEQMIX2) only
; cleared the cell and then closed the same way. D-BDOSUNOP's cold-boot $FF in the
; cell, which once sent the first FCLOSE to a globals close, has nothing left to hit.
; (bdos_close_write -- the write-mode close from the globals -- is gone: D-SEQMIX,
; 2026-11-14; every FCLOSE closes from its FCB, kernel.asm bdos_close_wm.)

