; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm (build with `pasmo -I disk`).
; The MSX-DOS-1 kernel's entry bodies, the BASIC-extension hook bodies and the
; routines that connect them. Contents: the kernel entries at their canonical
; addresses ($4FB8 SFIRST .. $55FF VERIFY: console, date, login, DSKRST,
; SETDTA, GETALLOC and the rest); the BDOS dispatch table bdos_tab and the
; $F37D door (install_f37d); media-ID geometry (fat_geom_read, fat_media);
; the BASIC hooks (hk_*: KILL, NAME, COPY, FILES, FIELD, LSET/RSET, DSKF,
; DSKI$/DSKO$, BSAVE/BLOAD to disk, tokenised and ASCII LOAD/SAVE, the
; MKI$/CVI conversions, the disk error texts); the file-channel engine for
; OUTPUT, INPUT and RANDOM files (dout_*, hk_dget); CALL FORMAT and
; CALL SYSTEM; BASENT and the DOS date; init_gate, install_basic_hooks,
; layout_rebuild and hrunc_h (the INIT and H.RUNC phases); dskchg_body,
; dskio_ext, dskfmt_body and fmt_dos; p0_env_tab, the page-0 vector table.
; The shared FAT engine bodies (fat-prim, fat-delete, fatio and the save/load
; disk writers) are included from basic/*.inc inside this file.
; The ROM is laid out around pinned addresses, so a routine's position here
; often reflects where its bytes fit rather than what it belongs with.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- MSX-DOS-1 kernel continuation entry: $50A9 ($4000 + $10A9; a3 §8.26/§8.27) -
; The relocated kernel CALLs $50A9 right after publishing its BDOS vector; on the
; genuine CF-3300 this disk-ROM routine (`CALL $472D` + work-area setup) reaches A>.
; Our code ends far below $50A9, so the entry is positioned with a `ds` fill (like
; $4030). We reproduce the BLACK-BOX contract (disk_probe_dosboot_50a9.py):
;   side effect : W50A9_WRKB ($F242) := $00   (the only non-stack write observed)
;   returns     : A=$00, F=$42 (Z+N) ; DE=IX=$F1AA ; HL=$F359 ; BC, IY preserved
; `sub a` yields exactly A=$00 / F=$42 ($42 = Z|N: 0-0 sets Z+N, clears S/H/PV/C); the
; following loads do not disturb the flags, so the exit AF is exact. Inputs ignored
; (the kernel passes AF=C340 BC=0000 DE=DC80 HL=D606 IX=F195 IY=C0AB; none consumed).
; 🐌 D-RECSLOW (2026-11-05): frnd_locate's chain EXTENSION. It was a read + two writes per mark
; and per link, ~6 FDC commands a cluster: `PUT #1,32767` at LEN=1 issued 451
; where the CF-3300 issues none before CLOSE (scratchpad/recslow_fdc.out); D-RECSLOW
; held the FAT sector across the call (FAT_DEFER bit 0) and wrote it once at the end.
; 🔨 D-COPYSLOW step 3 S3 (2026-12-01): every mark and link only dirties the RAM image
; (fat_write_fat_entry), and the FAT goes out at the channel's CLOSE (hcc_entry ->
; fat_dir_update -> img_flush) -- the CF-3300's "none before CLOSE". frl_defer /
; frl_flush / frl_xdone / frl_xfail are gone with the hold. No chain read past the
; first new cluster: a fresh cluster's successor is the chain's end.
; in: GP_CLUS = the chain's last cluster, GP_CLIDX = clusters still to add - 1.
; 🔨 D-FULLWRITE (3) (2026-12-02): first, do they all fit? The CF-3300's PUT on a disk that cannot hold the
; record claims nothing (DSKF unchanged, the entry's cluster 0); zerobas claimed what fitted and kept it
; (scratchpad/AE_putfull.out). frl_fits counts once; the loop is frl_xlp.
frl_ext:
                call    frl_fits
                ret     c                   ; disk full (66 pending), nothing claimed
frl_xlp:
                ld      hl, (GP_CLUS)       ; Q4: from the chain's last cluster
                call    fat_alloc_cluster   ; HL = the new cluster, its EOC in the image
                ret     c                   ; disk full (66 pending) / drive B's write failed
                push    hl
                ex      de, hl
                ld      hl, (GP_CLUS)       ; HL = the last cluster, DE = the new one (slice B's room, 1 B)
                call    fat_write_fat_entry ; link it (in the image)
                pop     hl
                ret     c
                ld      (GP_CLUS), hl
                ld      hl, (GP_CLIDX)
                ld      a, h
                or      l
                dec     hl                  ; (`dec` / `ld` keep Z)
                ld      (GP_CLIDX), hl
                jr      nz, frl_xlp
                jp      frl_done
; frl_fits -- D-FULLWRITE (3): are GP_CLIDX + 1 clusters free? CF = no, with ERR 66 pending (fac_full's, as a
; failed fat_alloc_cluster left it). The count is fcf_count's over the RAM image, with NO mount: frnd_locate
; has walked that image already (fat_count_upto's mount fails where nothing mounted -- tests/test_rand_extend.py
; sets the image up by hand). Clobbers AF, BC, DE, HL.
frl_fits:
                ld      bc, (GP_CLIDX)
                inc     bc
                call    fcf_count           ; DE = the free clusters, counted up to BC (kept)
                ex      de, hl
                or      a
                sbc     hl, bc              ; CF iff free < needed
                ret     nc
                jp      fac_full
; install_br6 -- install_dos_env's last piece (D-CALSLTP0): br6, the page-1/2 CALSLT,
; LDIR'd on from where br5 ended (DE runs on). Here for room.
install_br6:
                ld      hl, br6_tmpl
                ld      bc, br6_end - br6_tmpl
                ldir
                ret
; (moved here from kernel.asm by the D-DSKFMT defrag)
; 🔨 D-COPYSLOW step 3 S2 (2026-12-01): the window test (60 interrupts since D-DSKCHGTIME) is dsk_aged now (in $747B's fill), shared with mnt_keep
; (fat_mount's skip).
dskchg_body:
                call    dsk_aged
                jp      c, dc_unk           ; "unknown": the DPB refreshed, B = 0
                ld      b, 1                ; "unchanged"
                xor     a                   ; A = 0, Cy = 0
                ret
; (moved here from runtime.asm by the D-DSKFMT defrag)
; --- conin_body - the $5445 CONIN canonical entry (M22a) --------------------------
; Blocking read: CHGET ($009F), then echo via conout_body (E=char, its ABI) —
; the published BDOS $01 CONIN contract (read-with-echo). BC/DE/HL preserved;
; A holds the char (bb_conout's A:=E return; the caller's E is popped back).
; CLEAN-ROOM: published CONIN contract (map.grauw.nl) + our own CHGET/conout_body
; primitives; no oracle bytes.
; 💰 D-DSKFMT carve 15: the read is innoe_body's (the same CHGET with the same paging).
conin_body:
                push    de                  ; D-DISKREREAD (2026-11-26): DE alone -- innoe_body
                                            ; keeps BC/DE/HL and bb_conout BC/HL; 4 B
                call    innoe_body          ; A := char, BIOS paged back out
                ld      e, a                ; echo via conout_body (E = char, its ABI) --
                call    bb_conout           ; through bb_conout: A := E after it. conout_body's
                                            ; TAB answers A 0 (the DOS CONOUT's, measured); CONIN
                                            ; returns the key, $09 too (D-F37DCONIN, CONIN.md R-BC-CTRL)
                pop     de
                ret
; dsk_chan_ok -- a DISK file opens only as #1-#6: the CF-3300's six FCB slots (measured: with MAXFILES=15, OPEN of
; a disk file AS #7 or #15 is "Bad file number", 52, even with nothing else open; "CRT:" AS #7 opens -- D-DISKFNUM6,
; D-COPYSLOW step 1b). hk_fmake's (the other three check in hk_openfind, fat.asm): returns when FCH_ACTIVE < 7; otherwise drops its
; own return and fails the OPEN with 52 pending (sub2's fo_fail releases the channel and raises it).
dsk_chan_ok:
                ld      a, (FCH_ACTIVE)
                cp      7
                ret     c
                jp      hof_bfn             ; 52 pending, our return dropped, hfm_fail (disk/fat.asm; D-FOREIGNBASIC's room)
; dop_fill -- the FCB at IX as both OPENs build it: +0 the default drive, +1..11 the name
; (DISK_FCB_NAME), +12..+36 zero (the FCB; step 1b: nothing past it), RS (+14) = 1 -- a
; record is a byte, so the random record +33 is a byte offset. Factored out of dout_open
; (D-COPYSLOW 2.4b-5 S6b): f0_fill builds FCB #0 the same way. Clobbers A, B, DE, HL.
dop_fill:
                push    ix
                pop     de
                xor     a
                ld      (de), a             ; +0: the default drive
                inc     de
                ld      hl, DISK_FCB_NAME
                call    ldir_11
                ex      de, hl
                ld      b, 37-12            ; +12..+36: zero
dop_z:
                ld      (hl), a
                inc     hl
                djnz    dop_z
                inc     a
                ld      (ix+14), a          ; RS = 1
                ret
; kr_copy -- D-COMLOAD (2026-12-02): k47b2_run's copy (disk/kernel.asm), here for room: BC bytes HL ->
; (RDBLK_DST), the pointer moved; out Cy = 0 (k47b2_run's "a run went in"). A page-1 DTA goes through
; P1_BLIT, which gives F back as it took it; any other is an LDIR, which leaves Cy alone. The page test is
; an `xor`, not a `cp`: `cp $40` left Cy = 1 for a page-0 DTA -- COMMAND.COM's $0100 -- and the byte path
; then took one more byte on top of the run (test_comload_run.py caught it).
kr_copy:
                ld      de, (RDBLK_DST)
                ld      a, d
                and     $C0
                xor     $40                 ; Z: page 1; Cy = 0 either way
                jr      nz, kc_ldir
                call    P1_BLIT
                jr      kc_put
kc_ldir:
                ldir
kc_put:
                ld      (RDBLK_DST), de
                ret
; get_rr -- HL := the FCB copy's random record r0 / r1 (+33 / +34). Flags kept. (D-P1NONEXP's room, 2026-12-03)
get_rr:
                ld      l, (ix+33)
                ld      h, (ix+34)
                ret
; hk_fn_exit -- D-FOREIGNBASIC step 2 (2026-12-03): a FUNCTION hook's exit under any BASIC. The result is in DAC typed
; by VALTYP; SP = the handler's entry SP. Drops the CALLF frame -- 3 words, 7 when this ROM's slot is expanded: the
; references' (scratchpad/AE_xcallf.out), and C-BIOS's since D-CALSLTSTACK -- and BASIC's own `call` word (MS-BASIC's,
; measured: scratchpad/AE_fbdskf_all.out), then RDPRIM ($F380, page-3 RAM on every BIOS: `out ($A8),a / ld e,(hl) /
; ld a,d / out ($A8),a / ret`) puts page 1 back on BASIC (slot 0) and its `ret` lands in BASIC's evaluator.
hk_fn_exit:                                 ; in: DE = the HL BASIC gets back (DSKI$: the text past `)`)
                ld      hl, 8               ; 3 CALLF words + BASIC's
                ld      a, (HOOK_SLOT)
                rla                         ; Cy = this ROM's slot is expanded
                jr      nc, hfx_drop
                ld      l, 16               ; 7 + 1
hfx_drop:
                add     hl, sp
                ld      sp, hl
                ex      de, hl              ; HL := DE (RDPRIM reads D and (HL), keeps HL)
hfx_page:                                   ; (fb_stmt_end: the same page switch, NEWSTT pushed)
                in      a, ($A8)
                and     $F3                 ; page 1 := slot 0, BASIC's
                ld      d, a                ; RDPRIM writes A, then D: both the same
                jp      $F380               ; RDPRIM -> BASIC
; 📍 D-FOREIGNBASIC step 1a (2026-12-04): moved here from the $607B..$75A5 region, where dke_bad follows it, for the room in front of $75A5.
; hke_pr -- print the 0-ended string at HL through CHPUT; A = 0, HL past the 0.
hke_pr:
                ld      a, (hl)
                inc     hl
                or      a
                ret     z
                call    CHPUT
                jr      hke_pr
                ds      $4E4B - $, $00  ; pad to the $4E4B kernel veneer (was $50A9 fill)
                jp      k_4E4B          ; $4E4B: COMMAND.COM-load kernel veneer
; 📌 In the $4E4E..$4EDE fill (check_disk_walls, 2026-10-21).
; --- the $F37D door: a 5-byte CALLF at $F331, as on the CF-3300 (oracle: scratchpad/door_probe.py; MSX2 TH CALLF) ---
; $F37D jumps to F37D_DOOR = `RST 30h / HOOK_SLOT / bdos_entry / RET`. Measured (2026-11-28,
; scratchpad/door_probe.py): the CF-3300's door at $F331 reads page 0's $0030-$0032 and, with page 0 =
; RAM holding our own trap at $0030, runs that trap -- a plain CALLF through whatever page 0 offers, no
; page-0 test. The caller provides the CALLF: the BIOS from BASIC, MSX-DOS's page 0 (zerobas lays
; BR_CALLF there, p0_env_tab) and a boot code's page 0 (the same table). It replaces D-BDOSBASIC's 28 B
; stub at $EFDA (page-0 test -> CALSLT, else BR_BDOS), which sat in the CF's media-check buffer span.
; IX / IY come back as the host's CALLF leaves them (the CF-3300's door returned IX = $F195 too).
install_f37d:
                ld      hl, F37D_DOOR
                ld      (hl), $F7           ; RST 30h (CALLF)
                inc     hl
                ld      a, (HOOK_SLOT)
                ld      (hl), a             ; this ROM's slot
                inc     hl
                ld      (hl), low bdos_entry
                inc     hl
                ld      (hl), high bdos_entry
                inc     hl
                ld      (hl), $C9           ; RET
                jp      install_p1blit  ; D-P1RDBLK: dskio's page-1 bounce, every host
; 💰 D-DISKCARVE (2026-11-07): three BDOS bodies moved here from disk/runtime.asm's
; $782B..$7F7C region (15 B), which the int_h_hiram template's ENASLT fix needed
; (D-SDSBOOT). Entered only by `jp` from the BDOS dispatch; this pad was empty and
; never entered (scratchpad/padwatch_4ede.out, the ten DOS suites).
; (cpmver_body moved to the hole in front of $607B by D-CALSLTP0, whose install
; needed this region's bytes.)

; --- login_body - the $504E LOGIN canonical entry (M22a) -------------------------
; A := the online-drive bitmap (1 << DRVCNT) - 1, the published LOGIN contract
; (map.grauw.nl), derived from our OWN DRVCNT cell ($F347, =2 here) rather than
; a hardcoded constant. B := 0. Only B (the loop counter, no longer needed once
; the shift is done) is clobbered besides A/HL — C/D/E (§5.3) are never touched.
; (stime_body moved to the hole in front of $75A5 by D-F37DSETDATE: it checks the time now)

; --- verify_body - the $55FF VERIFY canonical entry (M22a) -----------------------
; A := E (the published VERIFY contract: echo the requested on/off flag); B
; passes through untouched (§5.3). NO-OP SETTER BY DESIGN, and this is the
; FAITHFUL choice — RESOLVED 2026-07-04 (remaining-spec §5.4, was open): stock
; MSX-DOS 1 has NO verify-after-write effect (black-box: a VERIFY-on WRABS issues
; exactly the same single $4010 DSKIO write as a VERIFY-off WRABS, zero read-back —
; probes/disk/verifyx.asm). So neither persisting E nor coupling a verify-read into
; the write path is needed; doing so would make ours LESS faithful (extra reads
; stock never does) and is pointless on the emulator target (writes cannot fail).
; D-DSKFMT: the boot sector a format writes -- the BPB (each choice's fields set by
; dskfmt_body), then OUR loader at $C01E: with Cy = 0 nothing to set up; with Cy = 1
; it loads MSXDOS.SYS at $0100 through the BDOS at $F37D (FOPEN, SETDTA, RDBLK of up
; to $3F01 bytes at a record size of 1) and jumps there, IX (the DPB pointer the disk
; ROM hands MSXDOS.SYS) kept; without MSXDOS.SYS it returns and the disk ROM goes on
; to BASIC. Written for this format; nothing of the CF-3300's boot code.
fmt_boot:
                db      $EB, $FE, $90, "MSX_01  "
                dw      512
                db      0                   ; sectors / cluster (set)
                dw      1                   ; reserved
                db      2                   ; FATs
                dw      0, 0                ; root entries, total sectors (set)
                db      0                   ; the media ID (set)
                dw      0, 9, 0, 0          ; sectors / FAT (set), / track, sides (set), hidden
                ret     nc
                push    ix
                ld      de, BOOT_LOAD + fmt_bfcb - fmt_boot
                ld      c, $0F
                call    $F37D               ; FOPEN
                inc     a
                jr      z, fmt_bnone
                ld      de, $0100
                ld      c, $1A
                call    $F37D               ; SETDTA
                ld      hl, 1
                ld      (BOOT_LOAD + fmt_bfcb - fmt_boot + 14), hl
                ld      h, $3F              ; HL = $3F01 records of 1 byte
                ld      de, BOOT_LOAD + fmt_bfcb - fmt_boot
                ld      c, $27
                call    $F37D               ; RDBLK
                pop     ix
                jp      $0100
fmt_bnone:
                pop     ix
                ret
fmt_bfcb:
                db      0, "MSXDOS  SYS"
FMT_BOOTLEN     equ     $ - fmt_boot
; rh_init -- INIT's half of D-PUTCACHE (disk/init.asm's init_p2 calls it): no sector
; held. Keeps A (INIT's 0 is still needed after the call). Here, AFTER FMT_BOOTLEN (not
; part of the boot template), since D-DISKROMHOST took its bytes in front of $75A5 for
; hrunc_h. (Before that: in front of $543C until D-F37DSETDATE, and disk/fat.asm's $47C1
; fill until D-WRZER.)
rh_init:
                ld      hl, 0
                ld      (RND_HSEC), hl
                ld      (DBUF_DIRTY), hl    ; D-WPFILE (a) S4: no WRSEQ sector held
                ret
; dpb_boot_b -- INIT, right after drive A's GETDPB (D-COPYSLOW 2.4b-1b): drive B's DPB at $F1AA from the
; same mount -- the CF-3300 has both DPBs built at boot (dpbb_probe.py: B = A's fields, +0 = 1). One
; physical drive, so B starts as the disk A just read. Out: DSK_CURDRV = 0 again (A holds the drive).
dpb_boot_b:
                ld      a, 1
                ld      (DSK_CURDRV), a
                call    dpb_mnt             ; dpb_ptr -> $F1AA, +0 = 1, the encoding; A = 0 back
                ld      (DSK_CURDRV), a
                ret
; dbt_clr -- D-COPYSLOW 2.4b-2 S1: SEQREAD's data-buffer tag := nothing ($FFxx: no logical sector reaches it).
; Called by dskio at every transfer. Not by bb_mark, which overwrites SECTOR_BUF with the BASIC-entry trampoline
; without a transfer (its region had 2 B): a stale hit would need a SEQREAD tag to survive the switch into BASIC
; and a $F37D SEQREAD on an FCB opened before it -- under MSX-DOS that FCB is in page-0 RAM, the BIOS once BASIC
; runs, and the boot path loads MSXDOS.SYS with RDBLK, not SEQREAD. Trashes A.
dbt_clr:
                ld      a, $FF
                ld      (DBUF_TAG + 1), a
                ret
; (moved here from the $46E6 region by D-DISKCARVE for D-FULLWRITE (3), 2026-12-02; reached only by its two
; `call`s in hk_rdmain's caller)
hr_rdmain:
                ld      a, (EXPTBL)         ; the main ROM's slot (MSX2 TH: EXPTBL's first byte)
                jp      RDSLT
                ds      $4EDE - $, $00  ; pad to the $4EDE kernel veneer
                jp      k_4EDE          ; $4EDE: COMMAND.COM-load kernel veneer
; 📌 In the $4EE1..$4FB8 fill (check_disk_walls: the largest hole, 2026-10-21).
; --- D-BDOSBASIC slice 1: more BDOS functions for $F37D (oracle; MSX2 TH BDOS table)
; A boot loader running in the boot code's environment (page 1 = this ROM) calls
; these too: ROBOCOP calls $09, $1A, $11, $0F, $27 and runs on the CF-3300
; (scratchpad/bootpath_robocop_bdos.out). SFIRST / SNEXT are the kernel's own root
; walk, which fills the DTA through the work-area cell $F23D -- the cell the CF-3300's
; own SETDTA writes from BASIC (scratchpad/bdos_dtacell.out: $D100), so SETDTA sets
; it too. STROUT is the resident '$'-string printer. Anything else: A = $FF, as before.
; (bdos_more's three tests are bdos_tab rows since D-DSKFMT carve 19.)
bdos_setdta_body:
                ld      (BDOS_DTA), de
                jp      setdta_cache_body   ; ($F23D) := DE; ret (D-DISKCARVE 2026-12-02, 2 B)
; --- D-MEDIAID: a disk's geometry comes from its MEDIA ID, not its BPB (oracle) ---
; Both references (the CF-3300; the VG-8020 + NMS 1200) read a disk whose boot
; sector BPB is damaged or ALL ZERO, and lose one whose FAT starts with another
; media ID than the layout's (scratchpad/bpbrule_probe.py). The geometry is the
; standard format of the media ID in the FAT's first byte -- logical sector 1,
; the format's single reserved sector before it -- and the BPB is not read.
; fat_geom_read -- fat_mount's read: logical sector 1 into FAT_DBUF and, when its
; first byte is a media ID, that format's BPB fields over it; otherwise the boot
; sector, BPB and all. Out: CF = 1 on a read error.
; 🔨 D-COPYSLOW step 3 S2 (2026-12-01): the drive select (DK_FCB_DRV -> dsel_bdos) moved to mnt_keep, which
; runs first: the swap prompt must come before the skip's test (a swap invalidates the image).
fat_geom_read:
                ld      de, 1               ; logical sector 1: the FAT, media ID first
                call    rd_mbuf             ; D-WPFILE (a) S2: the mount's sectors into $EB95, not over file data
                ret     c
                call    fat_media
                ld      a, (FAT_MBUF)       ; D-SIDES: DSKIO seats by this media ID
                jr      nc, fgr_media
                ld      a, $F9              ; no media ID: the old 2 sides x 9 seating
                ld      (DSK_MEDIA), a
                ld      de, 0               ; boot sector = logical sector 0
; rd_dbuf -- read logical sector DE into FAT_DBUF. 💰 D-DSKFMT carve 24 (2026-11-10):
; `ld hl,FAT_DBUF / call read_sector` stood at seven sites; this tail is the one.
rd_mbuf:                                    ; D-WPFILE (a) S2: fat_geom_read's sector -> FAT_MBUF (rd_dbuf's
                jp      rs_mbuf             ; data-buffer callers call rs_dbuf directly now, the same 3 B)
; wr_sbuf -- write SECTOR_BUF to logical sector DE (carve 24: four sites).
wr_sbuf:
                call    dbuf_drop           ; D-WPFILE (a) S4: WRBLK / WRRND write the buffer: a held sector can only
                                            ; be THIS one (their read passed dbuf_chk) -- the write covers it (3 B)
wsb_hl:                                     ; (hkn_stamp's tail too: FAT_DBUF is SECTOR_BUF)
                ld      hl, SECTOR_BUF
                jp      write_sector
fgr_media:
                ld      (DSK_MEDIA), a      ; CF = 0: reached by `jr nc` alone, and fat_mount
                ret                         ; tests CF only (D-DISKREREAD 2026-11-26: no `or a`, 1 B)
; fat_media -- in: FAT_DBUF = logical sector 1. A media ID $F8..$FF there: its
; format's fields written over FAT_DBUF + 11 .. + 23 in the BPB's own layout (so
; fat_mount and getdpb read them as before), CF = 0. Otherwise CF = 1 and nothing
; written (own choice: no media ID, so the boot sector's BPB is the only clue).
; Trashes AF, BC, DE, HL.
fat_media:
                ld      a, (FAT_MBUF)       ; D-WPFILE (a) S2
                sub     $F8
                ret     c                   ; not a media ID
                ld      c, a
                add     a, a
                add     a, a
                add     a, c                ; A = 5 * index
                ld      e, a
                ld      d, 0
                ld      hl, fmd_tab
                add     hl, de
                ex      de, hl              ; DE = the format's entry
                ld      hl, FAT_MBUF + 11   ; D-WPFILE (a) S2
                call    fmd_02c             ; +11 $0200 bytes per sector, +13 sectors per cluster
                ld      (hl), 1
                inc     hl                  ; +14 reserved sectors, 1
                call    fmd_02c             ; +15 0 (its high byte), +16 FATs 2, +17 root entries
                ld      (hl), 0
                inc     hl                  ; +18 root entries' high byte
                call    fmd_copy
                call    fmd_copy            ; +19 total sectors
                ld      a, c
                add     a, $F8
                ld      (hl), a             ; +21 the media ID
                inc     hl
                call    fmd_copy            ; +22 sectors per FAT
                ld      (hl), 0             ; +23
                ret                         ; CF = 0: nothing from the `sub $F8` on sets it (D-DISKCARVE 2026-12-02, 5 B)
fmd_02c:
                ld      (hl), 0
                inc     hl
                ld      (hl), 2
                inc     hl
fmd_copy:
                ld      a, (de)
                ld      (hl), a
                inc     de
                inc     hl
                ret
; The standard formats: sectors per cluster, root entries, total sectors (LE),
; sectors per FAT. MEASURED on both references with the BPB all zero: where the
; root is (sectors per FAT) for all eight; where the data starts (root entries)
; for $F8, $F9, $FD and $FE. $FA / $FB / $FC / $FF's data start stayed unmeasured:
; openMSX did not seat those images' tracks where the format puts them.
fmd_tab:        db      2, 112, low 720,  high 720,  2  ; $F8 1 side, 80 tracks, 9 sectors
                db      2, 112, low 1440, high 1440, 3  ; $F9 2 sides, 80 tracks, 9 sectors
                db      2, 112, low 640,  high 640,  1  ; $FA 1 side, 80 tracks, 8 sectors
                db      2, 112, low 1280, high 1280, 2  ; $FB 2 sides, 80 tracks, 8 sectors
                db      1, 64,  low 360,  high 360,  2  ; $FC 1 side, 40 tracks, 9 sectors
                db      2, 112, low 720,  high 720,  2  ; $FD 2 sides, 40 tracks, 9 sectors
                db      1, 64,  low 320,  high 320,  1  ; $FE 1 side, 40 tracks, 8 sectors
                db      2, 112, low 640,  high 640,  1  ; $FF 2 sides, 40 tracks, 8 sectors
; --- MSX-DOS-1 kernel SFIRST/SNEXT dir-search entries: $4FB8/$5006 (M19) -------
; While processing BDOS SFIRST ($11) / SNEXT ($12) the relocated kernel CALLs these
; two page-1 disk-ROM entries to walk the root directory for entries matching the
; search FCB's 8.3 pattern. Both are our own $00 pad (inside the $4EE1..$50A9 fill,
; below the $50A9/$50C4/$50D5/$50E0 veneers), so before this the CALL NOP-slid into
; the $50A9 stub tail and returned a bogus "entry found" -> DIR hung (M19 §3). Each
; is inserted as an additional descending ds-anchor in this chain ($4FB8, $5006 slot
; in address order between $4EDE and $50A9), consuming existing pad -> net-zero.
; Black-box entry contract (M19 §2, callseq/capture, no stock CODE decoded): entry
; DE -> the kernel's search-FCB copy (drive byte + 11-byte 8.3 pattern, ?=$3F
; wildcard); the runtime DTA base lives in the fixed work-area cell $F23D (the
; kernel's current-DTA pointer, set via its own SETDTA before the search). Bodies
; (sfirst_body/snext_body/dirscan_match) live in the free tail; clean-room -- our
; own fat_mount/fat_find root-dir walk + published SFIRST/SNEXT contract. See
; docs/tier2-m19-spec.md.
; (frl_xdone / frl_xfail / frl_defer / frl_flush -- D-RECSLOW's exits and FAT_DEFER helpers for frl_ext,
; wroe_ext, ffds_alloc and SAVE's end -- are gone, D-COPYSLOW step 3 S3 (2026-12-01): no FAT write is held or
; deferred within a call any more; the image is dirty until img_flush.)
; (moved here from kernel.asm by the D-DSKFMT defrag)
; wrseq_writeback — M33 (tier2-m33-m32-fcb-position-spec.md §2.2): mirror the
; sequential-read iterator's position into the FCB in IX (the fixed base $DA40
; until D-BDOSFCB stage B, 2026-11-10; IX = DE at entry, which is $DA40 under
; MSX-DOS and the caller's own FCB from $F37D) after a DELIVERED RDSEQ record (wrseq_body's read branch calls
; this only when A=$00; see wrseq_body above). K = BDOS_SEQREC after this
; call's increment (records delivered so far, 1-based).
;   copy+32 (CR)          := K mod 128
;   copy+12 (EX)          := K div 128         (floppy -> fits a byte, §2.2)
;   copy+28/29 (word)     := FAT_CURCLUS       (cluster of the just-read record)
;   copy+30               := (K-1) div recPerClus, recPerClus = FAT_SECPERCLUS*RECPERSEC
; Does not touch copy+14/15/16/17/24/25/26/27/31 (already correct/out of scope,
; §2.2/§1). Leaf routine: preserves A (the caller's bdos_seqread exit code)
; across the whole body; trashes BC/DE/HL/IX (dead in wrseq_body at the call
; site -- bdos_seqread's own exit values are only A, per the dispatcher's
; H:=B,L:=A mirror rule already noted above). PLACEMENT: this position-free
; corridor (same class as fdc_entloop_body/p0_env_tab/ff_secloop above --
; 0 canonical entries, no FDC window, ample slack), not kernel.asm's own tail
; (which is already tight against the $7F80 FDC-window guard).
; 🗑️ wrseq_writeback IS GONE (D-COPYSLOW 2.4b-2 S2, 2026-11-30): SEQREAD's write-back is
; CR / EX := R + 1 in wrseq_rd (disk/driver.asm); +28 / +30 are k47b2_at's. The notes above
; are its history.
; fcb_rec -- HL = the FCB's current record R = EX * 128 + CR (IX = the FCB; CR is 0..127).
; Factored out of srd_pos (D-COPYSLOW S2); wrseq_rd's write-back uses it too. Clobbers A.
fcb_rec:
                ld      h, (ix+12)          ; EX
                ld      a, (ix+32)          ; CR (bit 7 clear)
                add     a, a
                srl     h                   ; H = EX >> 1, CF = EX bit 0
                rra
                ld      l, a                ; HL = EX * 128 + CR
                ret
; fmt_err -- the motor off, A / F kept (FORMAT's error exit; MOVED here by D-DISKCARVE6 step 3, then
; in front of $4FB8 by D-COPYSLOW 2.4b-5 S6c).
fmt_err:
                push    af
                call    mtoff
                pop     af
                ret
; co_ctl -- D-CTLOUTPUT (2026-12-02): Ctrl-C / Ctrl-S WHILE OUTPUT RUNS, as the CF-3300 (scratchpad/ctlout_probe.py,
; AE_ctlout1.out / AE_ctlout2.out). conout_not_dispatch calls it before each character. Under MSX-DOS (DISKVE's high byte
; non-zero) and for a caller OUTSIDE this ROM (its return address >= $8000: MSXDOS.SYS's dispatcher $D88A and the
; kernel's own printing -- never the line input's echo, which calls conout_body from inside: the CF-3300 STORES ^S at
; the prompt), a PENDING key is looked at without taking it (CHSNS, then the byte at GETPNT): ^C is taken and the
; command aborts as the line input's ^C does (cc_break: `^C`, the warm boot); ^S is taken and the NEXT key waited for
; and eaten -- a ^C there aborts too; any other key stays queued (type-ahead: `A>x` on the CF-3300). DIRIO ($06) never
; gets here (conout_body branches it off first). BC / DE / HL kept; AF clobbered (the caller's AF is on the stack).
; Stack at entry: co_ctl's return, the caller's AF, conout_body's caller's return -- its high byte at SP+5, SP+7 after
; the push. Split in two for room: the tail is co_ctl2 in front of $509F.
co_ctl:
                ld      a, (DISKVE + 1)
                or      a
                ret     z                   ; BASIC: nothing (part (2) of the item is not measured)
                push    hl
                ld      hl, 7
                add     hl, sp
                bit     7, (hl)             ; the caller's return address >= $8000?
                jr      z, co_out           ; from inside this ROM (the echo): no check
                call    const_body          ; A = $FF a key is pending (B / C / D / E / HL kept; Z iff none:
                jr      z, co_out           ; its `sbc a,a` -- D-DISKCARVE 2026-12-02, 1 B)
                ld      hl, (KEY_GETPNT)
                ld      a, (hl)             ; the pending key, NOT taken
                jp      co_ctl2
co_out:
                pop     hl
                ret
; dskio_ext -- (moved here from in front of the $75A5 pin by D-DISKCARVE, 2026-12-02: that region needed
; 14 B for D-WPFILE (b); this pad is entered by nothing -- scratchpad/AE_dc_padwatch.out.) D-COPYSLOW step 3 S2: the $4010 DSKIO entry (disk/init.asm). A WRITE through it (Cy = 1) comes
; from outside the engine -- nothing in zerobas calls $4010; its own transfers call dskio / bdos_dskio -- and may
; hit the FAT span (a disk tool's PHYDIO), so it invalidates the image first, the plan's cheap rule (§3.2: which
; sectors a caller writes is not looked at). A read leaves it. Registers as dskio takes them.
dskio_ext:
                push    af                  ; Cy = the direction
                ld      a, c                ; 🔨 D-DSKIOMEDIA (2026-12-02): a media byte below $F8 is refused, A 12,
                cp      $F8                 ; Cy 1, B as asked -- the CF-3300's, with a disk or without
                jr      c, dxe_bad          ; (scratchpad/AE_media_sweep.out). zerobas's own C 0 calls go to dskio.
                pop     af
                push    af
                call    c, img_inval        ; a write: the image first
                pop     af
                jp      dxe_wrap            ; D-PHYDIOWRAP16: the last sector must fit 16 bits, then dskio
dxe_bad:
                pop     af
                ld      a, 12
                scf
                ret
                ds      $4FB8 - $, $00  ; pad up to the pinned $4FB8 SFIRST entry
sfirst:
                jp      sfirst_body     ; -> free-tail: find FIRST matching dir entry (M19)
; br5 (D-BOOTREGS) -- br2's shared tail, moved here when br_callf grew: br_go /
; br_frame put the BIOS into page 0, then [target][frame][caller's $A8][caller's
; return], every register the caller's. BR_TGT / BR_FRM / BR_HL / BR_CFOP are read
; before the target runs; the BIOS's CALLF returns through BR_CFOP + 3.
br5_tmpl:
br_go_tmpl:
                ld      (BR_TGT), hl
                ld      hl, BR_BACK
br_frame_tmpl:                              ; HL = the frame; stack [HL][return]
                di
                ld      (BR_FRM), hl
                pop     hl
                push    af
                push    bc
                push    de
                push    hl
                call    BR_MAININ
                pop     hl
                pop     de
                pop     bc
                pop     af
                ld      (BR_HL), hl
                ld      hl, (PG_SV_A8 - 1)  ; H = the caller's $A8
                push    hl
                ld      hl, (BR_FRM)
                push    hl
                ld      hl, (BR_TGT)
                push    hl
                ld      hl, (BR_HL)
                ret                         ; -> the BIOS entry
br_tgt_tmpl:    dw      0
br_frm_tmpl:    dw      0
br_hl_tmpl:     dw      0
br_cfop_tmpl:   db      0, 0, 0
                jp      BR_BACK
br5_end:
; bd_step7 / bd_nosig (D-STEP7DATE, 2026-10-23) -- a disk in the drive that did not start
; MSX-DOS: its boot code RETURNED from step 7 (a data disk's `RET NC` / `RET` stub), or
; it carries no boot signature at all. Both references then ask the date before BASIC
; (the CF-3300 `Enter date ( - - ):`, the VG-8020 + NMS 1200 `Enter date (M-D-Y):`)
; with our own make_test_dsk.py disk (scratchpad/stepret_plain_cf.out,
; scratchpad/stepret_plain_nms.out), and the CF-3300 for an all-zero image too.
; boot_date is D-BOOTDATE's question (it skips a disk with an AUTOEXEC.BAS, as both
; references do) and returns with interrupts masked.
bd_step7:
                call    boot_date
                ei                      ; as the step-7 return always did
                ret                     ; -> the BIOS boot scan -> BASIC
; (bd_nosig -- a `jp boot_date` veneer -- retired by D-DSKFMT carve 32: its callers jump there)
; (moved here from runtime.asm by the D-DSKFMT defrag, 2026-11-09)
; bdos_close_wm -- D-WRBLKDIR (2026-11-08): BDOS_WRMODE is ONE global (FMAKE sets
; it), so with two FMAKE'd FCBs written by WRBLK the first FCLOSE came here and
; wrote the entry from the GLOBALS -- the last-used file's -- never its own
; (wrblkalt-acceptance's ALT1). The globals path is for the SEQUENTIAL writer's
; file only: nothing written sequentially (no cluster yet) -> close from the FCB.
; 🔴 D-SEQMIX (2026-11-14): AND THE SEQUENTIAL WRITER'S FILE NOW CLOSES THE SAME WAY. Its
; globals path wrote the entry at FWR_DIRSEC / FWR_DIROFF, which any other file's
; fat_find had moved -- FCLOSE A wrote A's chain into B.DAT's entry and left A empty
; (scratchpad/seqmix_run3.out). Nothing is buffered any more (SEQWRITE writes through),
; so every FCLOSE closes from its own FCB: +26 / +16..19 at +25 (close_read, cr_dir).
; wrblk_mul_rr_rs -- MOVED here by D-DISKCARVE6 (2026-11-17); its contract is at wmr_core.
wrblk_mul_rr_rs:
                call    rh_flush            ; D-PUTCACHE: WRBLK_MUL* are WBUF+500..511,
                call    wmr_core
                ld      (WRBLK_MULACC), hl
                ld      (WRBLK_MULACC + 2), de
                ret
                ds      $5006 - $, $00  ; pad up to the pinned $5006 SNEXT entry
snext:
                jp      snext_body      ; -> free-tail: find NEXT matching dir entry (M19)
; --- MSX-DOS-1 kernel FSIZE entry: $501E (M28 §3.1/§3.2, [LANDED-B]) ----------
; While processing BDOS FSIZE ($23) the relocated kernel CALLs this page-1 disk-
; ROM entry (same dispatcher class as $4788/$4793, M26: DE=$DA40 kernel FCB
; copy, A=$25/B=$00/C=$00, ret=$D88A). Sits in the dead-$00 pad between snext
; ($5006, ends $5008) and $504E LOGIN -- a 3-byte `jp fsize_body` wires directly,
; RDABS/M26-style, no relocation needed. Body = fsize_body (free tail): a real
; GET FILE SIZE (fat_mount + fat_find, ceil(size/128) -> copy+33..35); the prior
; stub returned a constant A=L=$03 for every input and never searched at all.
; fmt_buf -- HL := IX + FMT_BUF (MOVED here by D-DISKCARVE6, 2026-11-17).
fmt_buf:
                push    ix
                pop     hl
                ld      bc, FMT_BUF
                add     hl, bc
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $75A5 pad's region), for the room in front of $75A5.
; wr_reset -- D-WRRESET (2026-11-11): the sequential writer's state for a new file -- no
; cluster, an empty buffer, 0 bytes. It stood three times (bdos_create_body,
; fat_io_create, COPY's hkc_differ, which lacked only the BUFLEN store -- 0 is right
; for a fresh destination too); one copy gives the disk ROM ~30 B for D-WCACHE.
; out A = 0, HL = 0 (bdos_create_body's SEQREC store relied on HL = 0 until D-COPYSLOW S3).
wr_reset:
                ; D-DISKREREAD (2026-11-26): WRCLUS .. WRBYTES+3 are 11 contiguous bytes
                ; (disk/equates.inc, guarded below), so one fill loop, 10 B. Out as before:
                ; A = 0, HL = 0 (1654 relies on it), the flags of `xor a`; B = 0 now.
                xor     a
                ld      hl, BDOS_WRCLUS
                ld      b, 11
wrr_lp:
                ld      (hl), a
                inc     hl
                djnz    wrr_lp
                ld      h, a
                ld      l, a
                ret
                ds      $501E - $, $00  ; pad up to the pinned $501E FSIZE entry (M28)
k_501E:
                jp      fsize_body      ; $501E: BDOS $23 FSIZE canonical entry (M28)
; --- MSX-DOS-1 kernel LOGIN entry: $504E (M22a; tier2-m22-cpmver-spec.md) ------
; While processing BDOS LOGIN ($18) the relocated kernel CALLs this page-1 disk-
; ROM entry for the online-drive bitmap. Was un-wired $00 pad, NOP-sliding into
; the $5058 SETDTA-cache veneer below: garbage exit AND a silent stomp of
; DOS_DTAPTR from whatever DE happened to hold (benign-by-luck only because DE
; was $0080 at the observed call site, §4.3). Body = login_body (free tail).
; CLEAN-ROOM: published LOGIN online-drive-bitmap contract (map.grauw.nl) +
; our own DRVCNT cell; no stock routine internals decoded.
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
hdl_oom:                                    ; D-LOADDIRECT: the file does not fit
                ld      a,4                 ; 4: out of memory
                jp      hdl_answer          ; (jp: out of jr reach since the move)
; 📍 D-FOREIGNBASIC step 3b (2026-12-03): moved here from the $4C29 hole (disk/fat.asm), which KILL's parser needs.
; dwr_secidx -- A = the sector, within the cluster being filled (+28), that an OUTPUT channel's next record goes
; to: (random record >> 9) - (+30) x secPerClus -- secPerClus when the record starts the NEXT cluster, which makes
; fat_flush_data_sector allocate and link it. D-COPYSLOW step 1a slice 5b: derived, where the row kept DOUT_SECIDX.
; IX = the row. Clobbers B, DE, HL.
dwr_secidx:
                ld      l, (ix+34)
                ld      h, (ix+35)
                call    hl_shr1             ; HL = the random record >> 9: the record's sector
                ld      e, (ix+30)
                ld      d, (ix+31)          ; DE = the cluster's index in the chain
                ld      a, (FAT_SECPERCLUS)
                ld      b, a
dsx_lp:
                or      a
                sbc     hl, de
                djnz    dsx_lp              ; HL -= index x secPerClus
                ld      a, l
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $53A7 pad's region), for the room in front of $75A5.
; fac_mag -- HL = |FAC| TRUNCATED toward zero, for a FLOAT FAC (FACTYP 4 / 8);
; CF = 1 when the magnitude passes 65535. hk_mki's range: fac_mag32's value with
; its high word required to be 0. Clobbers A, BC, DE, BC', DE', HL'.
fac_mag:
                call    fac_mag32
                ret     c
                ld      a,d
                or      e
                ret     z                   ; CF = 0 (or's)
                scf
                ret
; 📍 D-FOREIGNBASIC step 1a (2026-12-04): moved here from the $5456..$546E region (kernel.asm), for the room in front of $75A5.
; clr_f306 -- A := 0 (Z, CF = 0) and the dispatcher's HL-passthrough flag $F306 := 0
; (the M20 rule). 💰 D-DSKFMT carve 30 (2026-11-10): the pair stood at fifteen sites.
clr_f306:
                xor     a
                ld      ($F306), a
                ret
                ds      $504E - $, $00  ; pad up to the pinned $504E LOGIN entry (M22a)
k_504E:
                jp      login_body      ; $504E: BDOS $18 LOGIN canonical entry (M22a)
; --- MSX-DOS-1 kernel SETDTA-time entry: $5058 (M19) --------------------------
; While processing BDOS SETDTA ($1A) the relocated kernel CALLs this page-1
; disk-ROM entry to cache the new DTA pointer into the disk work area. Black-box
; contract (M19, callseq/capture/callwatch causal pin, no stock CODE decoded):
; entry DE = the new DTA pointer (=$D403 for DIR; register-identical ours==stock,
; 51 calls each), and stock's routine stores it at the fixed work-area cell $F23D
; (proven: on stock $F23D=$D403 and SFIRST reads it via PCs $4FCC/$4FEF; on ours,
; before this veneer, $F23D was never written -> SFIRST/SNEXT wrote the found entry
; to a stale/garbage DTA -> DIR reported "File not found"). Wiring $5058 to cache
; DE at $F23D makes SFIRST/SNEXT (which read DOS_DTAPTR=$F23D) target the real
; runtime DTA. Same un-wired-$50xx-entry class as M13/M17/M18. Body =
; setdta_cache_body (free tail). CLEAN-ROOM: our own DE->$F23D store + the observed
; entry-register / write-target contract; no stock routine internals decoded.
; disk_putbyte -- A = the byte, appended; a write error -> sv_load_error (MOVED here by D-DISKCARVE6 step 4 (2026-11-17)).
disk_putbyte:
                call    fat_io_putbyte
                jp      c,sv_load_error        ; disk full / write error
                ret
                ds      $5058 - $, $00  ; pad up to the pinned $5058 SETDTA-cache entry
setdta_cache:
                jp      setdta_cache_body ; -> free-tail: ($F23D) := DE (runtime DTA; M19)
; --- MSX-DOS-1 kernel GETALLOC entry: $505D (M20 REVISION 3; tier2-m20-spec.md) -----
; While processing BDOS GETALLOC ($1B) the relocated kernel CALLs this page-1 disk-ROM
; entry to compute the DIR "nn bytes free" footer. Black-box contract (M20 §2, no stock
; CODE decoded): entry regs byte-identical ours==stock (C=$1B BC=$5D1B DE=$D100
; HL=$C924 IX=$F195); the un-wired $00 pad here made the CALL NOP-slide into the $50A9
; stub tail (garbage exit -> "0 bytes free"). Exit contract (map.grauw.nl _ALLOC):
; A=sectors/cluster, BC=bytes/sector, DE=total data clusters, HL=free clusters.
; REVISION 3 (this span): Revisions 1 (register-only) and 2 (+ resident FAT buffer +
; IY + a per-drive DPB+19 field) were both BUILT and FALSIFIED -- the A/BC/DE/HL scan
; math was correct in both (host-unit-tested + confirmed at getalloc_body's own ret),
; but the DIR footer was wrong regardless, IDENTICALLY so both with and without the
; IY/DPB+19 wiring. Root cause (this span, a narrow read of 20 RAM-KERNEL bytes at the
; shared post-handler exit path $D8AA-$D8BD -- NOT stock ROM/COMMAND.COM code -- to
; answer one question, "what does the branch at $D8AE test"; same technique already
; used to pin $F23D/$F247/$F347/$F306 in prior milestones): the kernel's common BDOS-
; exit path gates HL passthrough on a flag cell, $F306 (set to $01 by the dispatcher on
; every BDOS call, per tier2-gdate-spec.md's earlier pin) -- a handler that leaves
; $F306 set has its HL SILENTLY OVERWRITTEN with H:=B,L:=A (the CP/M single-byte-result
; B:A->HL mirror) instead of passed through. Stock's $505D handler clears it; ours never
; did, so our correct HL was replaced by a mirror of our own A/BC (explaining the exact
; wrong constant observed, `$0202`=514, in both falsified revisions). Causally proven by
; a poke test (forcing $F306:=0 flips the branch and the handler's real HL survives).
; `gdate_handler` below already clears $F306 (previously assumed "harmless stock
; parity" -- it is in fact load-bearing, and the only reason GDATE's HL reaches its
; caller). Revision 3 = Revision 1's register-only body (own FAT scan via read_sector/
; WBUF, reusing fat.asm's fac_entry_from_wbuf unpack -- no new RAM cell, no IY, no
; DPB+19, both proven unnecessary; the scan is fcf_count over the RAM FAT image since
; D-COPYSLOW step 3 S1) + one added store: clear $F306 before `ret`, loading
; the final A value AFTER the clear (order matters: A must hold sectors/cluster at
; `ret`; the clear only needs A=0 transiently as the store source).
; CLEAN-ROOM: our own FAT scan (fat_mount + fcf_count over the image -- read_sector + fac_entry_from_wbuf
; until D-COPYSLOW step 3 S1) + the published GETALLOC A/BC/DE/HL
; contract (map.grauw.nl) + the black-box-pinned $F306 dispatcher-flag semantics
; (register/memory VALUES + one narrow RAM-kernel byte read, no stock ROM decoded).
                ds      $505D - $, $00  ; pad up to the pinned $505D GETALLOC entry
getalloc:
                jp      getalloc_body   ; -> free-tail: FAT free-cluster scan (M20 rev3)
; --- MSX-DOS-1 kernel DSKRST entry: $509F (M22a; tier2-m22-cpmver-spec.md) -----
; While processing BDOS DSKRST ($0D) the relocated kernel CALLs this page-1
; disk-ROM entry to flush/reset the disk work area. Was un-wired $00 pad,
; NOP-sliding into our OWN $50A9 continuation stub below — which happens to
; reproduce the exact register contract by coincidence (§4.4: "pad-slide
; luck", the same class of latent bug M21a-RC-1 broke later). Body =
; dskrst_body (free tail): a wired `jp` to the same stub, replacing luck with
; an explicit entry. Real flush semantics are unverifiable here (no dirty
; buffers at these call sites); the register contract is the observable
; surface (§8.4 residual).
; drv_select: the single drive's A:/B: swap (D-DSKIB; black box: scratchpad/dskib_run.out).
; 🏗️ Joost 2026-10-09: "yeah, we need to have the prompt mechanism" -- ONE physical
; drive, two logical ones. On the CF-3300 (scratchpad/dskib_run.out, _run2, _run3)
; addressing the OTHER logical drive prints, from a fresh line,
;     Insert diskette for drive B:
;     and strike a key when ready
; waits for ONE key (consumed: the next one stays queued), goes to a new line and
; carries on with the same disk; a second access to the same drive is silent, and
; a name with no drive (DSKF(0), DSKF(1) too) is A:. The current drive is
; DSK_CURDRV. ⚠️ The WAIT goes through calbak to the BIOS's CHGET: a page-1 tenant
; must never wait itself (PLAY and the traps tick only with main in page 1).
; ⚠️ COPY "A:X" TO "B:Y" prompts four times there (per buffer); here it names one
; drive per operation -- filed in D-DSKIB, not modelled.
;   in   A = a drive code: 0 default, 1 A:, 2 B:   out  nothing; keeps IX only --
; mnt_keep (fat_geom_read until D-COPYSLOW step 3 S2), its main caller, clobbers BC DE HL itself straight after.
; 🔨 D-COPYSLOW step 3 S2 (2026-12-01): a swap invalidates the FAT image before the prompt (dsl_prompt, which
; holds the prompt now: this region had no room for the call).
DK_FCB_DRV      equ     DISK_FCB_NAME - 1   ; DISK_FCB+0 (basic/sysvars.inc DISK_FCB_DRV) (1 B)
DK_CHGET        equ     $009F               ; MSX BIOS: wait for a key -> A
drv_select:
                cp      2                   ; 2 (B:) -> 1, anything else -> 0 (A:)
                ld      a,0
                jr      nz,dsl_cmp
                call    dsl_bcheck          ; B: = 1 -- unless there is no B: (fat.asm)
dsl_cmp:
                ld      hl,DSK_CURDRV
                cp      (hl)
                ret     z                   ; the drive already holds it: silent
                ld      (hl),a
                jp      dsl_prompt          ; D-COPYSLOW step 3 S2: the prompt moved to $747B's fill (room)
; co_ctl2 -- co_ctl's tail (D-CTLOUTPUT, in front of $4FB8 for room): A = the pending key, HL pushed.
co_ctl2:
                cp      $13
                jr      nz, co_c            ; not ^S
                push    bc
                call    innoe_body          ; take the ^S (CHGET, the BIOS paged in)
                call    innoe_body          ; wait for the next key; it is eaten
                pop     bc
                cp      $03
                jr      z, co_brk           ; ^S then ^C: abort
                jp      co_out
co_c:           cp      $03
                jp      nz, co_out          ; any other key: left in the buffer
                call    innoe_body          ; take the ^C
co_brk:         jp      cc_break            ; `^C`, then the warm boot -- the line input's ^C
; kr_clip_sub / kr_clip -- D-COMLOAD (2026-12-02), k47b2_run's limits, here for room: B := min(B, HL - DE) / min(B, HL), HL unsigned (B <= 255). Trash A, H.
kr_clip_sub:
                or      a
                sbc     hl, de
kr_clip:
                inc     h
                dec     h
                ret     nz                  ; 256 or more: no limit
                ld      a, l
                cp      b
                ret     nc
                ld      b, a
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $55E6 pad's region), for the room in front of $75A5.
; (seldsk_drv_body / curdrv_body -- its contract is in the comment block at the old site, the free
; tail; moved here by D-SFIRSTVOL, whose skip needed the bytes there.)
; (💰 FB-ROOM (2026-12-03): seldsk_drv_body -- a lone `jp seldsk_set` -- is gone; its callers jump there, 3 B.)
curdrv_body:
                ld      a, (CURDRV_CELL) ; CURDRV_CELL = $F247 = current-drive index ($00)
                ret
                ds      $509F - $, $00  ; pad up to the pinned $509F DSKRST entry (M22a)
k_509F:
                jp      dskrst_fl       ; $509F: BDOS $0D DSKRST canonical entry (M22a; was via
                                        ; the dskrst_body veneer -- D-DISKCARVE); D-COPYSLOW
                                        ; step 3 S3: a dirty FAT out first, then w50a9_stub
; hkcv_float -- hk_cv's float: the string's bytes into FAC (MOVED here by D-DISKCARVE6 step 4 (2026-11-17)).
hkcv_float:
                ld      de,FAC
hkcv_ldir:                                  ; (hkm_copy's tail too)
                ldir                        ; the string's bytes ARE the packed value
                scf                         ; FACTYP is already the width
                ret
                ds      $50A9 - $, $00  ; pad remainder up to the kernel's $50A9 target
w50a9_stub:
                ld      a, $FF          ; D-F346: MSX-DOS has been booted -- the CF-3300
                ld      (DOS_F346), a   ; reads 255 after it (scratchpad/f346_run.out)
                sub     a               ; A=$00, F=$42 (Z+N) -- the exact exit AF
                ld      (W50A9_WRKB), a ; $F242 := $00  (the only persistent write)
                ld      hl, DOS_SIG     ; D-BOOTDATE: MSXDOS.SYS is running, so the
                ld      (BASENT_REQ), hl ; mark says MSX-DOS was booted (our own
                                        ; cell, not the contract's; HL is set below --
                                        ; D-DISKREREAD 2026-11-26: HL, not DE, 1 B)
                ld      de, W50A9_RET_DE ; DE = $F1AA
                push    de              ; IX = $F1AA (= DE; push / pop, 1 B: no
                pop     ix              ; flag touched, the exit AF stays $0042)
                ld      hl, W50A9_RET_HL ; HL = $F359
                ret                     ; AF=$0042, BC/IY untouched

; --- MSX-DOS-1 kernel CONIN line-read entry: $50E0 (M12d pin; tier2-conin-spec.md v3) --
; BUFIN (BDOS func $0A) has the relocated kernel CALL a disk-ROM console-line routine;
; the M12d black-box pin (guarded callseq, no stock bytes decoded) fixed the entry as the
; CALL target $50E0 (regs byte-identical ours==stock at first entry: DE=$DA40 HL=$C924
; ret=$D88A) and the register convention as DE -> buffer, [DE]=max length (the published
; BDOS func-$0A layout: [+0]=max/[+1]=count/[+2..]=chars; confirmed by a second pin
; walking HL/D/E across 7 CHGET calls with an injected keystroke). No return register --
; the result lives in the buffer (func-$0A contract). Our `$50B7-$5453` region is our own
; $00 padding (active code ends at the $50A9 routine above), so before this veneer BUFIN
; NOP-slid straight into the $5454 CONOUT veneer below (one garbage char, no block) --
; the M12 root cause. Body = conin_line_body (free tail): reimplements the func-$0A
; buffered-line read from the published CHGET ($009F) / CHPUT ($00A2) / func-$0A buffer
; ABI, clean-room -- the stock routine's internals were never read (spec §3 Option A).
;
; --- MSX-DOS-1 kernel SELDSK-time entry: $50D5 (M17; tier2-m17-spec.md) --------
; While processing BDOS SELDSK (func $0E) the relocated kernel CALLs this page-1
; disk-ROM entry (register-identical ours==stock at entry: AF=0044 BC=D50E DE=D3FF
; HL=D349 IX=F459 IY=DC5B, ret=D88A -- a real CALL boundary, M17 §2.1). Black-box
; contract: read the logical-drive count from $F347 into A, preserve BC/DE/HL/IX/IY
; (return F irrelevant so far, §4). Our $50B8-$5453 block is our own $00 padding, so
; before this veneer the CALL NOP-slid into the $5454 CONOUT veneer and never
; returned to the trampoline -> the M17 SELDSK stall (no A> prompt). Body =
; seldsk_drv_body (free tail); clean-room -- the stock routine's internals were never
; read (only its entry/exit registers + a DATA-cell read-watch of $F347).
; --- MSX-DOS-1 kernel CURDRV-time entry: $50C4 (M18; tier2-m18-spec.md) ---------
; While processing BDOS CURDRV (func $19) the relocated kernel CALLs this page-1
; disk-ROM entry (register-identical ours==stock at entry: AF=0044 BC=C419 DE=D3FF
; HL=D502 SP=DBFE IY=DC5B, ret=D88A -- a real CALL boundary, M18 §2.1). Black-box
; contract (readwatch causal pin): read the CURRENT-drive index from $F247 into A,
; preserve BC/DE/HL/IX/IY. Our $50B8-$50D4 block is our own $00 padding, so before
; this veneer the CALL NOP-slid and never read the drive -> the kernel's later
; 'A'+drive letter math used a bogus index ($C400 + 2 = 'C>') instead of A>. Body =
; curdrv_body (free tail); clean-room -- the stock routine's internals were never
; read (only its entry/exit registers + a DATA-cell read-watch of $F247).
                ds      $50C4 - $, $00  ; pad up to the pinned $50C4 kernel entry
curdrv:
                jp      curdrv_body     ; -> free-tail: A = ($F247) current drive (M18)
; --- MSX-DOS-1 kernel SETRND entry: $50C8 (M32; tier2-m33-m32-fcb-position-
; spec.md §3) --------------------------------------------------------------
; While processing BDOS $24 SETRND the relocated kernel CALLs this page-1
; disk-ROM entry (same FCB-copy dispatcher class as M26 RDRND/WRRND: entry
; A=$25, DE=IY=$DA40 kernel FCB copy, BC=HL=$0000, SP=$DBFE, captured
; black-box on both machines). Carved from the $50C4-$50D5 pad (curdrv above
; occupies $50C4-$50C6; $50C7..$50D4 was un-wired $00 pad -- 14 bytes, ample
; for this 3-byte veneer) -- net-zero, no canonical address shifts. Was
; un-wired $00 pad -> ours' $24 NOP-slid -> no write -> RR stayed 0. Body =
; setrnd_body (free tail): computes the CORRECT CP/M func-36 rr = cr +
; ex*128 + s2*4096 from the FCB-copy position fields M33 now maintains -- an
; INTENTIONAL, DOCUMENTED divergence from stock's known-broken RR:=1 stub
; (§4, allowlisted; ours' $27 stays independently gate-verified by M31's
; dedicated round-trip probe, not by the BDOSX $24-chained bytes). CLEAN-
; ROOM: hook address + register convention from black-box capture (call-
; target + register/RAM observation, same M26 dispatcher class); rr formula
; from the published CP/M func-36 contract; no stock ROM code decoded.
                ds      $50C8 - $, $00  ; pad the single leftover pad byte ($50C7)
setrnd:
                jp      setrnd_body     ; $50C8: BDOS $24 SETRND canonical entry (M32)
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
; (rd_fatsec -- FAT_FATSEC := HL, that FAT sector into FAT_MBUF -- is GONE with its four callers,
; D-COPYSLOW step 3 S1 (2026-12-01): the FAT is read once per mount, into the RAM image.)
; (moved here from the $607B..$75A5 region by D-DISKCARVE, 2026-12-02 -- D-WPFILE (a) S4's room; this pad is entered by nothing: scratchpad/AE_dc_padwatch.out)
; dpb_mnt -- fat_mount's success tail: the drive number at +0, the encoding from +1 (dpb_fill), then
; A = 0 / Cy = 0 as fat_mount always returned. Trashes BC, DE, HL.
dpb_mnt:
                call    dpb_ptr
                ld      (hl), a             ; +0 = the drive (0 / 1)
                inc     hl
                call    dpb_fill
hkc_nf:                                     ; (hk_copy's "source not found", 0 -- 💰 FB-ROOM (2026-12-03))
                xor     a
                ret
                ds      $50D5 - $, $00  ; pad up to the pinned $50D5 kernel entry
seldsk_drv:
                jp      seldsk_set      ; -> A = ($F347) drive count (M17); seldsk_drv_body's `jp` is gone (💰 FB-ROOM)
; fmt_off -- the boot-sector offsets dskfmt_body sets (MOVED here by D-DISKCARVE6 step 4 (2026-11-17)).
fmt_off:
                db      13, 17, 19, 20, 21, 22, 26
                ds      $50E0 - $, $00  ; pad up to the pinned CONIN line-routine entry
conin:
                jp      conin_line_body ; -> free-tail buffered-line CHGET loop (M13)

