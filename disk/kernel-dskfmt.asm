; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; DSKFMT, BUFIN's control keys and the slot handling under MSX-DOS.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== D-DSKFMT: DSKFMT ($401C), the CF-3300's four formats (2026-11-10) =====
; dskfmt_body -- in A = the choice (1..4, CHOICE's menu), D = the drive (one drive
; here), HL / BC = a work area and its size; out Cy = 0, A = B = 0 (the CF-3300's
; answer, dskfmt_stock*.out); Cy = 1 with A = 12 (bad parameter), 14 (the work area
; is too small) or a DSKIO code. Every track of every side gets a WD2793 Write Track
; (IBM System 34 double density: 9 sectors of 512 B, data $40 -- the CF-3300's fill,
; measured, not the usual $E5: D-FMTFILL), built once in the
; work area and each ID field set per track; then the system area -- the boot
; sector (the BPB: the format's contract, measured per choice; and OUR loader),
; both FATs (the media ID, $FF, $FF) and an empty root -- zeroed in the work area
; and written by ONE DSKIO call. Data in other holes (read by address): fmt_sec
; ($4558), fmt_boot ($4EDE), fmt_tail ($5445). CLEAN-ROOM: the WD2793 data sheet's
; Write Track bytes, the MSX2 TH DSKFMT contract, the measured BPBs; no reference
; ROM byte, and the reference's own boot code is not copied (TODO D-DSKFMT).
FMT_BUF         equ     8                   ; work area: +0 the choice (0..3), +1..7 its row
FMT_SYS         equ     14 * 512            ; the largest system area (1 + 2 x 3 + 7)
FMT_NEED        equ     FMT_BUF + FMT_SYS   ; (more than the track image's 6782 B)
dskfmt_body:
                dec     a
                cp      4
                ld      e, a
                ld      a, 12
                ccf
                ret     c                   ; not a choice: bad parameter
                push    hl
                ld      hl, -FMT_NEED
                add     hl, bc              ; Cy: BC >= FMT_NEED
                pop     ix                  ; IX = the work area
                ld      a, 14
                ccf
                ret     c                   ; not enough memory
                ld      (ix+0), e
                call    img_inval           ; D-COPYSLOW step 3 S2: a new disk's FAT from here on (A, F only)
                ld      a, e
                add     a, a
                add     a, a
                add     a, a
                sub     e                   ; x 7
                ld      e, a
                ld      d, 0
                ld      hl, fmt_geo
                add     hl, de
                push    ix
                pop     de
                inc     de
                ld      bc, 7
                ldir                        ; +1..7 := the choice's row
                call    fmt_buf
                ex      de, hl              ; DE = the image
                ld      hl, fmt_head
                ld      c, 5
                call    fmt_rle             ; the index gap
                ld      b, 9
fb_sec:
                push    bc
                ld      hl, fmt_sec
                ld      c, 14
                call    fmt_rle             ; a sector
                pop     bc
                djnz    fb_sec
                ld      hl, fmt_tail
                ld      c, 3
                call    fmt_rle             ; fill to the index and past it
                ld      d, b                ; B = 0: track 0
ft_trk:
                ld      e, 0
ft_side:
                call    fmt_track
                jp      c, fmt_err
                ld      a, (ix+0)
                and     1                   ; two sides: choices 2 and 4
                inc     a
                inc     e
                cp      e
                jr      nz, ft_side
                inc     d
                ld      a, 40
                bit     1, (ix+0)           ; 80 tracks: choices 3 and 4
                jr      z, ft_40
                add     a, a
ft_40:
                cp      d
                jr      nz, ft_trk
                ; the system area: zeroed, the boot sector, both FATs' first bytes
                call    fmt_buf
                push    hl
                ld      d, h
                ld      e, l
                inc     de
                ld      (hl), b             ; B = 0
                ld      bc, FMT_SYS - 1
                ldir
                pop     de
                push    de                  ; DE = the sector (fmt_buf's HL = IX + FMT_BUF)
                ld      hl, fmt_boot
                ld      bc, FMT_BOOTLEN
                ldir                        ; sector 0: the template
                pop     hl
                ld      a, (ix+0)
                add     a, '1'
                ld      (ix+FMT_BUF+8), a   ; "MSX_0N", N = the choice (fmt_boot + 8; D-DISKCARVE 2026-12-02, 5 B)
                push    ix
                pop     de
                inc     de                  ; DE = the row
                ld      bc, fmt_off
fs_bpb:
                push    hl
                ld      a, (bc)
                add     a, l
                ld      l, a
                adc     a, h
                sub     l
                ld      h, a                ; HL = the sector + the field's offset
                ld      a, (de)
                ld      (hl), a
                pop     hl
                inc     de
                inc     bc
                ld      a, c
                cp      low (fmt_off + 7)
                jr      nz, fs_bpb
                inc     h
                inc     h                   ; sector 1: FAT 1
                ld      b, 2
fs_fat:
                ld      a, (ix+5)
                ld      (hl), a             ; the media ID
                inc     hl
                ld      (hl), $FF
                inc     hl
                ld      (hl), $FF
                dec     hl
                dec     hl
                ld      a, (ix+6)
                add     a, a
                add     a, h
                ld      h, a                ; + the FAT's size: FAT 2
                djnz    fs_fat
                call    fmt_buf
                ld      b, FMT_SYS / 512    ; 14 sectors on EVERY choice, as the CF-3300:
                                            ; it zeroes logical 0..13 (the largest system
                                            ; area) even where data starts at 9 or 12 --
                                            ; measured all four choices, from MSX-DOS and
                                            ; from BASIC (D-FMTFILL, scratchpad/fmtfill_ref.out)
                ld      c, (ix+5)           ; the media ID: DSKIO seats the sectors by it
                xor     a
                ld      d, a
                ld      e, a                ; DE = 0 (2026-12-03: 1 B for the FCB mode bytes)
                scf
                jp      dskio               ; A = B = 0, Cy = 0 once written
; (fmt_err -- MOVED by D-DISKCARVE6 step 3 to the pad in front of $5FE5.)
; (fmt_buf -- MOVED by D-DISKCARVE6 to the pad in front of $501E.)
; fmt_track -- Write Track, track D / side E, from the image with each ID field set
; first. Out Cy = 1, A = a DSKIO code (0 write protected, 2 not ready, 10 a fault).
fmt_track:
                push    de
                call    fdc_prep            ; DI, drive A, side E, motor, settle
                call    fdc_seek            ; to track D
                call    fdc_wp_chkrdy
                jr      c, ftk_done
                call    fmt_buf
                push    hl                  ; the image again for Write Track (D-DISKCARVE 2026-12-02: not a
                ld      bc, 146 + 16        ; second fmt_buf -- BC is dead below, 1 B)
                add     hl, bc              ; sector 1's ID field
                ld      bc, 652 - 2
                ld      a, 1
ftk_id:
                ld      (hl), d             ; C: the track
                inc     hl
                ld      (hl), e             ; H: the side
                inc     hl
                ld      (hl), a             ; R: the sector (N = 2, in the table)
                add     hl, bc
                inc     a
                cp      10
                jr      nz, ftk_id
                pop     hl                  ; the image
                ld      a, $F0              ; WD2793 Write Track
                ld      (FDC_STATUS), a
ftk_busy:
                ld      a, (FDC_STATUS)
                bit     6, a                ; 🔨 D-DSKFMTWP (2026-12-02): WP -- a protected disk refuses Write Track at
                jr      nz, ftk_loop        ; once and BUSY never shows; ftk_loop answers it (A 0, Cy 1). It hung here.
                rrca
                jr      nc, ftk_busy        ; until BUSY
ftk_loop:
                ld      a, (FDC_STATUS)
                bit     1, a
                jr      nz, ftk_byte        ; DRQ: the next byte
                rrca
                jr      c, ftk_loop         ; still BUSY
                and     (ST_WP | ST_LOST) >> 1
                jr      z, ftk_done         ; Cy = 0
                and     ST_LOST >> 1
                jr      z, ftk_wp           ; write protected: A = 0
                ld      a, 10               ; write fault
ftk_wp:
                scf
ftk_done:
                pop     de
                jp      fdc_io_done
ftk_byte:
                ld      a, (hl)
                ld      (FDC_DATA), a
                inc     hl
                jr      ftk_loop
; fmt_rle -- C runs (count, byte; a count of 0 is 256) from HL to DE.
fmt_rle:
                ld      b, (hl)
                inc     hl
                ld      a, (hl)
                inc     hl
fr_put:
                ld      (de), a
                inc     de
                djnz    fr_put
                dec     c
                jr      nz, fmt_rle
                ret
; each choice's BPB fields, in fmt_off's order: sectors / cluster, root entries,
; total sectors, the media ID, sectors / FAT, sides (the CF-3300's, measured:
; dskfmt_stock1.out, dskfmt_stock_c2..c4.out)
fmt_geo:
                db      1, 64, $68, $01, $FC, 2, 1
                db      2, 112, $D0, $02, $FD, 2, 2
                db      2, 112, $D0, $02, $F8, 2, 1
                db      2, 112, $A0, $05, $F9, 3, 2
; (fmt_off -- MOVED by D-DISKCARVE6 step 4 to the pad in front of $50E0; its loop tests the pointer's low byte for EQUALITY.)
; the track: the index gap (80 x $4E), sync, the index mark ($F6 writes C2, then
; $FC), gap 1 -- the WD2793 data sheet's Write Track bytes
fmt_head:
                db      80, $4E, 12, $00, 3, $F6, 1, $FC, 50, $4E
; 📍 D-DSKFMT: the FORMAT dialogue lives here, next to DSKFMT (CALL FORMAT's hk_format
; and $4025 both use it); carves 34-36 made the room.
; fmt_bkey -- CALL FORMAT's key: INPUT$'s key source in main (no echo), so the wait
; happens with main in page 1 (a page-1 tenant must not wait: basic/repl.asm).
; (fmt_bkey -- MOVED by D-DISKCARVE6 step 4 to the pad in front of $77B8.)
; fmt_dos -- $4025, MSX-DOS's FORMAT: keys through our own CHGET body (page 0 is RAM
; there); the work area is the TPA from $0100 (COMMAND.COM lives at its top).
; hk_format_gate -- H_FORM's row (hook_tab). H_FORM is CALL FORMAT under zerobas BASIC, and ALSO the BIOS's
; FORMAT ($0147: `call H_FORM` on C-BIOS and on a foreign MSX1 BIOS). zerobas BASIC hosting (its marker, ZB_HOST):
; hk_format, keys through main. Any other host -- a foreign BASIC, or no BASIC at all -- gets the dialogue with keys
; through our own CHGET body and the work area from $8000: the CF-3300's BIOS FORMAT, measured from an MSX-DOS program,
; ran the same dialogue and wrote its track buffer at $8000-$98FF, returning A = 0, Cy = 0 (D-BIOSFORMAT; it REFUSED
; here, Cy = 1, from 2026-11-27 until D-FOREIGNBASIC slice C, 2026-12-04). Page 2 is RAM on every host that runs a
; program; not the TPA from $0100, which is the CALLER there.
; CLEAN-ROOM: our own marker cell (MSX2 TH ch.5 sec.7 SLTWRK), C-BIOS's published source, and RAM write addresses only.
hk_format_gate:
                call    zb_host_cmp
                jp      z,hk_format
                ld      de,$8000            ; page 2: the track buffer, as the CF-3300's
                jr      fmt_wk
fmt_dos:
                ld      de,$0100
fmt_wk:
                ld      hl,innoe_body
                ld      bc,$1E00
; fmt_dlg -- the dialogue, from either: HL = the key routine, DE / BC = the work area.
; The CF-3300's keys and their order: a drive key (echoed), a choice 1..4 (echoed;
; other keys ignored -- unmeasured, TIER 6), any key to start (not echoed). Its WORDING
; may differ (Joost 2026-11-10): "and strike a key when ready" is the ROM's own swap
; prompt, where the CF-3300 says "Strike a key when ready". Out: Cy / A as DSKFMT.
fmt_dlg:
                ld      (FDC_DEST),hl       ; (free until DSKFMT runs)
                push    de
                push    bc
                ld      hl,fmt_t_drive
                call    fmt_pr
                call    fmt_key
                call    fmt_echo            ; the drive: one drive here, any key is A
                ld      hl,choice_txt - 2   ; CR LF, then the menu (whose own CR LF makes the blank line)
                call    fmt_pr
                ld      hl,fmt_t_q
                call    fmt_pr
fd_choice:
                call    fmt_key
                cp      '1'
                jr      c,fd_choice
                cp      '5'
                jr      nc,fd_choice
                push    af
                call    fmt_echo
                ld      hl,dsl_text_2 + 1   ; CR LF, "and strike a key when ready" -- the same stream the two
                call    fmt_pr              ; prints (dsl_text_nl, then dsl_text_2 + 3) gave (D-DISKCARVE 2026-12-02)
                call    fmt_key_nl          ; not echoed; then CR LF (D-SWAPCRLF: the text stops at "ready")
                pop     af
                sub     '0'                 ; A = the choice
                pop     bc
                pop     hl
                ld      d,0                 ; drive A
                call    dskfmt_body
                ret     c
                ld      hl,fmt_t_done
; fmt_pr -- print the 0-terminated string at HL (conout_emit_e: the BIOS paged in by
; itself, so from BASIC and from MSX-DOS alike). Out: CF = 0.
fmt_pr:
                ld      a,(hl)
                or      a
                ret     z
                ld      e,a
                call    conout_emit_e       ; (keeps HL itself: D-DISKREREAD 2026-11-26, 2 B)
                inc     hl
                jr      fmt_pr
; (fmt_key / fmt_echo -- MOVED by D-DISKCARVE6 step 2 to the pad in front of $504E.)
fmt_t_drive:    db      "Drive name? (A,B) ",0
fmt_t_q:        db      "? ",0
fmt_t_done:     db      "Format complete",13,10,0
; cr_chkdir -- D-BDOSUNOP (2026-11-11): FCLOSE writes a file's entry only if the entry at
; the FCB's root index (+25) still carries the FCB's NAME. On the CF-3300, FCLOSE of an
; FCB never opened answers $FF and writes nothing unless the entry at index 0 -- a fresh
; FCB's +25 -- has that name; then 0, and the FCB's fields go there. Ours wrote entry
; +25 whatever its name: closing a never-opened SECOND.DAT, or NOSUCH.XYZ after a failed
; FOPEN, zeroed the FIRST entry's cluster and size, another file's
; (scratchpad/bdosunop_run3.out). in DE = the FCB; out CF = no such entry (or an I/O
; error) -- close_read's $FF -- else cr_dir's.
cr_chkdir:
                push    de
                ld      hl, 25
                add     hl, de
                ld      a, (hl)             ; the root index
                call    root_pos            ; DE = its sector, HL = its offset
                push    hl
                call    rs_mbuf             ; D-WPFILE (a) S1: the directory into $EB95 -- the data buffer keeps
                pop     hl                  ; what WRSEQ left there (fat_dir_patch reads the same sector here again)
                pop     de
                ret     c
                push    de
                ld      bc, FAT_MBUF
                add     hl, bc              ; HL -> the entry
                ld      b, 11
ccd_lp:
                inc     de                  ; the FCB's name, +1..11
                ld      a, (de)
                cp      (hl)
                inc     hl
                scf
                jr      nz, ccd_out         ; another name: not this file's entry
                djnz    ccd_lp
                or      a
ccd_out:
                pop     de
                ret     c
                jp      cr_dir
    IF (BDOS_WRBYTES + 4 - BDOS_WRCLUS - 11) or (BDOS_WRFIRST - BDOS_WRCLUS - 2) or (BDOS_WRSECIDX - BDOS_WRCLUS - 4) or (BDOS_WRBUFLEN - BDOS_WRCLUS - 5)
                db      WR_RESET_NEEDS_WRCLUS_TO_WRBYTES_CONTIGUOUS
    ENDIF
; (sdw_end -- SAVE's / SAVE ,A's close under the FAT hold: the last sector, the held FAT sector (frl_flush), then
; the entry, D-ASAVEEND's order -- is gone, D-COPYSLOW step 3 S3 (2026-12-01): with no hold it was fat_io_close
; to the byte, which disk_write_end calls now; fat_dir_update writes the FAT after the entry, the CF-3300's order.)
; (wrbytes_add_recsize -- BDOS_WRBYTES += 128 -- is gone, D-COPYSLOW 2.4b-2 S4: SEQWRITE
; sets the size to max(size, (R + 1) * 128), bdos_seqwrite_body.)
; (rh_init moved to the pad in front of $4EDE by D-DISKROMHOST: this region's bytes went to hrunc_h.)
; stime_body -- BDOS $2D STIME ($55E6's body, and bdos_tab's row for $F37D): H hour,
; L minute, D second. 🔴 D-F37DSETDATE (2026-11-22): it checks them now -- the
; VG-8020 + NMS 1200 and the CF-3300 refuse hour 24, minute 60 and second 60 with A
; $FF (docs/bdos/SYSTEM.md R-BS-TIME2) and take 23:59:59 (R-BS-DATE3); it took any
; time. An MSX1 keeps no clock: nothing is stored (GTIME still reads 0, R-BS-TIME).
; Out: A = 0 / $FF; BC = HL as before. (Moved here from in front of verify_body.)
stime_body:
                ld      a, 23
                cp      h
                jr      c, st_res           ; hour > 23
                ld      a, 59
                cp      l
                jr      c, st_res           ; minute > 59
                cp      d                   ; second > 59 -> Cy
                jr      c, st_res
                ld      a, 99               ; D-STIMERANGE (2026-11-26): hundredths > 99 -> Cy -- the
                cp      e                   ; CF-3300 answers $FF to 100 under MSX-DOS too (BDOSXT row 11,
                                            ; scratchpad/XT_stock.out); E is STIME's hundredths
st_res:
                sbc     a, a                ; A = $FF refused / 0 taken
                ld      b, h
                ld      c, l
                ret
; --- D-BUFINCTL (2026-11-26): BUFIN's control keys under MSX-DOS, as the CF-3300 ------------------
; Measured, one key between `AB` and `CD` (scratchpad/AE_bufinctl_keys.out: the screen;
; AE_bufinctl_buf.out / _buf2.out: the buffer and the printer): Ctrl-C echoes ^C and the program is
; abandoned (a warm boot here: see cc_break); Ctrl-P / Ctrl-N set / clear the
; printer echo ($F23B 1 / 0, AE_prnflag.out) and are not stored; Ctrl-U and ESC erase the line;
; Ctrl-R is dropped; Ctrl-X is dropped WITH the key after it (`ABD`; ^X^X CD -> `ABCD`); Ctrl-E,
; Ctrl-S (and the rest) are stored and echo as ^E. Under BASIC ($F37D's BUFIN) nothing changes --
; not measured there; DISKVE's high byte is the key, as bdos_dskio's (0 under BASIC).
; CLEAN-ROOM: the published BUFIN contract (map.grauw.nl, MSX2 TH §BDOS: DE = the buffer, +0 max,
; +1 count) and black-box readings -- typed keys in; the buffer, the screen and the printer out,
; plus the work-area cell $F23B. No stock routine read or decoded.
; cinl_ctl -- in: A = a key below $20, not CR / BS (conin_line_body jumps here). Out: back into
; conin_line_body -- cinl_store (A = the key) or cinl_getchar -- or to the Ctrl-C handler.
cinl_ctl:
                ld      c, a
                ld      a, (DISKVE + 1)
                or      a
                ld      a, c
                jr      nz, cc_dos
                ; D-CTLOUTPUT (2) (2026-12-02): under Disk BASIC the CF-3300's $F37D BUFIN takes the SAME keys as
                ; under MSX-DOS -- ^X / ^U / ESC / ^R / ^N / ^P, the caret echo (scratchpad/f37dbufin_probe.py,
                ; AE_f37dbufin2.out); ^C leaves the program to BASIC's prompt there, as the CF-3300 (`Ok`, no `^C`
                ; echo): through READYR, the main ROM's published warm start at $409B (Joost 2026-12-02: "Pin READYR
                ; at $409B") -- cc_basic. cc_break's warm boot ($0000) is MSX-DOS's.
                cp      $03
                jp      z, cc_basic
cc_dos:
                cp      $03
                jr      z, cc_break
                cp      $10
                jr      z, cc_prn
                cp      $0E
                jr      z, cc_prn
                cp      $18
                jr      z, cc_skip
                cp      $15
                jr      z, cc_erase
                cp      $1B
                jr      z, cc_erase
                cp      $12
                jp      nz, cinl_store      ; ^E, ^S, ...: stored (cinl_echo shows ^E)
cc_get:         jp      cinl_getchar        ; ^R: nothing
cc_prn:         sub     $0E                 ; ^N 0, ^P 2 (no borrow: CF = 0)
                rra                         ; ^N 0, ^P 1 -- the CF-3300's values
                ld      (PRN_ECHO), a
                jr      cc_get
cc_skip:        call    innoe_body          ; ^X: the next key goes too
                jr      cc_get
cc_erase:       ld      hl, CONIN_COUNT     ; ^U / ESC: un-echo and drop every stored key
                ld      a, (hl)
                or      a
                jr      z, cc_get
                dec     (hl)
                ld      hl, cinl_bs
                call    fmt_pr
                jr      cc_erase
cc_break:       ld      hl, cc_ctlc
                call    fmt_pr
                jp      $0000               ; the warm boot: COMMAND.COM's A> again, as bdos_dskio's
                                            ; Abort. (Entering the handler BREAKV names, $D76D, from
                                            ; inside the call HUNG after the ^C: AE_bufctl_dosctl1.out.)
; (verify_body moved in front of the $553C pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: room before $75A5)
dskio_verify:
                ld      a, (VERIFY_F)
                or      a
                ret     z               ; off: Cy = 0
                push    hl
                ld      hl, (FDC_DEST)
                push    hl
                ld      hl, $4000
                ld      (FDC_DEST), hl
                ld      hl, (FDC_LSEC)
                call    lsec_chs        ; C / D / E for this sector again
                call    fdc_read_phys
                pop     hl
                ld      (FDC_DEST), hl
                pop     hl
                ret
; fdc_seek -- D-DISKCARVE2's helper (seek to track D, wait); here since D-DSKCHG,
; whose stamp needed the bytes beside fdc_prep. Entered only by `call`.
fdc_seek:
                ; 🔴 D-COPYSLOW (2026-11-27): no seek when the head is already on track D. Every sector seeked
                ; (with verify: the ID it reads lets the wanted sector pass, ~a rotation lost per sector):
                ; a 32 KB COPY issued 380 seeks for 380 sector commands, the CF-3300 5, and took 86.5 s to its
                ; 21.8 (scratchpad/AE_copyslow_fdc32.out). A stale Track register costs one failed attempt,
                ; which restores and seeks again (fdc_again). CLEAN-ROOM: WD2793 datasheet; own code.
                ld      a, (FDC_TRACK)
                cp      d
                ret     z               ; on track: nothing to do
                ld      a, d            ; track number via the Data register
                ld      (FDC_DATA), a
                ld      a, CMD_SEEK
                jp      fdc_cmd         ; fdc_restore's store (D-DISKREREAD); jp from the hole

; (ig_dpb, init_gate's DPBLIST tail -- D-CLAIM473 -- went to the pad before $5C11: D-COMLOAD, 2026-12-02.)

; --- D-DISKMSX2HOST (2026-11-27): THE SUBSLOTS ARE THE HOST'S, NOT "RAM 0, DISK ROM 1" ---------------------
; On C-BIOS MSX2 the RAM is subslot 2 (3-0 is the sub ROM); on MSX2+ the disk ROM sits in 3-3 (3-1 is the music
; ROM). The page-1 switches hard-coded MSX1's layout; these patch the installed RAM copies with the host's bits
; (scratchpad/AE_msx2host_boottrace.out, AE_msx2host_ptrace.out: MSX-DOS restarted / never reached our BDOS).
; CLEAN-ROOM: MSX2 Technical Handbook secondary-slot register ($FFFF, read inverted) and slot byte F000SSPP.
; (ram_p1bits moved in front of the $4217 pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: room before $75A5)

; zb_host_cmp -- Z = zerobas BASIC hosts the disk ROM (ZB_HOST = ZB_HOST_SIG), Cy = 0; HL / DE changed, A kept.
; (D-FOREIGNBASIC step 1b, 2026-12-04: hk_format_gate's and hrunc_tail's compare, shared -- 1 B net.)
zb_host_cmp:
                ld      hl,(ZB_HOST)
                ld      de,ZB_HOST_SIG
                jp      hl_cmp_de           ; or a / sbc hl,de / ret (hl_cmp_eoc's tail; slice B's room, 1 B)
; (hk_format_gate -- MOVED by D-FOREIGNBASIC slice C (2026-12-04) beside fmt_dos, whose tail it shares.)
; (bb_term moved in front of the $47D1 pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: room before $75A5)
; conout_dirio_out -- BDOS $06 DIRIO with E <> $FF: the char straight to CHPUT. On the CF-3300 it neither
; moves the logical column nor expands TAB (BDOSXL R2a / H / R2l: `XYZ` leaves it 0, from 2 it stays 2,
; a TAB at 36 stays 36). (disk/runtime.asm's conout_body jumps here.) Entry as conout_not_dispatch: caller's HL then AF on the stack.
conout_dirio_out:
                pop     hl
                ld      a, ($F237)
                push    af
                call    conout_emit_e       ; CHPUT (its column step undone below)
                pop     af
                ld      ($F237), a
                pop     af
                ld      a, e
                ret
; (dpb_mnt moved in front of the $50D5 pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: room before $75A5)
; swr_have -- 🔨 D-COPYSLOW 2.4b-2 S4: BDOS_WRBUFLEN := HL := the file's bytes in sector n
; (WRBLK_CURSEC, swr_pos's): 512 before the size's sector, size AND 511 in it, 0 past
; it. bdos_seqwrite_body reads the sector first when it is not 0 (the record may land
; among file bytes now: SEQWRITE writes at the FCB's record). Clobbers A, DE.
swr_have:
                ld      hl, (FAT_FILESIZE + 1)
                call    hl_shr1             ; HL = size >> 9
                ld      de, (WRBLK_CURSEC)  ; DE = n
                or      a
                sbc     hl, de
                ld      hl, 0
                jr      c, sh_set           ; n past the size's sector: 0
                ld      h, 2
                jr      nz, sh_set          ; before it: 512
                ld      hl, (FAT_FILESIZE)
                ld      a, h
                and     1
                ld      h, a                ; in it: size AND 511
sh_set:
                ld      (BDOS_WRBUFLEN), hl
                ret
; a0_getb -- hk_agetb's byte (D-COPYSLOW 2.4b-5 S6c): channel #0's next byte, from FCB #0 + block #0 through
; the INPUT channel's reader (din_peek / din_take). C = the byte, B kept (the measured ABI: BC crosses
; intact); CF = the end (nothing left, a Ctrl-Z, a failed read -- its code pending). Clobbers A, DE, HL, IX.
a0_getb:
                push    bc
                call    a0_ix               ; IX = FCB #0
                call    din_peek            ; A = the byte, CF = the end
                call    nc, din_take        ; consumed (A, F kept)
                pop     bc
                ld      c,a                 ; (ld keeps CF)
                ret
; dsl_prompt -- drv_select's prompt (D-DSKIB), moved here by D-COPYSLOW step 3 S2 (2026-12-01): the $509F
; region had no room for the invalidation, which comes first -- the other disk's FAT is not the image's.
;   in   A = the new drive, 0 / 1 (DSK_CURDRV already holds it)
dsl_prompt:
                push    ix
                push    af                  ; the new drive, 0 / 1
                call    img_inval           ; D-COPYSLOW step 3 S2: the other disk -- BEFORE the prompt
                                            ; (A, F only)
                ld      hl,dsl_text_nl      ; CR LF first, at column 1 too (D-SWAPCRLF: the CF-3300's blank row)
                call    hke_pr
                ld      hl,dsl_text_1
                call    hke_pr
                pop     af
                add     a,'A'
                call    CHPUT               ; the drive letter
                ld      hl,dsl_text_2
                call    hke_pr
                ld      ix,DK_CHGET
                call    calbak              ; ONE key, with main in page 1
                ld      hl,dsl_text_nl
                call    hke_pr
                pop     ix
                ret
; mnt_keep -- 🔨 D-COPYSLOW step 3 S2 (2026-12-01): fat_mount's first act, the CF-3300's "unchanged" mount. The
; drive select first (DK_FCB_DRV -> dsel_bdos: the swap prompt, which invalidates the image -- fat_geom_read's
; until S2); then, when IMG_ST bit 0 says the image is loaded and valid (the CURRENT drive's: every change of
; DSK_CURDRV after INIT is a swap prompt that flushes and clears it first; D-DRVBIMAGE step 1, 2026-12-02: drive
; B's too -- img_load set it for A only, so a `DIR B:` reloaded B's FAT at every mount, 22 reads to the CF's 6) and the last sector command is under 2 s old (dsk_aged, DSKCHG's own rule), NO READ: the
; geometry cells come from the current drive's DPB (dpb_geo) and Cy = 0. M2 (AE_m2_dirty.out): the CF's mount within the
; window reads nothing; past it, the media sector, then the whole image. Otherwise the image is invalidated
; (IMG_ST bit 0 := 0) and Cy = 1: fat_mount's full mount, which sets bit 0 again only when it succeeds. A skipped mount issues no sector command, so DSK_STAMP -- and the window -- does not move.
; 🔨 D-COPYSLOW step 3 S3 (2026-12-01): the invalidation clears bit 0 ONLY (it was img_inval, IMG_ST := 0): a
; dirty image (bit 7) survives into the full mount, which reads the media sector and the geometry and then KEEPS
; the image (img_load) -- M2 (AE_m2_dirty.out): the CF-3300's DSKF 10 s after PRINT# read the media sector only,
; and its CLOSE then wrote the image it had kept. Chosen over "flush, then reload": the CF writes nothing there,
; and a reload over the dirty image would lose the allocations (plan hazard 2).
;   out  Cy = 0 kept (cells refilled; A trashed), Cy = 1 mount in full. Trashes AF, BC, DE, HL.
mnt_keep:
                ld      a, (DK_FCB_DRV)     ; D-DSKIB: the drive this operation named
                call    dsel_bdos           ; -> the swap prompt when it is the other one
                                            ; (D-DOSDRVB: under MSX-DOS too)
                ld      a, (IMG_ST)
                rrca                        ; Cy = bit 0: the image loaded and valid
                jr      nc, mk_full
                call    dsk_aged
                jr      nc, dpb_geo         ; within the window (dsk_aged: 60 interrupts): kept
mk_full:
                ld      hl, IMG_ST          ; D-COPYSLOW step 3 S3: bit 0 only -- a DIRTY image (bit 7) is
                res     0, (hl)             ; KEPT across the full mount (M2: the CF-3300 reads the media
                scf                         ; sector and keeps it); img_load skips its read then
                ret
; dpb_geo -- D-COPYSLOW step 3 S2: the 7 geometry cells from the current drive's DPB (dpb_fill's encoding, which a full
; mount wrote from the same cells): SPC = +6 + 1, FATSTART +8, NUMFATS +10, FIRSTDATA +12, TOTCLUS = +14 + 1,
; SECPERFAT +16 (a byte: img_load refuses more than 3), FIRSTROOT +17. The cells are per-call (2.4b-1a) and
; INIT's stack runs above them, so they are refilled, not trusted. Out: Cy = 0. Trashes AF, BC, DE, HL.
dpb_geo:
                call    dpb_ptr             ; HL = DPB +0 (DSK_CURDRV's: A's or B's)
                ld      de, 6
                add     hl, de              ; +6 cluster mask
                ld      a, (hl)
                inc     a
                ld      de, FAT_SECPERCLUS
                ld      (de), a
                inc     de                  ; DE = FAT_FATSTART
                inc     hl
                inc     hl                  ; +8
                call    ldi2                ; FATSTART; HL = +10
                ld      a, (hl)             ; NUMFATS, stored after FIRSTDATA: DE ends on it (2 B)
                inc     hl
                inc     hl                  ; +12
                ld      de, FAT_FIRSTDATA
                call    ldi2                ; FIRSTDATA; HL = +14
                ld      (de), a             ; FAT_NUMFATS
    IF FAT_NUMFATS - FAT_FIRSTDATA - 2
                db      DPB_GEO_NUMFATS_MUST_FOLLOW_FIRSTDATA
    ENDIF
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl                  ; +16
                inc     de                  ; clusters + 1 -> + 2
                ld      (FAT_TOTCLUS), de
                ld      e, (hl)
                ld      d, 0
                ld      (FAT_SECPERFAT), de
                inc     hl                  ; +17
                ld      de, FAT_FIRSTROOT
; ldi2 -- two LDIs (Cy kept). dpb_geo's tail; 4 more sites (D-FOREIGNBASIC step 1a, 2026-12-04: 1 B each)
ldi2:
                ldi
                ldi                         ; FIRSTROOT
                ret                         ; Cy = 0: the `add hl, de` above (a page-3 DPB does not wrap);
                                            ; no `inc` / `ld` / `ldi` after it touches Cy
; img_flush -- 🔨 D-COPYSLOW step 3 S3 (2026-12-01): THE CF-3300'S FAT WRITE-BACK. When the image is dirty
; (IMG_ST bit 7): for each FAT copy k < NUMFATS, its SECPERFAT sectors written from the image to FATSTART +
; k * SECPERFAT, then read back -- READ ONLY, nothing compared or kept (Joost's Q1 ruling, "Read only, as the
; CF": the FDC's CRC / RNF is the check) -- then bit 7 cleared. M1 / M2 (AE_m1_fatwb.out, AE_m2_dirty.out):
; `W2 W3 W4 R2 R3 R4 W5 W6 W7 R5 R6 R7` after the directory sector. Clean: nothing at all, A / F only.
; The read-back lands in SECTOR_BUF (read_sector_nh: no PUT-cache check), not FAT_MBUF: at every call site
; FAT_MBUF may still be live -- the directory sector close_read / hkc_fin patch again after fat_dir_update, a
; PUT's held data sector (RND_HSEC, written at CLOSE or the next read), the DSKI$ / DSKO$ buffer (DSKBUF_PTR) --
; while SECTOR_BUF holds nothing across these points (a write's data is on disk already, and every transfer
; clears SEQREAD's tag, dbt_clr). A failure -- the write or the read-back -- returns Cy = 1 with A / DISKOP_ERR
; the code (dc_result; under MSX-DOS bdos_dskio has run DISKVE's handler first), bit 7 STILL SET: the next
; img_flush writes it all again. Drive A only: B writes through (fat_write_fat_entry's fwe_b).
;   out: Cy = 0 clean / written, Cy = 1 failed. Trashes AF, BC, DE, HL.
img_flush:
                call    dbuf_flush          ; D-WPFILE (a) S4: the held WRSEQ sector first (DSKRST and the drive
                ld      a, (IMG_ST)         ; swap reach here; the read-back below goes into SECTOR_BUF)
                add     a, a                ; Cy = bit 7, dirty
                ret     nc                  ; clean: nothing to write (Cy = 0)
                ld      a, (FAT_SECPERFAT)
                ld      b, a                ; B = sectors per copy (1..3: img_load's refusal)
                ld      hl, FAT_IMG         ; the whole image
                ld      de, 0               ; from the FAT's first sector
                scf                         ; read each copy back
                call    img_wr
                ret     c                   ; still dirty, the code pending
                ld      hl, IMG_ST
                res     7, (hl)             ; clean
                ret                         ; Cy = 0 (img_wr's `or a`)
; img_wr -- D-COPYSLOW step 3 S3: B image sectors from HL to FAT sector DE (0-based within a copy) of EVERY FAT
; copy, one sector command each (fatprim_write_sector), and, when Cy = 1 on entry, each copy's sectors read back
; at once after it into SECTOR_BUF (read_sector_nh), discarded. img_flush's (the whole image, read back) and
; drive B's write-through (fwe_b: an entry's one or two sectors, no read-back).
;   out: Cy = 0 done; Cy = 1 a transfer failed (A = the code, dc_result). Trashes AF, BC, DE, HL.
img_wr:
                push    af                  ; [Cy = read back]
                push    hl
                ld      hl, (FAT_FATSTART)
                add     hl, de
                ex      de, hl              ; DE = copy 0's first sector
                pop     hl
                ld      a, (FAT_NUMFATS)
                ld      c, a                ; C = copies to write
iw_copy:
                push    bc
                push    de
                push    hl                  ; [read back] [BC] [DE] [HL]: this copy's start
iw_w:
                push    bc
                push    de
                push    hl
                call    fatprim_write_sector    ; HL -> sector DE
                pop     hl
                pop     de
                pop     bc
                jp      c, iw_fail          ; (jp: in front of $607B)
                inc     h
                inc     h                   ; the next image sector
                inc     de
                djnz    iw_w
                pop     hl
                pop     de
                pop     bc
                pop     af
                push    af
                jr      nc, iw_next         ; no read-back (drive B's write-through)
                push    bc
                push    de
                push    hl
iw_r:
                push    bc
                push    de
                ld      hl, SECTOR_BUF
                call    read_sector_nh      ; read only: nothing compared, nothing kept
                pop     de
                pop     bc
                jp      c, iw_fail          ; (jp: in front of $607B)
                inc     de
                djnz    iw_r
                pop     hl
                pop     de
                pop     bc
iw_next:
                push    hl
                ld      hl, (FAT_SECPERFAT)
                add     hl, de
                ex      de, hl              ; DE = the same sector of the next copy
                pop     hl
                dec     c
                jr      nz, iw_copy
                pop     af
                or      a                   ; Cy = 0
                ret
; (bb_dskrst moved in front of the $46BA pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: room before $75A5)
; (iw_fail moved in front of the $607B pin, 2026-12-03: room before $75A5 for the FCB mode bytes)
; mnt_if -- D-COPYSLOW step 3 S2 (2026-12-01): the mount test wrblk_fcbstate and k47b2_at both made, "mount
; only when the geometry has never been read" (FAT_SECPERCLUS = 0; RDBLK's own rule, D-BLKIOPERCALL), now also
; "... or the drive is A and its image is not valid" -- so a swap, FORMAT, WRABS, DSKO$, an outside write or a
; failed transfer between two RDBLK / WRBLK calls costs a mount (which then loads in full) instead of a
; write-back (S1 / S2: a write-through) from a FAT image that is not the disk's. Drive B keeps the old rule (no image of its own: S4,
; after D-DOSDRVBX). Within the window fat_mount's own skip (mnt_keep) still reads nothing. Past 2 s with a valid
; image the old rule holds too: no mount (the CF's media check there is not modelled -- a later step).
;   out  Cy = 1 the mount failed (fat_mount's); Cy = 0 mounted or kept. Trashes what fat_mount does.
mnt_if:
                ld      a, (FAT_SECPERCLUS)
                or      a
                jr      z, mi_mount         ; never mounted (A = 0, Z, Cy = 0: as at the end)
                ld      a, (DSK_CURDRV)
                or      a
                ret     nz                  ; B: the old rule (Cy = 0)
                ld      a, (IMG_ST)
                and     1
                ret     nz                  ; A's image valid: kept (Cy = 0)
mi_mount:
                jp      fat_mount
; (dskio_ext moved in front of the $4FB8 pin by D-DISKCARVE, 2026-12-02: 14 B for D-WPFILE (b))
; dbuf_chk / dbuf_flush / wrseq_flush -- D-WPFILE (a) S4 (2026-12-02; Joost: "Match the CF-3300"): a BDOS WRSEQ's
; sector is HELD in FAT_DBUF ($ED95) -- DBUF_DIRTY names it -- and written when a write leaves it, at FCLOSE,
; DSKRST (img_flush), WRRND (wr_sbuf), a WRBLK of that whole sector (wh_pre drops it), or when a read needs FAT_DBUF
; for another sector. D-BLKIOPERCALL (2026-12-03): WRBLK holds its part-written sectors the same way. Measured on the
; CF-3300 (scratchpad/AE_wpfile_*.out): one data buffer for all files; directory work and RDABS leave it.
; dbuf_chk -- read_sector_nh's first act. In DE = the sector, HL = the destination (kept). A read into FAT_DBUF
; (high byte $ED: no other destination has it -- LOAD's in-place reads end below $E595, FAT_MBUF is $EB95) of
; the HELD sector is served from the buffer (read_sector_nh returns at once, A = 0, Cy = 0); of another sector,
; the held one is written first.
dbuf_chk:
                ld      a, h
                cp      high FAT_DBUF
                ret     nz
                push    hl
                ld      hl, (DBUF_DIRTY)
                ld      a, h
                or      l
                jr      z, dck_go           ; nothing held
                sbc     hl, de              ; (Cy = 0)
                jr      nz, dck_flush       ; another sector
                pop     hl
                pop     af                  ; read_sector_nh's return: the buffer holds it already
                xor     a                   ; A = 0, Cy = 0: DSKIO's success
                ret
; (💰 FB-ROOM (2026-12-03): dck_go -- pop hl / ret -- is dbf_out's tail below, 2 B.)
dck_flush:
                pop     hl                  ; dbuf_flush keeps HL / DE: the same exit (2 B)
; dbuf_flush -- write the held sector, if any (DBUF_DIRTY := 0 first; a failed write is dropped -- the call that
; needed the buffer goes on, as after Ignore). Keeps DE, HL; clobbers AF, BC.
dbuf_flush:
                push    hl
                push    de
                push    bc                  ; (D-BLKIOPERCALL: WRBLK's loop keeps its chunk in BC across it)
                ld      de, (DBUF_DIRTY)
                ld      a, d
                or      e
                jr      z, dbf_out
                call    dbuf_drop           ; DBUF_DIRTY := 0 (HL kept; reloaded below) -- D-FOREIGNBASIC's room
                ld      hl, FAT_DBUF
                call    write_sector
dbf_out:
                pop     bc
                pop     de
dck_go:
                pop     hl
                ret
; wrseq_flush -- WRSEQ's fat_flush_data_sector, HELD: DBUF_DIRTY $FFFF asks ffds_haveclus to keep the sector.
; Cy = 1 comes only from BEFORE that point (no cluster: disk full / the FAT entry), with $FFFF left -- then
; nothing is held and the tag is stale. Cy kept (dbt_clr and the stores keep the flags); A is bsw_full's to set.
wrseq_flush:
                ld      hl, $FFFF
                ld      (DBUF_DIRTY), hl
                call    fat_flush_data_sector
                ret     nc
                ld      hl, 0
                ld      (DBUF_DIRTY), hl
                jp      dbt_clr
; bdd_nr -- D-EMPTYDRV (2026-12-02): Z when an Ignore must go round again -- the code in C is NOT READY on a READ
; (2: the write bit clear) and the read's destination (bdos_dskio's saved HL, SP + 8 here) is FAT_MBUF ($EB95):
; the directory and mount sectors (D-WPFILE S1 / S2), the CF-3300's own directory buffer. On an emptied drive the
; CF-3300 re-asks SFIRST / FOPEN for ever, while RDABS (into the DTA; also past the last cylinder, code 2 too --
; BDOSXE) and RDSEQ (into $ED95) take the Ignore (scratchpad/AE_edr_scen2.out). A = $FF ("ignored") either way.
bdd_nr:
                ld      a, c
                cp      2
                jr      nz, bnr_out
                ld      hl, 9
                add     hl, sp
                ld      a, (hl)             ; the saved HL's high byte
                cp      high FAT_MBUF
bnr_out:
                ld      a, $FF
                ret
; dsel_keep -- D-DOSDRVBX2 (3): fcb_drv's tail under MSX-DOS -- DK_FCB_DRV := A (the FCB's drive code), then
; dsel_bdos (the swap prompt) with HL / DE / BC kept: fcb_drv's callers hold the FCB in DE. (IX: dsel_bdos's DOS
; path keeps it -- img_inval saves it; CHPUT, CHGET and innoe_body do not touch it.) Reached by `jp` from fcb_drv.
dsel_keep:
                ld      (DK_FCB_DRV), a
                push    hl
                push    de
                push    bc
                call    dsel_bdos
                jr      dbf_out             ; pop bc / de / hl, ret (D-FOREIGNBASIC's room)
; p1n_tmpl -- D-P1NONEXP (2026-12-03): P1_BLIT's body for a primary slot of its own (p1_sel): page 1's primary
; := the RAM's for the copy. The IFF handling is p1_blit_tmpl's (D-TPAPTAIL (b), D-IFFREAD2): `in a,(n)` leaves
; the flags, so the pushed F is still the IFF read's.   in / out: as p1_blit_tmpl
p1n_tmpl:
                ld      a, i
                jp      pe, P1_BLIT + (p1n_iff - p1n_tmpl)
                ld      a, i
p1n_iff:        di
                in      a, ($A8)
                push    af
p1n_flip:       xor     0                   ; page 1's primary bits: ours -> the RAM's (install_p1blit)
                out     ($A8), a
                ldir
                pop     af
                out     ($A8), a
                ret     po
                ei
                ret
p1n_end:
