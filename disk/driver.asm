; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm (build with `pasmo -I disk`).
; The sector engine and the BDOS front door: dskio (the $4010 DSKIO entry), the WD2793
; drivers (fdc_*), bdos_entry (hands the function number to bdos_tab in kernel.asm), the
; DTA cells, calbak (the one inter-slot call back into the main ROM's page 1) and
; install_p1blit (the page-1 mover).
; DSKCHG, GETDPB and DSKFMT are elsewhere: dskchg_body (kernel-errtext.asm), dskfmt_body (kernel-dskfmt.asm),
; getdpb (kernel-binio.asm) and gdp_ext (fat.asm).
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.

; --- Disk entry-point handlers ---------------------------------------------

dskio_rd:
                call    fdc_read_phys
                jr      c, dr_err
dr_bump:
                call    dskio_bump      ; advance for the next sector
                jr      dskio_next
; g_x -- the driver's cells and our RAM's copy of them change places. Clobbers AF, BC, DE, HL.
g_x:
                call    g_adr
                ld      de, MOTOR_CNT
                ld      b, G_CELLS
gx_lp:
                ld      a, (de)
                ld      c, (hl)
                ld      (hl), a
                ld      a, c
                ld      (de), a
                inc     hl
                inc     de
                djnz    gx_lp
                ret
; dskio_head -- the loop head for both directions. Count left: C = sector, D = track,
; E = side (lsec_chs), HL = the sector's buffer, return. Count 0: drops the loop's return and leaves
; DSKIO through dskio_err with A = 0 and F from `or a` on 0 (Z, NC, PE), B = 0.
dskio_head:
                ld      a, (ix+DF_CNT)
                or      a
                jr      z, dh_none
                ld      l, (ix+DF_LSEC)
                ld      h, (ix+DF_LSEC+1)
                call    lsec_chs        ; C = sector, D = track, E = side
                ld      l, (ix+DF_DEST) ; (the track >= 80 test is the read path's)
                ld      h, (ix+DF_DEST+1)
                ret
; dr_err -- a failed READ: record not found (8) answers 2 (NOT READY), as the CF-3300's DSKIO does for a sector
; missing from its track, IDs of another cylinder and a cylinder past the disk (sectors 1440 / 2000 of a 720 KB
; disk); every other code as the FDC gave it. A WRITE keeps 8, as there. Cy set on the way out.
; Evidence: disk/docs/bios/DSKIO.md, evidence/AE_dskiocyl1.out.
dr_err:
                cp      8
                call    z, gate         ; NZ: under another disk ROM's kernel it stays 8, as the HB-F700P
                scf
                jr      nz, dskio_err
                ld      a, 2            ; NOT READY (Cy kept)
                jr      dskio_err
dh_none:
                pop     hl              ; drop the loop's return (flags kept): DSKIO ends
dskio_err:
                push    af              ; save error code + carry
                ld      a, MOTOR_FRAMES ; the motor goes off MOTOR_FRAMES interrupts on (ms_timi)
                ld      (MOTOR_CNT), a
                ld      b, (ix+DF_CNT)  ; B = sectors not transferred
                pop     af
                pop     hl              ; the frame
                pop     hl
                pop     hl
                pop     hl              ; H = DF_IFF
                pop     ix
                pop     iy
; fdc_io_done -- the end of a transfer: interrupts back on when they were on at its first sector (H not 0). A, F kept.
fdc_io_done:
                push    af
                ld      a, h
                or      a
                jr      z, fdc_iod_x    ; the caller had them off
                ei
fdc_iod_x:
                pop     af
                ret                     ; Cy still set, A = error code (dh_none: A = 0, NC)
; --- write path -------------------------------------------------------------
; Mirrors the read loop: each logical sector -> CHS via lsec_chs, then fdc_write_phys.
; Entered from dskio's shared setup.
dskio_write:
                call    dskio_head      ; count 0: leaves DSKIO; else C/D/E = CHS, HL = dest
                call    dskio_route     ; IY; Cy: through FAT_MBUF
                jr      nc, dw_go
                ld      de, (SECBUF)
                ld      bc, 512
                call    WA_BLOCK        ; the source to FAT_MBUF, page 1 RAM
                call    dskio_head      ; C / D / E again
                ld      hl, (SECBUF)
dw_go:
                call    fdc_write_phys
                jr      c, dskio_err
                call    dskio_verify    ; VERIFY on: the sector is read back; Cy its error
                jr      c, dskio_err
                call    dskio_bump      ; advance for the next sector
                jr      dskio_write
; name_set -- SRCH_NAME := the 11 bytes at HL. Clobbers BC, DE, HL.
name_set:
                ld      de, SRCH_NAME
; ldir_11 -- LDIR of 11 bytes.
ldir_11:
                ld      bc,11
                ldir
                ret
; fdc_read_phys / fdc_write_phys -- one physical sector to / from the buffer HL; fdc_phys the same with the
; WD2793 command in B (CMD_READ / CMD_WRITE, single record), whose bit 0 is the mark of the second attempt.
;   in:  D = track, E = side (0/1), C = sector (1..9), IY = the register base (dskio_route), IX = the frame
;   out: Cy = 0 ok; Cy = 1 error, A = DSKIO error code. HL kept
; Selects drive A + side + motor, seeks and moves the sector, retrying once via a restore if the first attempt fails
; (a stale Track register). A drive that is not ready ends a write at once; a read finds out from its own command.
fdc_write_phys:
                ld      b, CMD_WRITE
                jp      fdc_phys

; fdc_prep: interrupts masked (fdc_di_save), drive A + side (E bit 0) + motor, no settle
; wait (the drive reports ready itself; a wait here costs the next sector's slot), DSKCHG_CNT := DSKCHG_FRAMES. Keeps HL. fdc_seek: seek to track D, wait. fdc_again: A / Cy =
; a failed attempt's result; with a try left, recalibrate and return (the caller
; re-attempts); on the last, drop the caller's return and end the transfer through
; fdc_io_done with that result.
fdc_prep:
                ; mask interrupts across the transfer
; --- fdc_di_save / fdc_io_done: bracket a sector op with a DI..(EI) guard ---
; The WD2793 data transfer is a tight DRQ poll: a foreign interrupt (the 50 Hz
; VDP IRQ, live once MSX-DOS / COMMAND.COM run with EI) preempting the loop drops
; an FDC byte -> LOST DATA, an endless restore-retry livelock. fdc_di_save
; records the caller's IFF2 then masks; fdc_io_done restores it on every exit,
; leaving the result (A = error code, Cy, HL) untouched. (`ld a,i` puts IFF2 in
; P/V; the entry clobbers A, but fdc_read_phys/fdc_write_phys take no A input.)
; On an NMOS Z80 (and openMSX) an interrupt accepted during `ld a,i` makes P/V
; read 0 although interrupts were on; recording that would leave the CPU masked
; for every later sector. A wrong read is only ever a false 0, and by the second
; read the handler has returned with EI, so a 1 from either is the truth. The
; last read's flags survive the `di` and the `ld a,0`.
; Evidence: disk/docs/overview/hardware-and-driver.md.
fdc_di_save:
                call    di_get
                jp      po, fdc_dis_st  ; masked: by the caller, or since this transfer's first sector
                ld      (ix+DF_IFF), 1
fdc_dis_st:
                xor     a
                ld      (MOTOR_CNT), a  ; no switch-off while the drive works
                ld      a, (DRV_SEL)        ; CTRL_DRIVE_A, or CTRL_DRIVE_B one higher
                add     a, e                ; the side, 0 or 1, times CTRL_SIDE
                add     a, e
                add     a, e
                add     a, e
                add     a, CTRL_DRIVE_A + CTRL_MOTOR
                ld      (FDC_CTRL), a
                ld      a, DSKCHG_FRAMES
                ld      (DSKCHG_CNT), a ; DSKCHG's clock: every sector command starts here
                ret
; cf_frame -- A := the bytes CALLF leaves on the stack under a hook's handler: 3 words, 7 when this ROM's slot is
; expanded. Only A and F change.
cf_frame:
                ld      a,(HOOK_SLOT)
                rla                         ; Cy = expanded
                sbc     a,a
                and     8
                add     a,6
                ret
fdc_again:
                push    af
                bit     0, b
                set     0, b
                jr      nz, fdc_ag_last ; that was the second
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
                ; let BUSY assert before polling

; fdc_settle — short busy-wait (~0.9 ms) for command latency / motor spin-up.
                push    bc
                ld      b, 0            ; 256 iterations
fdc_st_loop:
                djnz    fdc_st_loop
                pop     bc
fdc_wr_loop:
                ld      a, (FDC_STATUS)
                bit     0, a            ; BUSY?
                jr      nz, fdc_wr_loop
                ret

fdc_ag_last:
                pop     af              ; the error code + carry
                pop     hl              ; drop the caller's return: the transfer ends
                ret
; dhl_2 -- DE:HL := 2 x DE:HL, Cy the bit out.
dhl_2:
                add     hl, hl
                rl      e
                rl      d
                ret
; blk_pub -- $F36E's address := P1_BLIT. Clobbers HL.
blk_pub:
                ld      hl, P1_BLIT
                ld      (WA_JMPTAB + 7), hl
                ret
; ed_ins -- INS, a key of the line input (conin_line_body, disk/kernel-dirsearch.asm): insert on / off.
ed_ins:
                ld      a, d
                xor     1
                ld      d, a
                ret

FAR_PART        defl    11
                include "far.asm"
; drt_g -- dskio_route behind another disk ROM: HL = the address.
drt_g:
                ld      a, h
                cp      $3E
                ccf                         ; NC: wholly in page 0. Cy: (SECBUF) = FAT_MBUF, the first disk ROM's own buffer
                ret
; fr_entry -- HL = a root-directory entry index -> HL = that entry in FAT_MBUF (its sector read; rs_mbuf skips the
; read when FAT_MBUF holds it, DIR_TAG); Cy = past the root, or the read failed. Clobbers A, BC, DE.
fr_entry:
                ld      a, h
                or      a
                scf
                ret     nz                  ; an index is a byte: no root goes on past 255
                ld      a, l
                call    root_pos            ; DE = its sector, HL = its place in it
                push    hl
                call    dir_rd
                jp      c, sh_no            ; pop hl / scf / ret (disk/kernel-sysstmt.asm; out of jr reach)
                pop     hl
fre_mbuf:                                   ; (frnd_pass_len's tail too)
                ld      de, FAT_MBUF
                add     hl, de              ; Cy = 0
                ret
                ds      $436C - $, $00      ; pad up to the pinned canonical entry
k_436C:
                                            ; $436C: BDOS $13 FDEL canonical entry
; fdel_body: MSX-DOS-1 kernel FDEL ($13), the body of canonical entry $436C.
; Contract: disk/docs/bdos/FDEL.md.
; CLEAN-ROOM. One walk of the root (fat_find, then ff_resume after each match), as both references (evidence/AE_dirkeepdos.out, DKD): each entry that matches
; the name gets $E5, its sector is written at once, and only then is its
; chain freed in the FAT image, so a refused write (Abort) leaves the FAT untouched (evidence/AE_wpdel.out); the
; walk goes on to the end for more matches, and the FAT goes out once after it. Entry: DE = the kernel's FCB copy
; (IX from fcb_ix, the name at IX+1). A miss -- nothing matched, no disk, or a read error before any match --
; answers $FF as SFIRST's (ds_none); a read error after a match ends the walk there. A failed write: A = 2.
; fat_find keeps its own rules: the name with `?`, and attr_hl's (the label, hidden and system entries).
; Evidence: probes/disk/dosl/d5rendel.asm, evidence/dosl_d5_2.out.
fdel_body:
                call    fcb_ixn             ; IX = the FCB, its drive
                call    mnt_find            ; the first match: HL = it; none: A $FF, carry set, HL $00FF, as the CF-3300
fdx_lp:
                call    fdx_del             ; $E5, the sector written, the chain freed (disk/kernel-date.asm)
                jr      c, fdx_err
                call    ff_resume           ; the walk goes on past it (disk/kernel.asm)
                jr      nc, fdx_lp
; The end after a deletion: the FAT, every copy, once; then A = HL = 0, or the I/O error.
                call    img_flush
fdx_err:
                jp      c, fren_ioerr       ; clr_f306, CF, A = 2
                jp      fw_hl0              ; $F306 := 0, A = HL = 0
; sw_put -- our SLTWRK page-1 entry := DE (A = our slot byte, F000SSPP). The decline at N > NMAX
; writes it too, as the CF-3300 does.
sw_put:
                call    sw_adr
; st_de -- (HL) := DE, HL += 1 (at D). sw_put's tail; other callers share it.
st_de:
                ld      (hl), e
                inc     hl
                ld      (hl), d
                ret
mpd_ret:
                push    af
                call    mpd_scan
                pop     af
                ret
FAR_PART        defl    10
                include "far.asm"
                ds      $4392 - $, $00      ; pad remainder up to the next canonical entry
k_4392:
                jp      fren_wild           ; $4392: BDOS $17 FREN canonical entry
; dta_put_cnt -- dta_put, then RDBLK_CNT := RDBLK_CNT - 1.
; Evidence: evidence/AE_dc_padwatch.out.
dta_put_cnt:
                call    dta_put             ; a page-1 DTA under MSX-DOS too
                ld      hl, (RDBLK_CNT)
                dec     hl
                ld      (RDBLK_CNT), hl
                ret

; dsl_say's text (kernel.asm).
dsl_text_1:     db      13,10,"Insert diskette for drive ",0
dsl_text_2:     db      ":",13,10,"and strike a key when ready",0     ; the wait comes before the CR LF
dsl_text_nl     equ     disk_crlf
; wroe_ext -- WRBLK's chain extension (wroe_need_extend, kernel.asm): the new cluster's EOC
; mark and the link from the previous cluster. Both only dirty the RAM image; the FAT goes
; out once, at the end of the WRBLK call (rrnd_finish -> img_flush), as the CF-3300.
;   out: HL = the new cluster; Cy = 1 disk full / I/O (A = the code)
; Evidence: evidence/fdclog7_1108.out.
wroe_ext:
                ld      hl, (WRBLK_PREVCLUS) ; from the chain's last cluster
; alloc_link -- a new cluster after HL (0: none, the file's first), linked from HL in the image.
; Out HL = the new cluster, Cy = disk full / drive B's write failed.
alloc_link:
                push    hl
                call    fat_alloc_cluster   ; HL = the new cluster, its EOC in the image
                pop     de
                ret     c
                ld      a, d
                or      e
                ret     z                   ; the file's first cluster: nothing to link (Cy = 0)
                push    hl
                ex      de, hl              ; HL = the previous cluster, DE = the new one
wroe_link:                                  ; (fac_claim's tail too)
                call    fat_write_fat_entry ; link it (in the image)
                pop     hl
                ret
; f83_chk -- CF = A is not allowed in a name: below $20, or one of f83_bad.
; k56_chk -- the same test with $5604's ten (k56_sep). Both keep A, BC, DE, HL; out: below $20 Cy, S, NZ;
; in the table Cy, Z; else NC, NZ.
k56_chk:
                push    hl
                ld      hl, k56_sep
                jr      f83_tab
f83_chk:
                push    hl
                ld      hl, f83_bad
f83_tab:
                cp      ' '
                jr      c, f83_out
                push    bc
                ld      bc, 10
                cpir
                pop     bc
                scf
                jr      z, f83_out
                or      a
f83_out:
                pop     hl
                ret
; wrseq_flush -- WRSEQ's fat_flush_data_sector (HL = where its zero fill starts). Cy = 1 comes only from before the
; sector is held (no cluster: disk full / the FAT entry): then nothing is held and the tag is stale. Cy kept; A is
; bsw_full's to set.
wrseq_flush:
                call    fat_flush_data_sector
                ret     nc
                push    af
                call    dbuf_drop
                call    dbt_clr
                pop     af
                ret
; ff_ix -- fat_find on the 8.3 name at IX+1 (an FCB, or its copy).
ff_ix:
                push    ix
                pop     hl
                inc     hl
                jp      fat_find
; --- MSX-DOS-1 kernel SETDTA-time entry: $5058 (M19) --------------------------
; The relocated kernel CALLs this page-1 entry while processing BDOS SETDTA ($1A), to cache the new
; DTA pointer (entry DE) in the disk work area. The CF-3300 stores it at the fixed cell $F23D (on it
; $F23D=$D403 for DIR, and SFIRST reads it), so SFIRST/SNEXT (which read DOS_DTAPTR=$F23D) target the
; real runtime DTA (black-box callseq/capture/callwatch). Body =
; setdta_cache_body (free tail). CLEAN-ROOM: our own DE->$F23D store + the observed
; entry-register / write-target contract; no stock routine internals decoded.
kc_ldir:
                ldir
kc_put:
                ld      (RDBLK_DST), de
                ret
; dta_put -- store A at (RDBLK_DST) and advance it, for CON's bytes and a record's padding: a run of one (kr_copy), so
; a page-1 DTA goes to the RAM there too. The byte is taken from the stack.
;   in: A = the byte   clobbers A, BC, DE, HL
; Evidence: evidence/p1dta_run.out, evidence/starsh2_p1.out.
dta_put:
                push    af
                ld      hl, 1
                add     hl, sp
                ld      bc, 1
                call    kr_copy
                pop     af
                ret
; med_c -- C := the media ID in the selected drive's DPB when C gives none (below $F8). Clobbers AF.
med_c:
                ld      a, c
                cp      $F8
                ret     nc
                push    de
                ld      e, DPB_MEDIA
                call    dpb_w
                ld      c, e
                pop     de
                ret
; dsm_last -- DIR_LAST := the scan cursor's entry. Trashes A.
dsm_last:
                ld      a, (BDOS_SRCHIDX)
                ld      (DIR_LAST), a
                ret
                                            ; was before (disk/kernel-date.asm)
; month_len -- A := the length of month B (0 = January) in year 1980 + C.
; Keeps BC, DE, HL.
month_len:
                ld      a, b
                dec     a
                jp      z, ml_feb
                inc     a
                cp      7                   ; 31 days: the even ones up to July (6), the odd ones from August
                adc     a, 0                ; bit 0 set for those
                or      30                  ; 30 or 31
                ret
; ms_cvi -- H.CVI: ms_cv with C = 2 (disk/kernel-rdblk.asm).
ms_cvi:
                ld      c,2
                jp      ms_cv



wr_full:                                    ; the chain could not be extended: the loop's own exit for that
                pop     af                  ; (wr_run's return)
                jp      wrblk_full
; udb_sng -- DAC := the single at DAC: MS-BASIC's $46FF through CALBAS (ms_udbl, disk/kernel-rdblk.asm).
udb_sng:
                ld      ix,$46FF
                jr      hkd_calbas
                ds      $4462 - $, $00      ; pad up to the pinned FOPEN dir-fill entry
                jp      fopen_fill_body     ; real FOPEN dir-fill (fat.asm)
; install_p1blit -- put P1_BLIT in the fixed area, every host.
install_p1blit:
                call    put_block
                dw      p1_blit_end - p1_blit_tmpl, P1_BLIT
; p1_blit_tmpl -- the resident page-1 mover, LDIR'd to P1_BLIT by install_p1blit. Code in this ROM calls it to
; copy to or from a page-1 address of the RAM, which this ROM covers: page 1 goes to the RAM (RAMAD1) with ENASLT,
; the LDIR runs, and page 1 comes back to this ROM (HOOK_SLOT) with ENASLT. Both references move their bytes this
; way: a resident mover in the fixed area, page 1 switched with ENASLT a few times per BDOS call, never per byte.
; ENASLT is $0024: the BIOS's under BASIC, BR_ENASLT's page-3 switch under MSX-DOS. It leaves interrupts off, so
; the copy runs masked (a hook that switched page 1 mid-copy would lose the rest), and the caller's interrupt
; state comes back after.
; IFF is read twice: on an NMOS Z80 (and openMSX) an interrupt accepted during `ld a,i` reads P/V 0 though
; interrupts were on; only a false 0 is possible, so PE from either read is the truth. The pushed F carries it
; and the caller's carry (`ld a,i` leaves Cy alone), and comes back on the way out.
; CLEAN-ROOM: ENASLT and RAMAD1 are MSX2 TH ch.2 / work area; the references as black boxes (slot writes and
; BIOS-entry arrivals only); own code.
;   in:  HL = source, DE = destination, BC = the length
;   out: HL / DE past the copy, BC = 0, F as it came in; A not kept
; Evidence: evidence/AE_pagecase_slotw2.out, evidence/AE_pagecase_bytes.out.
p1_blit_tmpl:
                ld      a, i                ; P/V = IFF2: were interrupts on?
                jp      pe, P1_BLIT + (pb_iff - p1_blit_tmpl) ; the RAM copy (absolute)
                ld      a, i                ; a false 0 is possible: ask again
pb_iff:         push    af
                call    WA_SEG_RAM          ; page 1 := the RAM
                ldir
                call    WA_SEG_ROM          ; page 1 := this ROM
                pop     af
                ret     po                  ; they were off: leave them off
                ei
                ret
; wa_seg_*_tmpl -- page 1 := this ROM / the RAM, right behind the mover and resident with it. P1_BLIT and the transfer
; block (xb_ram) call them, and under MSX-DOS $F368 / $F36B jump to them (install_dos_env): the relocated kernel CALLs
; $F368 to map the disk ROM into page 1 and $F36B to map RAM there. Each goes through page 0's ENASLT ($0024) with the
; disk ROM's slot (DRVTBL+0) or page 1's RAM (RAMAD1) and H = $40, as the CF-3300's do (measured: the call, its A and H).
; ENASLT changes every register, so AF, BC, DE, HL and IX are kept around it. The bodies run from page-3 RAM, so the
; switch never unmaps them.
;   in:  -            ; out: page 1 switched, interrupts off (ENASLT's); all registers preserved
; Evidence: evidence/PG0SVC_run.out.
wa_seg_rom_tmpl:
                push    af
                ld      a, (HOOK_SLOT)      ; the disk ROM's slot
                jr      wa_seg_set_tmpl     ; PC-relative
wa_seg_ram_tmpl:
                push    af
                ld      a, (RAMAD0 + 1)     ; page 1's RAM
wa_seg_set_tmpl:
                push    bc
                push    de
                push    hl
                push    ix
                ld      h, $40
                call    ENASLT
                pop     ix
pop_all:
                pop     hl                  ; (no jump into this ROM: page 1 may be the RAM now)
                pop     de
                pop     bc
                pop     af
                ret
p1_blit_end:
                ret
; wrseq_rd -- page-1 worker entry $4775: BDOS $14 SEQREAD. SEQWRITE's is $477D; each entry is
; its own branch (no register at entry tells the direction; callwatch, black-box). Reached
; from the RAM kernel with DE = IY = $DA40, and from bdos_entry ($F37D) with the caller's FCB.
; IX = the FCB (DE at entry, kept across the body). SEQREAD positions itself from the FCB on
; every call: srd_pos (kernel.asm) walks to record R = EX * 128 + CR and loads its sector
; unless DBUF_TAG says SECTOR_BUF holds it, so no iterator survives between calls and a call
; in between (FSIZE, SFIRST, another file's read) cannot leave a stale buffer. The size-0
; test is srd_pos's "R x 128 >= size". On a delivered record the write-back is CR / EX :=
; R + 1 (fcb_next) and A = $00; B = 0, as the kernel mirrors H := B,
; L := A. On end of file A = $01 and the FCB is untouched. $F306 is left untouched.
; Evidence: probes/disk/dosl/d3copy.asm, evidence/bdosfcb_run3.out.
wrseq_rd:                                   ; $4775: BDOS $14 SEQREAD
                call    fcb_ix              ; IX = the FCB, its drive
                push    de
                call    srd_pos             ; Cy: end of file (or unreadable): nothing changes
                call    nc, bsr_have        ; the record to the DTA; A = 0, Cy = 0
                pop     ix                  ; IX = the FCB (POP keeps the flags)
                ld      a, 1
                ret     c
                call    fcb_next            ; CR / EX := R + 1
                xor     a                   ; A = $00 delivered
                ld      b, a
                ret
; CALBAS helpers for hk_dski / hk_dsko
hkd_frm:                                    ; FRMEVL ($4C64) at HL (fb_fstr's too)
                ld      ix, $4C64
hkd_calbas:
                call    $0159               ; CALBAS
                ei                          ; C-BIOS's CALSLT returns DI: the clock runs during the I/O
                ret
; rp_rom -- RES_PRINT's loop ($F1C9's RAM part jumps here with the disk ROM in page 1, kernel-errtext.asm): each byte
; of the '$'-terminated string at DE through conout_body, which keeps DE but takes the byte in E.
rp_rom:
                ld      a, (de)
                inc     de
                cp      '$'
                ret     z
                push    de
                ld      e, a
                call    conout_body
                pop     de
                jr      rp_rom
; rr_at_size: Z = an FCB row's random record (+33..35) has reached its size (+16..18): 24 bits, a
; floppy file never reaches +19. din_fill's "the end" and din_fetch's last-record test. IX = the row.
; Clobbers A.
rr_at_size:
                ld      a, (ix+33)
                cp      (ix+16)
                ret     nz
                ld      a, (ix+34)
                cp      (ix+17)
                ret     nz
                ld      a, (ix+35)
                cp      (ix+18)
                ret
; bdos_entry — BDOS dispatcher (written into the SYSTEM sysvar by INIT).
; CP/M-compatible calling convention (MSX2 TH, MSX-DOS BDOS conventions):
;   in:  C = call number, DE = FCB pointer (for FCB calls)
;   out: A = result
; Every function goes through ONE table, bdos_tab (kernel.asm); one not in it answers
; A = $FF. The table scan hands the handler DE, C and the caller's HL; A and B are the
; scan's -- every handler loads them before use. The file state lives in the caller's FCB,
; as MSX-DOS keeps it. See disk/PROVENANCE.md §BDOS interface.
bdos_entry:
                ei                          ; also for a caller that had interrupts off: evidence/callints_probe.out
                push    hl
                ld      hl, bde_ret         ; the function returns there
                ex      (sp), hl
                call    dc_ok               ; only this call's disk error counts
                ld      a, c
                jp      bdos_more2          ; bdos_tab's scan (kernel.asm)
; ms_close -- the file at PTRFIL closed: its block's mode := 0, PTRFIL := 0. Out A = 0, HL = 0.
ms_close:
                ld      hl,(PTRFIL)
                xor     a
                ld      (hl),a
                ld      h,a
                ld      l,a
                ld      (PTRFIL),hl
                ret
; clk_wr2 -- the number A as two digits: the high one to the clock chip's register C, the low one below it; C - 2.
; Trashes A, B.
clk_wr2:
                ld      b, -1
cw_ten:
                inc     b
                sub     10
                jr      nc, cw_ten
                add     a, 10
                push    af
                ld      a, b
                call    clk_wr1
                pop     af
; clk_wr1 -- the clock chip's register C := A (its low four bits), C - 1. A, B kept. clk_wr_a: register A, the value pushed.
clk_wr1:
                push    af
                ld      a, c
                dec     c
clk_wr_a:
                out     (CLK_REG), a
                pop     af
                out     (CLK_DATA), a
                ret
; far_io -- dskio_any's other half: AF on the stack. As dskio, any transfer drops the data buffer's tag.
far_io:
                call    dbt_clr
                call    med_c
                pop     af
; fio_regs -- DSKIO of the disk ROM the selected drive belongs to, its registers as they are. IX, IY kept. That ROM may use
; ($F34D) = FAT_MBUF for itself: the next use of the directory reads its sector again.
fio_regs:
                call    dtag_clr
                push    ix
                ld      ix, $4010
                call    far_call
                pop     ix
                ret
; ed_at -- HL := ED_LINE + B.
ed_at:
                ld      a, b
                add     a, low ED_LINE
                ld      l, a
                adc     a, high ED_LINE
                sub     l
                ld      h, a
                ret
; fat_total_clusters: DE = total clusters, Cy = 0 (fat_mount's).
fat_total_clusters:
                ; from the mounted drive's DPB; no boot-sector read, so no failure (Cy = 0, which every
                ; caller's `ret c` expects).
                ld      e, DPB_MAXCLUS
                call    dpb_w
                inc     de                  ; clusters + 1 -> + 2
                or      a
                ret
; NAME's old file not found (hkn_a, disk/kernel-filecmd.asm).
hkn_nf:
                xor     a                   ; 0 = old file not found -> ERR 53
                jp      hkn_done
; a0_ix -- IX = FCB #0 (dout_slot0), channel #0's FCB (ASCII LOAD / MERGE / SAVE ,A).
; Clobbers A, DE, HL.
a0_ix:
                call    dout_slot0
hl_ix:                                      ; IX := HL
                push    hl
                pop     ix
                ret
; din_fill -- the record := the file's next (up to) 256 bytes, read by the kernel's RDBLK as the CF-3300's Disk
; BASIC reads its buffer: the DTA := the record (block+9), DE := the channel's FCB (record size 1, so the random
; record is the byte offset), HL = 256. RDBLK delivers what the size leaves, moves the random record past it
; and walks the chain from the FCB's running cluster (+28 / +30). The position (+6) is the caller's. out: CF =
; nothing read: Z = the end, NZ = this read failed, A = its code. An older failure's code in DISKOP_ERR does not count, so it is
; cleared first. IX = the row (kept).
; Evidence: evidence/AE_basbdos_regs.out (RDBLK HL = 256, DTA = the buffer).
din_fill:
                ; The end is answered without a read: the random record never passes the size, so "equal" is the
                ; end, and a read there would still seek its sector (a wasted sector read per EOF(), a wrong
                ; error 70 in an ejected drive). 24 bits: a floppy file's size never reaches +19.
                call    rr_at_size          ; (kernel-errtext.asm)
                scf
                ret     z                   ; RR = the size: the end
                call    dc_ok
                call    rnd_rec             ; HL = the record
                ex      de, hl
                ld      hl, 256
                call    rd_blk              ; HL = the bytes delivered
                ld      a, h
                or      l
                ret     nz                  ; CF clear: bytes to read
                call    derr
                scf
                ret
FAR_PART        defl    9
                include "far.asm"
                ds      $4558 - $, $00      ; anchor the canonical address
                ret                         ; $4558: a COMMAND.COM-load kernel entry, no body: returns at once
; --- MSX-DOS-1 kernel FCLOSE-finaliser entry: $456F (disk/docs/bdos/FCLOSE.md, Kernel entry) ---
; The RAM kernel implements the FCB write tier (FMAKE/WRSEQ/FCLOSE) itself and calls three
; page-1 canonical worker entries for it. This one, the FCLOSE finaliser, runs our own
; bdos_close (nothing to do for a file only read, else the held sector, the entry and the FAT); only the call-target address was pinned black-box (ret = $D88A dispatcher
; class, DE = IY = $DA40 kernel FCB pointer), no stock algorithm decoded.
k47b2_eof:
                pop     de
                ld      a, 1                ; A = $01: EOF first
                ret
; ho_stack -- the hand-over's stack, BASIC's own from its top (hrunc_tail), and the layout written again: the stack of before may
; have been where file 0's block and the table are since the last claim, and $7D31 leaves both alone. Clobbers F, BC, DE, HL.
ho_stack:
                pop     hl
                ld      sp, (STKTOP)
                push    hl
                ld      hl, (HIMEM)
                jp      lr_abs
; rnd_rec -- HL = the channel's RECORD, its block's +9 (FCH_HDRSZ): where the CF-3300
; keeps it and where FIELD points a variable's descriptor. IX = the row (dout_blk
; finds the block through FILTAB). Clobbers nothing else.
rnd_rec:
                call    dout_pos            ; HL = block+6
                jp      hl_3                ; block+9
                ds      $456F - $, $00      ; pad up to the pinned $456F FCLOSE-finaliser entry
k_456F:                                     ; $456F: BDOS $10 FCLOSE canonical entry
; bdos_close: FCLOSE's body.
; A file written since FOPEN / FMAKE (+24's 40h cleared, fcb_mark_written): the held sector out, then the root entry at
; the FCB's index (+25), when it still carries the FCB's name in any case: +22 the time, +24 the date, +26 the first
; cluster, +28 the size, all from the FCB; the entry's one write, then the FAT. A never-opened FCB whose entry 0 has
; another name: $FF, nothing written (evidence/bdosunop_run3.out).
;   in: DE = the FCB; out: A = $00 ok (or nothing to do) / $FF, with the carry
bdos_close:
                call    fcb_ixn             ; IX = the FCB, its drive
                ld      a, (ix+24)
                and     $C0                 ; Cy = 0
                jr      nz, cr_end          ; not written, or a device
                call    dbuf_flush
                call    mnt_if              ; a mount if one is due
                jr      c, cr_end
                call    root_pos_ix         ; the entry's sector and its place in it
                push    hl
                call    rs_mbuf
                pop     hl
                jr      c, cr_end
                call    fre_mbuf            ; HL = the entry
                push    ix
                pop     de
                ld      b, 11
ccd_lp:
                inc     de
                ld      a, (de)
                call    toupper
                cp      (hl)
                inc     hl
                scf
                jr      nz, cr_end          ; another name: not this file's entry
                djnz    ccd_lp
                ld      bc, 11
                add     hl, bc
                ex      de, hl              ; DE = the entry + 22, HL = the FCB + 11
                add     hl, bc              ; the FCB + 22
                call    ldi2                ; the time
                ld      bc, -4
                add     hl, bc
                call    ldi2                ; +20: the date
                ld      bc, 4
                add     hl, bc
                call    ldi2                ; +26: the first cluster
                ld      bc, -12
                add     hl, bc
                call    copy4               ; +16: the size
                call    root_pos_ix         ; DE = the entry's sector again
                call    fws_mbuf
                call    nc, img_flush
cr_end:
                sbc     a, a                ; A = $00, or $FF with the carry
                ret
; cc_basic -- ^C at a $F37D line input under Disk BASIC: to READYR ($409B), the BASIC ROM's
; published warm start (MSX2 TH ch. 2), in the main ROM's slot (EXPTBL's first byte -- an
; expanded slot 0 too). Never returns: READYR rebuilds the stack and prints the prompt.
cc_basic:
                ld      ix, $409B           ; READYR
                                            ; CALSLT, IYh = the main ROM's slot
; --- calbak: ONE inter-slot call back into main page 1 (MSX2 TH) ------------
; IX = the main page-1 target, an MS-BASIC published address. A / HL / DE / BC
; pass through in both directions (measured on the references); IY is ours and IX is consumed.
; It returns with interrupts ON: CALSLT returns DI and the FDC driver keeps the caller's state per
; sector, so without the `ei` every disk verb that called back would run masked to its end (TIME
; stands still, typed keys are lost). Every caller is a BASIC-facing hook handler; the one that hands
; over to MSX-DOS masks again itself (hsy_end).
; Evidence: evidence/verbclock_run.out, evidence/xslot_abi.py@75c35e018.
calbak:
                ld      iy,(EXPTBL-1)   ; IYh = main-ROM slot id (MSX2 TH idiom)
                call    CALSLT
                ei
                ret
; sys_stmt -- CALL SYSTEM, reached from the header's STATEMENT handler (stmt_hdl).
; In: stmt_hdl's frame (text pointer pushed), PROCNM = the name. On a match jumps to the CALL SYSTEM
; body (hsy_end, disk/kernel-basent.asm) with HL = the text after the name; otherwise CF = 1 (not ours).
sys_stmt:
                ld      de,hsy_name         ; "SYSTEM",0
                call    nm_cmp
                jr      z,ss_yes
sh_no:                                      ; (also disk/fat.asm's `pop hl / scf / ret` exit)
                pop     hl
                scf
                ret
; off_sec -- HL := (A with the carry added : HL) >> 9, a byte offset's sector.
off_sec:
                adc     a, 0
                ld      l, h
                ld      h, a
; hl_shr1 -- HL >>= 1 (Cy = the bit shifted out; A and the rest kept).
hl_shr1:
                srl     h
                rr      l
                ret
ss_yes:
                pop     hl                  ; the text after the name
                jp      hsy_end
; dbuf_drop -- forget the held sector unwritten (BASENT's text overwrites FAT_DBUF; the
; unclosed file's last sector is lost there, as ruled). HL kept.
dbuf_drop:
                xor     a
                ld      (DBUF_HELD), a
                ret
; --- MSX-DOS-1 kernel FMAKE-worker entry: $461D (disk/docs/bdos/FMAKE.md, Kernel entry) ---
; The RAM kernel's BDOS $16 FMAKE handling calls this page-1 entry with the convention
; bdos_create already expects (DE = FCB pointer, FCB+1 = 11-byte 8.3 name; pinned black-box,
; ret = $D88A dispatcher class, DE = IY = $DA40), so the body is a direct tail call.
                include "kernel-sysstmt.asm"  ; sys_stmt: CALL SYSTEM under another BASIC
; ed_save -- the line into the buffer: [+1] := B, [+2..] := ED_LINE's B characters. Out: HL past the last.
; Keeps BC; trashes A, DE.
ed_save:
                pop     de                  ; [return], [the buffer]
                pop     hl
                push    hl
                push    de
                inc     hl
                ld      (hl), b
                inc     hl
                ex      de, hl
                ld      hl, ED_LINE
                ld      a, b
                or      a
                jr      z, esv_0
                push    bc
                ld      c, b
                ld      b, 0
                ldir
                pop     bc
esv_0:          ex      de, hl
                ret
; swr_grow -- the record (FCB record R) ended past the file's bytes: the FCB's size becomes (R + 1) * 128 (3 bytes: a
; 720 KB disk; byte 3 stays 0). Never called for a record inside the file, whose size stands. Clobbers A, DE, HL.
swr_grow:
                call    fcb_rec
                inc     hl
                xor     a
                call    hl_shr1
                rra                         ; H:L:A = (R + 1) * 128
                ld      (ix+16), a
                ld      (ix+17), l
                ld      (ix+18), h
                ret
                ds      $461D - $, $00      ; pad up to the pinned $461D FMAKE-worker entry
k_461D:                                     ; $461D: BDOS $16 FMAKE canonical entry
; bdos_create_body ($16) -- FMAKE. Contract: disk/docs/bdos/FMAKE.md (the oracle's entry
; fields). Mounts the volume, then finds or makes a root-directory slot for the fresh entry.
bdos_create_body:                       ; [bdos_create, bdos_create_failpop) — ends in ret
                call    dev_open        ; the FCB's drive (a device name: answered there)
                push    de              ; FCB across fat_mount
                call    fat_mount
                pop     hl              ; HL = FCB (pop leaves the flags alone)
                jp      c, bsw_err      ; A = $FF
                call    fcb_clear_tail  ; FCB +16..31 := 0 (HL kept)
                inc     hl              ; HL = FCB+1 = 8.3 name
                call    fmk_dir         ; free an old file's chain, find/make a dir slot, write the entry
                jp      c, bsw_err                  ; A = $FF
                call    fmake_fcb_fill  ; FCB +20..21, +24, +25
                ; SEQWRITE derives its state per call (swr_pos): no cursor reset here.
                xor     a                   ; A = $00 success
                ret
; wrrnd_ext: WRRND / WRZER past the end of the file. rrnd_position refuses there, yet the CF-3300 writes it.
; WRBLK already grows a file from the FCB's own state (mnt_if / wroe_ext) and leaves the sectors an
; extension skips unwritten, which is WRRND's face on the CF-3300 (the disk's bytes kept). So: one record
; of 128 bytes by wrblk_body (wr1_at), then WRRND's own success tail; a failure keeps WRBLK's A (1 full, 2 I/O). A record past
; 1 MB: wrblk_huge answers disk full, A = 1. IX = the FCB copy (wrrnd_body set it).
; Evidence: probes/disk/wrzer.asm, evidence/bdosx9_stock.out, evidence/wrzer_stock3.out, evidence/WRRND_fdc.out.
wrrnd_ext:
                call    get_rr
                call    wr1_at
                jp      z, wrrnd_ok
                                            ; (disk/kernel-errtext.asm)
; A refused WRRND answers as the CF-3300's: HL = A (L 1 on a full disk; an I/O error's L is unmeasured).
                ld      h, 0
                ld      l, a
                jp      rrnd_finish
; dsl_bcheck -- E = the drive about to be selected, 0 / 1: `Bad drive name` when there are not that many logical
; drives; one drive after a CTRL boot, as on the CF-3300. Clobbers A.
; Evidence: evidence/bootctrl_run.out.
dsl_bcheck:
                ld      a, (DRVCNT)
                dec     a
                cp      e
                ret     nc
                ld      a, 62               ; Bad drive name
                jp      hdg_raise           ; raises; never returns



