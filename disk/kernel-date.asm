; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; The date and time kernel entries, MKI$'s coercion and COPY's body.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See zerobas's disk/PROVENANCE.md.

; ===== Relocated Disk-BASIC routine bodies ($5456-$5FE4 gap) =====
; Each colliding routine's body lives here; its low-region slot holds `entry: jp entry_body`, and each
; body ends with a `jp` back to the label that followed it, so fall-through is preserved. Callers reach
; the routine through its unchanged low-region entry label.
; (fat_find_body is in runtime.asm; tier2-m22-cpmver-spec.md §4.6.)



; --- random record multiply for hk_dget (own code) ---

; k402d_body -- the $402D entry MSXDOS.SYS calls: this disk ROM's slot, also as the second one: a DOS 2 kernel's
; prompt ($F24F) asks for it and comes back to page 1 by it. Out: A = the slot ID, page 1's, with
; the flags of `or a`, B = 0, DE kept. In an expanded slot C = $80 + its primary slot and HL = that slot's SLTTBL cell ($FCC5 + it),
; else C = the slot and HL = its EXPTBL cell ($FCC1 + it). The originals' answers, measured as a black box (HL is never called).
; Evidence: evidence/K402D_run.out, evidence/diskentry_probe.py.
k402d_body:
                in      a, ($A8)
                rrca
                rrca
                and     3
                ld      c, a                ; page 1's primary slot
                ld      b, 0
                ld      hl, EXPTBL
                add     hl, bc
                ld      a, (hl)
                and     $80
                jr      z, k4d_p
                inc     hl
                inc     hl
                inc     hl
                inc     hl                  ; SLTTBL
                ld      a, (hl)
                and     $0C
                or      $80
                set     7, c
k4d_p:
                or      c
                ret
; dout_secread -- FAT_DBUF := the sector at (FAT_CURCLUS, FAT_CLUSSEC). Cy = I/O error. The address
; arithmetic is clus_sec, shared with the random record engine's chain walk (frnd_locate).
dout_secread:
                call    fwr_sec             ; DE = the sector
                jp      rs_dbuf
; far_choice -- FORMAT's menu for drive A, CHOICE ($4019) of the disk ROM it belongs to, on a new line. Out: Cy = 1 printed;
; Cy = 0, A = '2': that ROM has one format and no text (HL = 0; the '2' is what the NMS 1200's dialogue passes then).
; Evidence: evidence/fardrive_ref.out.
far_choice:
                ld      hl, (DSK_CURDRV)
                push    hl                  ; not selected yet: the prompt for the other diskette comes after the questions
                ld      (DSK_CURDRV), a
                call    dsb_nl
                ld      ix, $4019
                call    far_call
                ld      a, h
                or      l
                jr      z, fch_out
                ld      a, (DSK_CURDRV)
                call    far_unit            ; IYh = the slot
fch_lp:
                ld      a, iyh
                call    RDSLT
                or      a
                jr      z, fch_end
                ld      e, a
                call    conout_emit_e
                inc     hl
                jr      fch_lp
FAR_PART        defl    17
                include "far.asm"
jp_iy:
                jp      (iy)
fmt_t_q:        db      "? ",0
lstout_body:
                call    bios_in             ; no interrupt while the BIOS is half-mapped (E kept)
                ld      a, e                ; the character arrives in E ($5465 LSTOUT contract)
                call    $00A5               ; LPTOUT - output A to the list device
                jp      dirioin_done        ; page 0 back, EI, HL back
; nm_cmp -- Z iff PROCNM holds the 0-terminated 6-letter name at DE (7 bytes compared).
nm_cmp:
                ld      hl,PROCNM
                ld      b,7
nmc_lp:
                ld      a,(de)
                cp      (hl)
                ret     nz
                inc     hl
                inc     de
                djnz    nmc_lp
                ret
bde_go:
                ld      a, (DISKOP_ERR)
                jp      hk_err_exit         ; ERROR, as a statement's
; Ctrl-J: a new screen line (CR LF), nothing stored, the template position unchanged, as all four references
; (evidence/AE_buftmpl.out, rows ctlj*).
ed_lf:
                call    ed_msg
                db      13, 10, "$"
                ret
                ds      $553C - $, $00      ; pad to the _GDATE entry
; --- MSX-DOS-1 kernel _GDATE entry: $553C ($4000 + $153C) ---
; The kernel BDOS dispatcher routes _GDATE ($2A) here after paging in the disk ROM via the $F368 hook;
; gdate_handler jumps to gdate_body, which returns the stored date. Return contract (black-box, at the
; GDATE return $CC04): HL=year, D=month, E=day, A=day-of-week(0=Sun), BC=0, F=$44.
; `xor a` yields A=$00 and F=$44 (Z|P/V) exactly; the preceding loads do not disturb the flags.
; Documented default + black-box return contract; no stock bytes. See disk/docs/bdos/GDATE.md.
gdate_handler:
                jp      gdate_body          ; the stored date
; f365_iord_tmpl -- body for the fixed disk-work-area slot-read stub at $F365. Reads the PPI primary-slot-select
; register (port $A8) and returns; the disk-ROM work area's own per-char output loop CALLs this fixed address
; (observed black-box: reader PC = $F365 itself, an executed 2-instruction stub; docs/tier2-m15-spec.md §7.2).
; Installed at the FIXED address $F365 (the kernel calls it by that absolute address, like WA_JMPTAB) by
; install_f365.
; CLEAN-ROOM: IN A,(n) reading port $A8 is the documented i8255 PPI primary-slot-
; select register (MSX2 TH ch.2 / i8255 PPI datasheet, docs/allowed-sources.md class
; A) -- our own encoding of a public 2-instruction sequence, not read from the ROM.
;   in: - ; out: A = primary-slot register; other registers preserved
; install_f365 -- copies f365_iord_tmpl to $F365. build_resident (init.asm) reaches it by a single 3-byte
; `call`: an inline copy there overflows that region's canonical-address budget and 3-pass assembly
; silently emits an empty object file (tier2-m15-spec.md §7.1/§7.2).
; Evidence: evidence/sdatemem.out.
install_f365:
                call    put_block
                dw      f365_iord_end - f365_iord_tmpl, F365_STUB
f365_iord_tmpl:
                in      a, ($A8)
                ret
f365_iord_end:
                ret
; wr_sp -- SAVE's marker, BSAVE's marker and header: DE bytes out in one WRBLK, from the stack, the marker in the high byte of the
; caller's last word.
wr_sp:
                ld      hl,3
                add     hl,sp
                ex      de,hl
                jp      wr_blk
; --- MSX-DOS-1 kernel _SDATE entry: $5552 ---
; Measured (oracle) on our own ROM: the first page-1 PC during SDATE is $5552. The entry must hold the jump: zero padding
; would NOP-slide into the pinned `jp gtime_body`
; at $55DB and return A = 0 for every date.
                ds      $5552 - $, $00
k_5552:
; sdate_body -- BDOS $2B SDATE: HL = year, D = month, E = day; out: A = 0 set / $FF not a date. A date goes to
; DATE_DAYS and to the clock chip, whose day of the week stays as it is, as on the references.
; $F306 is left as the dispatcher set it: A is the result, mirrored into L.
; Evidence: evidence/AE_xclkdos_msx2.out.
sdate_body:
                push    hl
                push    de
                call    sd_days
                pop     de
                pop     hl
                or      a
                ret     nz
                ld      a, l
                sub     low 1980
                ld      h, a                ; H = year - 1980
                ld      l, d
                ld      d, e
                ld      c, CLK_YEAR
; (falls into clk_put, A = 0)
; clk_put -- the chip's three numbers below and at register C := H, L, D (as clk_get reads them); without a chip
; nothing. The clock stands still meanwhile, as on the references. Out: A = 0, Z; HL, DE kept.
clk_put:
                ld      a, (CLK_FOUND)
                or      a
                ret     z
                xor     a
                call    clk_mode
                ld      a, h
                call    clk_wr2
                ld      a, l
                call    clk_wr2
                ld      a, d
                call    clk_wr2
                jp      clk_run
; fmt_err: the motor off, A / F kept (FORMAT's error exit).
fmt_err:
                push    af
                call    mtoff
                pop     af
                ret
; timi_keep -- DRVINT := the slot and the address H.TIMI calls; three zeroes when it holds no `rst $30`, as the
; references (evidence/twodrives_ref.out). Zeroes too for a jump, which stops the references. timi_to: the same to DE. Out: interrupts off.
timi_keep:
                ld      de, DRVINT
timi_to:
                ld      hl, H_TIMI
                ld      bc, 3
                di
                ld      a, (hl)
                inc     hl
                cp      $F7
                jr      z, tk_copy
                ld      hl, $400A           ; the ROM header's zeroes
tk_copy:
                ldir
                ret

                ds      $5597 - $, $00
; $5597, MS-BASIC's test of a value's type, which RST $28 gets to: A and the flags by VALTYP, an integer S, a string Z, a single
; P odd, a double NC. The math pack in page 0 calls it, on an MSX1 BASIC too while a disk ROM is in page 1, so it is here as well.
; Evidence: probes/disk/foreignbasic_acceptance.py (row mks).
                ld      a,(FACTYP)
                sub     3
                cp      5
                jr      z,gty_dbl
                or      a
                scf
                ret
gty_dbl:
                or      a
                ret
; dsk_phyd -- DSKI$'s (Cy = 0) or DSKO$'s (Cy = 1) sector DE of drive C, through H.PHYD as on the references, so an
; extension that takes the hook has these two as well. HL, BC and A as they pass them.
dsk_phyd:
                push    af
                push    de
                call    dph_sel
                ld      a, (IMG_ST)
                add     a, a                ; a FAT waits to be written: no look, the buffer holds DSKO$'s sector
                ccf
                call    c, drv_aged         ; another disk by now? Then its layout first: no disk and one without a format end here
                call    c, fat_mount
                jp      c, hkd_chk
                pop     de
                ld      bc, $0100
                call    med_c
                pop     af
                ld      a, (DSK_CURDRV)
                ld      hl, (DSKBUF_PTR)
                call    HPHYD
                jp      hkd_xfr
; cc_chk -- INNOE ($08) and CONIN ($01) take a Ctrl-C as BUFIN does, on the CF-3300 under MSX-DOS and through
; $F37D from BASIC alike: `^C` and the warm boot, or BASIC's prompt without an echo (cc_break's two arms below).
; Any other key goes back to the caller. DIRIN ($07) returns a Ctrl-C as a key.
; Evidence: evidence/AE_dosctlc_fns.out, evidence/AE_basctlc_fns.out.
cc_chk:
                call    con_sw
                jp      z, innoe_body       ; Ctrl-P / Ctrl-N: the echo switched, the next key
                                            ; (disk/kernel-console.asm)
; cc_chk's end (disk/runtime.asm): a Ctrl-C breaks, any other key goes back.
cc_brk:
                cp      $03
                ret     nz
                jp      cc_break
bsw_err:                                    ; BDOS SEQWRITE's failure (kernel-dirsearch.asm): A = $FF
                ld      a, $FF
                ret
                ds      $55DB - $, $00  ; pad to the $55DB GTIME entry
k_55DB:
                                        ; BDOS $2C GTIME entry
; gtime_body -- BDOS $2C GTIME: BC = HL = hour and minute, D = second, E = 0, A = 0. Without a clock chip
; 00:00:00 (R-BS-TIME).
; Evidence: evidence/AE_xclkdos_msx2.out.
gtime_body:
                ld      c, CLK_HOUR
                call    clk_get
                ld      b, h
                ld      c, l
                ld      e, a
                ret
                ds      $55E6 - $, $00  ; pad to the $55E6 STIME entry
k_55E6:                                     ; BDOS $2D STIME entry
; stime_body -- BDOS $2D STIME ($55E6's body, and bdos_tab's row for $F37D): H hour,
; L minute, D second, E hundredths. Refuses hour 24, minute 60, second 60 and hundredths 100
; with A $FF, as the VG-8020 + NMS 1200 and the CF-3300 (disk/docs/bdos/STIME.md, Errors), and
; takes 23:59:59. The time goes to the clock chip; without one nothing is stored (GTIME still
; reads 0, R-BS-TIME).
; Out: A = 0 / $FF; BC = HL as before.
stime_body:
                ld      a, 23
                cp      h
                jr      c, st_res           ; hour > 23
                ld      a, 59
                cp      l
                jr      c, st_res           ; minute > 59
                cp      d                   ; second > 59 -> Cy
                jr      c, st_res
                ld      a, 99               ; hundredths > 99 -> Cy: the CF-3300 answers $FF to 100
                cp      e                   ; under MSX-DOS too (BDOSXT row 11)
; Evidence: evidence/XT_stock.out.
st_res:
                sbc     a, a                ; A = $FF refused / 0 taken
                ld      c, CLK_HOUR
                call    z, clk_put          ; A = 0
                ld      b, h
                ld      c, l
                ret
                ds      $55FF - $, $00  ; pad to the $55FF VERIFY entry
k_55FF:                                     ; BDOS $2E VERIFY entry
; verify_body -- BDOS $2E VERIFY ($55FF's and bdos_tab's): VERIFY_F := E; A = E, E kept (published contract).
; Evidence: evidence/AE_dc_padwatch.out, evidence/AE_verify1.out.
verify_body:
                ld      a, e                ; E kept for DSKIO's write
                ld      (VERIFY_F), a
                ret
                jp      k5604_body          ; $5604: MSXDOS.SYS's name-field copy (kernel-errtext.asm)

; ===== COMMAND.COM-load kernel entries: veneer scaffold =====
; The relocated MSX-DOS-1 kernel + COMMAND.COM call ~21 disk-ROM entry points at fixed page-1 addresses
; (spec-diskrom-kernel.md §5). Each is exposed as a 3-byte `jp k_XXXX` veneer at its canonical address, with
; the contract body behind it; a stub body only preserves the registers.
; Clean-room: exposing ABI entry points + own contract code, never shared-kernel bytes -- the same
; legitimacy class as the $4010 BIOS jump table. Veneer safety confirmed by a probe.

; choice_txt -- CHOICE's menu (disk/fat.asm `choice`): the CF-3300's text, with the $00
; (evidence/AE_sliceC_fmtrow.out).
choice_txt:
                db      13, 10, "1 - 1 side"
                db      13, 10, "2 - 2 sides"
                db      13, 10, "3 - 1 side, double track"
                db      13, 10, "4 - 2 sides,double track"
                db      13, 10, 13, 10, 0
; rnp_big -- a record number that is a double in DAC, not negative: DE:HL = it. As the disk ROMs of five makers, with
; the math pack's DECDIV ($289F) and INT ($30D1) and BASIC's address conversion ($5432), which raises Overflow.
; IX kept; clobbers the rest and ARG.
rnp_big:
                push    ix
                ld      hl,-8
                add     hl,sp
                ld      sp,hl
                ex      de,hl
                ld      hl,FAC
                ld      bc,8
                ldir                        ; [the number]
                ld      hl,k_65536
                ld      de,ARG
                call    ldir_11             ; (8 of them count)
                call    $289F
                rst     $28                 ; GETYPR: INT is entered with its flags
                call    $30D1
                call    dac_adr
                push    de                  ; [how many times 65536]
                ld      hl,0
                call    u32_dbl             ; DAC := that much of the number
                ld      hl,2
                add     hl,sp
                ld      de,ARG
                call    ldir_11             ; ARG := the number
                call    $268C               ; DAC -= ARG
                ld      hl,FAC
                res     7,(hl)              ; the rest
                call    dac_adr
                pop     hl
                ex      de,hl
                pop     bc
                pop     bc
                pop     bc
                pop     bc
                pop     ix
                ret

; --- hkc_body: COPY through the kernel, as the CF-3300's Disk BASIC ---------
; Entered by hk_copy's absolute `call` (disk/docs/hooks/H.COPY.md).
;
;   in : DISK_FCB_NAME-1 = the source's drive and pattern, COPY_DST = the destination's (as typed)
;   out: A = 0 no match (ERR 53) / 1 copied / 2 the code pending in DISKOP_ERR / 3 a self-copy (ERR 5)
;
; The CF-3300's kernel calls, measured with their registers (evidence/AE_copyregs.out): SFIRST of the source
; pattern, the found entry opened in place as the source's FCB (FOPEN), FMAKE of the destination (an old one is
; made again: no FDEL), then RDBLK of as much as the free RAM holds and WRBLK of what was read, until the source
; is read; the source's date and time into the destination's FCB, FCLOSE, then SNEXT for the next match. The
; walk is live: a destination appended after the cursor is found again, and when its name maps onto itself it is
; the self-copy refusal, after every real copy; one that takes a freed slot before the cursor is not
; (evidence/copymulti_run1.out). A device name is a device: COPY "X" TO "CON" prints X, COPY "NUL" TO "X" makes
; an empty X (evidence/AE_copydev.out).
; The buffer runs from STREND to 256 bytes under the stack, FOR and GOSUB blocks included; with less room than 256 bytes it is
; file 0's, so a COPY always works, as on the references (probes/basic/answers/copyroom.out).
; The drives: each FCB carries its own (+0), and every call asks for its diskette (fcb_drv), in the CF-3300's
; order and number (evidence/AE_copyab2_twodisks.out); on one drive the selects are silent.
; The blocks are the references' (evidence/diskbasic_cells_ref.out): the pattern at DISK_FCB_NAME-1, the source's FCB in
; FND_FCB (SFIRST's DTA), the destination's in COPY_DFCB. On the stack: 0 until a match, then 1; above it the
; caller's DTA.
hkc_body:
                call    dta_push                   ; [DTA]
                                            ; SFIRST / SNEXT fill the source's FCB
                call    dc_ok               ; a failed read leaves its code; the end of the root none
                push    af                  ; [nothing matched yet][DTA]
                ld      de,DISK_FCB_NAME-1  ; the source as an FCB: drive, name
                call    sfirst_body
hkc_lp:
                or      a
                jp      nz,hkc_done2        ; no more
                pop     af
                ld      a,1
                push    af                  ; a match
                ld      hl,COPY_DST
                ld      de,COPY_DFCB
                ld      bc,12
                ldir                        ; the drive and the pattern as typed
                ex      de,hl
                ld      b,25
hkc_z:          ld      (hl),c              ; +12..36 := 0 (C = 0: ldir's)
                inc     hl
                djnz    hkc_z
                ld      de,COPY_DFCB+1
                ld      hl,FND_FCB+1        ; the source's name, as found
                ld      b,11
hkc_df:         ld      a,(de)              ; each '?' takes the source's character there, for a plain source too:
                cp      '?'                 ; `COPY "A1.TXT" TO "H?.TXT"` makes H1.TXT
                jr      nz,hkc_dk
                ld      a,(hl)
                ld      (de),a
hkc_dk:         inc     hl
                inc     de
                djnz    hkc_df
                ld      a,(DISK_FCB_NAME-1) ; the same name on another drive is no self-copy (a drive
                ld      c,a                 ; code: 0 and 1 = A:, 2 = B:, ..)
                ld      a,(COPY_DST)
                call    same_drv
                jr      nz,hkc_open
                ld      b,11                ; compare backwards from where hkc_df left HL / DE
hkc_same:       dec     hl
                dec     de
                ld      a,(de)              ; case-folded
                call    toupper_cmp
                jr      nz,hkc_open
                djnz    hkc_same
                ld      a,3                 ; all 11 equal: a self-copy, refused -> ERR 5
hkc_out:
                pop     hl                  ; (A kept)
hkc_dta:
                pop     hl
                jp      dta_set             ; the caller's DTA back
hkc_open:
                ld      ix,FND_FCB
                call    msn_fopen           ; opened, record size 1; A = 0
                jr      nz,hkc_fail
                call    rr_set              ; from the first byte
                ld      ix,COPY_DFCB        ; the destination's FCB: made before the source is read, as on the
                push    ix                  ; CF-3300 (its diskette is asked for first; evidence/copydrive_probe.py)
                pop     de
                call    bdos_create_body    ; FMAKE: an old file's chain freed, the entry made or truncated
                call    msn_rs              ; Z: made, A = 0
                jr      nz,hkc_fail
                call    rr_set
hkc_pass:
                ld      ix,FND_FCB
                call    buf_room            ; the buffer: the free RAM
                call    rd_blk              ; HL = the bytes read
                call    derr
                jr      nz,hkc_fail
                ld      ix,COPY_DFCB
                ld      a,l
                or      h
                jr      z,hkc_last          ; nothing more (a chain shorter than the size stamps what arrived)
                call    wr_blk1             ; from the buffer, where the DTA is since the read
                jr      nz,hkc_fail
                ld      ix,FND_FCB          ; the source: read up to its size? (RR - size, 24 bits)
                ld      a,(ix+33)
                sub     (ix+16)
                ld      a,(ix+34)
                sbc     a,(ix+17)
                ld      a,(ix+35)
                sbc     a,(ix+18)
                jr      c,hkc_pass
hkc_last:
                ld      de,COPY_DFCB+20
                ld      hl,FND_FCB+20
                call    copy4               ; the source's date and time (+20..23): FCLOSE writes them
                ld      de,COPY_DFCB
                call    bdos_close          ; the entry, then the FAT
                or      a
                jr      nz,hkc_fail
                call    dta_fnd             ; (RDBLK and WRBLK moved it to the buffer)
                ld      de,DISK_FCB_NAME-1
                call    snext_body          ; the walk goes on from its cursor
                jp      hkc_lp
hkc_fail:       ld      a,2                 ; the code pending in DISKOP_ERR
                jp      hkc_out
; buf_room -- a buffer for BLOAD ,S, BSAVE ,S and COPY: HL = its size, 256 or more, DE = the buffer: the free RAM, or file 0's.
buf_room:
                call    ram_room
                inc     h
                dec     h
                ret     nz                  ; 256 B or more
                ld      de,(NULBUF)
                ld      hl,256
                ret
; dout_blk -- HL = &block+0, the channel block's MODE byte (2 OUTPUT, 4 RANDOM). IX = the row.
; The block is the word at FILTAB + 2*n, n the row's own channel (not PTRFIL's: FIELD / GET / PUT
; / the open check address other channels' rows). Clobbers A only: DE is saved because callers
; (din_fetch) keep DE across dout_pos / rnd_rec.
dout_blk:
                push    de
                push    ix
                pop     hl
                ld      de, SLOT6_CTRL      ; CTRL's slot 6 (dout_row_b) is channel 6
                or      a
                sbc     hl, de
                ld      a, 6
                jr      z, dbk_have
                call    row_is0             ; HL = slot 0 less the slot: channel x -37
                ld      a, h
                jr      z, dbk_have         ; 0
                ld      de, 37
                xor     a
dbk_ch:
                inc     a
                add     hl, de
                jr      nc, dbk_ch          ; A = its channel
dbk_have:
                call    ft_blk
                pop     de
                ret
