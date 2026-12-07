; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; The disk error texts and the RANDOM record engine's chain walk.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- hk_errp: the disk error texts 60..71, on any BASIC (D-FOREIGNBASIC, scratchpad/AE_errtexts_vg.out) ----------------
; MS-BASIC's own table ends at 59; a disk ROM prints 60..71 through H.ERRP (MSX2 TH's hook; the oracle: AE_errtexts_vg.out --
; a diskless VG-8020 answers "Unprintable error" for all twelve, the NMS 1200 prints them). in E = the code, HL = the
; text BASIC will print (MS-BASIC's convention; zerobas's em_offer the same, sub/errmsg.asm). A code printed here
; returns HL -> a 0 byte in RAM (BASIC prints an empty string after ours; our text is in page 1, which is BASIC's
; ROM again when BASIC prints) and E UNCHANGED; any other returns E / HL as they came. 🔴 NOT E := 0 (2026-12-04):
; after the hand-over (hrunc_tail) MS-BASIC hangs on it, direct and program mode alike -- no Ok
; (scratchpad/AE_fberr2_bisect.out; E kept: scratchpad/AE_fberr2_variants.out "keepe"). The prefix is chosen by
; range, the suffix is the (code - 60)-th 0-terminated string of dke_txt. CHPUT keeps every register (the BIOS's).
hk_errp:
                ld      a, e
                sub     60
                cp      12
                ret     nc                  ; not 60..71: BASIC prints its own
                inc     a
                ld      b, a                ; 1..12
                ld      hl, dke_bad
                cp      5
                jr      c, hke_pre          ; 60..63 "Bad "
                ld      hl, dke_file
                cp      7
                jr      c, hke_pre          ; 64..65 "File "
                ld      hl, dke_disk
                and     3
                jr      z, hke_txt          ; 67 / 71 (8 / 12: the two past 65 with both low bits clear): whole
hke_pre:
                call    hke_pr              ; the prefix (66 / 68..70: "Disk ")
hke_txt:
                ld      hl, dke_txt
                jr      hke_skip
hke_skp1:
                ld      a, (hl)
                inc     hl
                or      a
                jr      nz, hke_skp1
hke_skip:
                djnz    hke_skp1            ; past B - 1 strings: HL = the code's suffix
hke_last:
                call    hke_pr              ; the suffix; A = 0
                ld      hl, DISK_FCB_NAME - 1   ; DISK_FCB_DRV, this ROM's claim: a 0 there (the default drive; every
                ld      (hl), a             ; file statement sets it again) -- BASIC prints nothing more. NOT $FB23:
                ret                         ; MS-BASIC hung on it (scratchpad/AE_errphl.out); E: the code, unchanged
dke_bad:        db      "Bad ", 0
dke_file:       db      "File ", 0
dke_disk:       db      "Disk ", 0
dke_txt:        db      "FAT", 0            ; 60 (the CF-3300's texts, 60..66 / 68..70)
                db      "file mode", 0      ; 61
                db      "drive name", 0     ; 62
                db      "sector number", 0  ; 63
                db      "still open", 0     ; 64
                db      "already exists", 0 ; 65
                db      "full", 0           ; 66
                db      "Too many files", 0 ; 67 (the NMS 1200's text)
                db      "write protected", 0    ; 68
                db      "I/O error", 0      ; 69
                db      "offline", 0        ; 70
                db      "Rename across disk", 0 ; 71 (the NMS 1200's text)
; hrunc_h -- D-DISKROMHOST (2026-11-24): the H.RUNC ($FECB) handler INIT claims
; (hook_tab's H_RUNC row): this ROM's phase 2 and the DOS boot, ONCE. The hook goes
; back to five RETs first -- its RST 30h has run already, and the CALLF returns to the
; stub's own RET at $FECF -- so the later H.RUNC calls (NEW, a typed line, RUN, on
; either host) find a plain RET and phase 2 never repeats. A BASENT restart reruns
; INIT, which claims the hook again, and phase 2 then runs once more, as it ran in
; INIT before. Here in the corridor because the INIT region has 1 B left; it took
; fat_bufinit's 13 B, whose body is inline in init_p2 now (disk/init.asm).
; 🏗️ STEP 2b (2026-11-24): before phase 2 it calls the main ROM's start-up-screen routine
; and makes the second HIMEM claim, as the stock cartridges do in their H.RUNC handler.
hrunc_h:
                ld      hl, $C9C9           ; $FECB..$FECE; $FECF is the stub's own RET:
                ld      (H_RUNC), hl        ; all five RET, as the CF-3300 and the
                ld      (H_RUNC + 2), hl    ; VG-8020 + HBD-F1 leave the hook after it
                                            ; (scratchpad/AE_diskhost_*.out, H.RUNC-all-RET)
                ; --- host contract item 4: the routine whose address the HOST's main ROM keeps
                ; at $7D2F (docs/concepts/disk-rom-host.md): read the word with RDSLT from the
                ; main ROM's slot (EXPTBL) and CALSLT it there, as the HBD-F1 / NMS 1200 do
                ; (scratchpad/AE_dosref_zbcalls.out). It sets up the machine's start-up screen
                ; -- TEXT1 37 columns on the VG-8020 and on zerobas EU (STARTUP_SCREEN = INITXT,
                ; basic/program.asm), SCREEN 1 on the Japanese machines -- before MSX-DOS starts.
                ; Our code reads a byte of whatever main ROM hosts it; RDSLT keeps HL and IX.
                ld      hl, STARTUP_WORD + 1
                call    hr_rdmain           ; A = the high byte
                ld      ixh, a
                dec     hl
                call    hr_rdmain           ; A = the low byte
                ld      ixl, a
                call    calbak              ; CALSLT in the main ROM's slot (disk/driver.asm)
                ; --- the claims, in the CF-3300's moments (D-DISKROMHOST step 4 (c), 2026-11-25;
                ; docs/ram-atlas.md, scratchpad/AE_diskhost2_ref.out): H.RUNC claims to DOS_RESV_TOP
                ; ($DF93) -- the HIMEM MSX-DOS runs with -- and only Disk BASIC's start takes the last
                ; piece, to $DE77 (CTRL held at power-on: the one-drive $E48D, D-BOOTKEYS). Disk BASIC
                ; starts when init_p2 RETURNS (no disk, a data disk, the date prompt, a BASENT
                ; restart); MSX-DOS never returns from it, so the DOS path keeps $DF93. CTRL is read
                ; HERE, before init_p2: the key is still down (the scan and this call are a few ms
                ; apart), not after a date prompt; its HIMEM waits on the stack.
                ld      a, 6
                call    $0141               ; SNSMAT row 6, bit 1 low = CTRL held
                and     $02
                ld      hl, DISK_HIMEM - GETWRK_AREA    ; offsets: layout_rebuild adds CLAIM_D
                jr      nz, hrh_him
                ld      hl, CTRL_HIMEM - GETWRK_AREA
hrh_him:
    IF DISK_HIMEM + 62 + 6*37 > $DF93
                db      SIX_FCB_SLOTS_PAST_DOS_RESV_TOP     ; step 1b: the slots end at DOS_RESV_TOP, as the CF's
    ENDIF
    IF CTRL_HIMEM + 62 + 5*37 > FAT_IMG                     ; D-COPYSLOW step 3 S4: CTRL's slots 1-5 below the image
                db      CTRL_SLOTS_1_5_OVERLAP_THE_FAT_IMAGE
    ENDIF
                push    hl                  ; Disk BASIC's HIMEM, for when init_p2 returns
                ld      hl, DOS_RESV_TOP - GETWRK_AREA
                call    layout_rebuild      ; the H.RUNC claim: MSX-DOS runs with $DF93 (- N)
                call    init_p2             ; MSX-DOS: no return. Otherwise BASIC is next --
                pop     hl
                ; (falls into hrunc_tail: the last claim, FCB #1's mode, then back -- or, on a foreign BASIC,
                ; the hand-over. 📍 D-FOREIGNBASIC step 1a round 2 (2026-12-04): moved here from the hook table's
                ; end so the `jp hrunc_tail` is gone, 3 B. Reached only by hook_tab's H_RUNC row, by label.)
; hrunc_tail -- hrunc_h's end (D-FOREIGNBASIC step 1b, 2026-12-04). The last claim, then FCB #1's mode := 0 (closed:
; it held the RAM's $FF fill, and when H.RUNC returned MS-BASIC's start-up "closed" #1 and #0 as cassette files --
; 5 s each, interrupts off, the motor on, scratchpad/AE_bootgap_vg.out; the NMS 1200 leaves both 0 at each claim,
; AE_bootgap_ref.out. Not in layout_rebuild: at INIT's claim FCB #1 lies on the boot-scan stack.)
; Then on zerobas's main ROM (ZB_HOST = "ZB") back to H.RUNC's caller: main prints our line ($7F7C) and runs
; AUTOEXEC.BAS. On a FOREIGN BASIC there is no later moment to show it (no hook between BASIC's banner and READY,
; and an H.STKE line is wiped by its INITXT -- todo/open/D-FOREIGNBASIC.md), so it does what both reference disk ROMs
; do, measured on the VG-8020 + NMS 1200, the CF-2000 + NMS 1200 and the NMS 8250's own (AE_banner_stk*_*.out,
; AE_banner_target*_*.out, AE_banner_handback_*.out): never returns; BASIC's stack from its top, the screen cleared,
; BASIC's version line through CALBAS, ours under it, then BASIC runs BUF+10 (`RUN`; step 2: RUN"AUTOEXEC.BAS).
hrunc_tail:
                call    layout_rebuild      ; the last claim; DE = FCB #1
                xor     a
                ld      (de), a             ; FCB #1's mode := 0 (closed)
                call    zb_host_cmp         ; (A kept: 0)
                ret     z                   ; zerobas's main: back, as before
                ld      hl, (TXTTAB)        ; the program area: both disk ROMs read the boot sector to $C000 -- on a
                dec     hl                  ; 16 KB machine (the CF-2000) TXTTAB-1 and the end link; the NMS 1200
                ld      (hl), a             ; writes 0, 0, 0 back here (AE_1b_cf2000_c000w_*.out), else RUN reads
                inc     hl                  ; the boot sector as a program: "Syntax error"
                ld      (hl), a
                inc     hl
                ld      (hl), a
                dec     a                   ; A = $FF (the xor's 0)
                ld      (CNSDFG), a         ; the function-key row on, as the references (AE_1b_cf2000_wa_*.out)
                ld      l, a
                ld      h, a
                ld      (CURLIN), hl        ; $FFFF: direct mode -- else an error reads "in 0" (the CF-2000)
                ld      sp, (STKTOP)        ; the H.RUNC frames abandoned, as the references do
                ld      a, 12
                rst     $18                 ; OUTDO (published): the screen cleared
                ld      ix, HO_VERLINE
                call    CALBAS              ; BASIC's version line (+ "Bytes free" on MSX1), and back
                ld      hl, disk_crlf
                call    hke_pr              ; CR LF first, as the references (the cursor is after "Bytes free")
                call    disk_show_banner    ; ours, under it
                ld      hl, ho_tpl
                ld      de, LINEBUF + 9
                ld      bc, ho_tpl_end - ho_tpl
                ldir                        ; BUF+9: 0,"RUN",0, the trampoline behind it (BASIC reads to the 0)
                jp      LINEBUF + 9 + (ho_tramp - ho_tpl)
ho_tpl:         db      0, "RUN", 0
ho_tramp:                                   ; runs in BUF (page 3; position-free): ENASLT takes page 1 from us
                ld      a, (EXPTBL)         ; the main ROM's slot
                ld      h, $40
                call    ENASLT
                ld      hl, LINEBUF + 9     ; the jump state both references leave (AE_banner_handback_*.out):
                ld      de, $000C           ; HL = BUF+9, DE = $000C, BC = $00F3, A = 0, Z, NC
                ld      bc, $00F3
                xor     a
                jp      HO_RUNBUF
ho_tpl_end:
; hkd_ds -- `d,s` at HL (CHRGTR's state): the drive (0..2; 3.. Bad drive name, not a byte Illegal function call),
; selected, then `,`, then the sector. out DE = the sector, HL past it, A = (HL).
hkd_ds:
                call    hkd_num             ; DE = the drive
                ld      a, d
                or      a
                ld      a, 5                ; (flags kept) not a byte: Illegal function call
                jr      nz, hkd_raise
                ld      a, e
                cp      3                   ; D-DSKIB: 2 is B:, the swap prompt (dskib_run.out)
                ld      a, 62               ; Bad drive name (DSKI$(3,0), measured)
                jr      nc, hkd_raise
                ld      a, e
                ld      (DK_FCB_DRV), a
                push    hl
                call    drv_select          ; DSKI$ / DSKO$ go straight through DSKIO, past fat_mount
                pop     hl
                ld      a, (hl)
                cp      ','
                jr      nz, hkd_syn
                call    hkd_chr             ; past `,`
                call    hkd_num             ; DE = the sector
                ld      a, (hl)
                ret
hkd_chk:                                    ; after the sector I/O: CF = failed
                ld      a, (DISKOP_ERR)     ; the mapped code (70 offline, 69 I/O, ...)
                ret     nc
                db      $01                 ; `ld bc,nn` over hkd_syn's `ld a,2` (BC is dead here)
hkd_syn:
                ld      a, 2                ; Syntax error
hkd_raise:
fbi_raise:
                jp      hk_err_exit
; hkd_num -- FRMEVL ($4C64, disk/driver.asm hkd_frm) at HL, the value as an integer in DE; HL past the expression.
hkd_num:
                call    hkd_frm             ; (falls into fb_int)
; fb_int -- D-FOREIGNBASIC slice B: FRMEVL's number in DAC (VALTYP 2: DAC+2; 4 / 8: BCD, the reference's shape on
; both BASICs) as an integer in DE, truncated toward zero; a string Type mismatch, a float of 5+ digits Overflow.
; HL kept. Clobbers A, BC.
fb_int:
                ld      a, (FACTYP)
                cp      3
                ld      de, (FAC + 2)
                ret     c                   ; VALTYP 2: the integer
                ld      a, 13               ; (flags kept) a string: Type mismatch
                jr      z, fbi_raise
                push    hl
                ld      de, FAC
                ld      a, (de)
                ld      b, a                ; B = sign / exponent (excess 64)
                and     $7F
                ld      hl, 0
                sub     $41                 ; the integer digits - 1; CF: below 1
                jr      c, fbi_sign
                cp      4
                jr      nc, fbi_ovf         ; 5 digits or more: Overflow (an unmeasured edge -- an integer constant
                                            ; or variable comes as VALTYP 2, unbounded by this)
                inc     a
                ld      c, a                ; C = the integer digits, 1..4
fbi_lp:         inc     de                  ; DE -> the next two digits
                ld      a, (de)
                rrca
                rrca
                rrca
                rrca
                call    fbi_add             ; the high digit
                dec     c
                jr      z, fbi_sign
                ld      a, (de)
                call    fbi_add             ; the low digit
                dec     c
                jr      nz, fbi_lp
fbi_sign:
                bit     7, b
                jr      z, fbi_pos
                xor     a
                sub     l
                ld      l, a
                sbc     a, a
                sub     h
                ld      h, a                ; HL = -HL
fbi_pos:
                ex      de, hl              ; DE = the value
                pop     hl
                ret
fbi_ovf:
                ld      a, 6                ; Overflow
                jr      fbi_raise           ; (hkd_raise's jp, below)
                ds      $75A5 - $, $00
                jp      k_75A5          ; $75A5

; fcb_mark_written -- what a WRITE does to the FCB on the CF-3300 (D-WRBLKSEEK
; (b), read as data): +20..21 := the date 0821h and +22..23 := time 0 (Joost
; 2026-10-01, "Stamp as 3300"; BDOSX/BDOSX3/BDOSX6 read 0821h after a write to a
; file dated 0), and +24's 40h cleared (40h after FMAKE/FOPEN, 00h after a
; write: --wseek's dump, BDOSX8). in: HL = the FCB; out HL = +24; trashes BC, DE
fcb_mark_written:
                push    hl
                call    date_fat_word       ; DE = the DOS date (D-DOSDATE)
                pop     hl
                ld      bc, 20
                add     hl, bc
                ld      (hl), e
                inc     hl
                ld      (hl), d             ; +20..21 date
                inc     hl
                xor     a                   ; D-DISKREREAD (2026-11-26): A = 0, 1 B -- A / flags
                ld      (hl), a             ; out were date_fat_word's / `add`'s; no caller
                inc     hl                  ; (7632, 7778, 9108, runtime.asm 792) reads them
                ld      (hl), a             ; +22..23 time
                inc     hl
                res     6, (hl)             ; +24
                ret

; fmake_fcb_fill -- FMAKE's FCB fields as the CF-3300 fills them (D-WRBLKSEEK
; (b), read as data after FMAKE): +20..21 the date 0821h (Joost 2026-10-01,
; "Stamp as 3300"), +24 40h, +25 the entry's index in the root directory. Time
; +22..23 stays 0. in: HL = the FCB, FWR_DIRSEC/FWR_DIROFF from fat_dir_create.
; 💰 D-DSKFMT carve 21 (2026-11-10): the date is fcb_mark_written's, which also writes
; +22..23 := 0 -- what they hold already (its one caller, bdos_create_body, clears
; +16..31 first) -- and returns HL = +24.
fmake_fcb_fill:
                call    fcb_mark_written    ; +20..21 the DOS date, +22..23 0; HL = +24
                ld      (hl), $40           ; +24
                inc     hl
                push    hl
                ld      de, (FWR_DIRSEC)
                ld      hl, (FWR_DIROFF)
                call    dir_index
                pop     hl
                ld      (hl), a             ; +25
                ret

; fcb_dirloc -- FOPEN's FCB +25 := the found entry's index (D-WRBLKSEEK (b);
; stock 2Ch for BIG.BIN, ours left 0). Register-only: FWR_DIRSEC/DIROFF are
; BDOS_DIRSEC/DIROFF, an open-for-write file's, and must survive an FOPEN.
;   in: HL = the entry fat_find matched (in SECTOR_BUF), FAT_DIRSEC, IX = the
;   FCB; out: HL kept; trashes A, BC, DE
fcb_dirloc:
                push    hl
                ld      de, FAT_MBUF        ; D-WPFILE (a) S1: fat_find's directory buffer
                or      a
                sbc     hl, de              ; HL = the entry's byte offset
                ld      de, (FAT_DIRSEC)
                call    dir_index
                ld      (ix+25), a
                pop     hl
                ret

; dir_index -- A := a root-directory entry's index: (sector - first root
; sector) x 16 + offset / 32. in: DE = its sector, HL = its byte offset (< 512).
dir_index:
                add     hl, hl
                add     hl, hl
                add     hl, hl              ; H = offset / 32
                ex      de, hl              ; HL = the sector, D = offset / 32
                ld      bc, (FAT_FIRSTROOT)
                or      a
                sbc     hl, bc              ; L = the sector's index in the root
                ld      a, l
                add     a, a
                add     a, a
                add     a, a
                add     a, a
                add     a, d
                ret

; fcb_clear_tail -- FMAKE's FCB +14..31 := 0 (D-WRBLKSEEK; +14 / +15 since D-FMAKERS). WRBLK now positions
; from +28/+30 (wrblk_seek); a program that REUSES an FCB for a new file would
; otherwise walk the OLD file's clusters. Stock after FMAKE: +26..31 are 0.
;   in: HL = the FCB; out: HL kept; trashes A, B, DE
fcb_clear_tail:
                push    hl
                ld      de, 14              ; D-FMAKERS (2026-12-02): from +14 -- the record size too: both
                add     hl, de              ; references write +14 .. +31 (FILES.md R-BF-MAKE2), 0 B
                ld      b, 18
fct_lp:
                ld      (hl), 0
                inc     hl
                djnz    fct_lp
                pop     hl
                ret

; wrblk_seek -- WRBLK's first positioning in a call, by CLUSTERS (D-WRBLKSEEK).
; The file has a first cluster (the caller checked). Target cluster index ci =
; sector / spc; the walk starts from FCB +28/+30 when that is at or before ci
; (else from FAT_FIRSTCLUS) and reads only FAT sectors. If the chain ends
; first, the iterator stops on the last real cluster marked exhausted, and the
; returned step count lets wrblk_read_or_extend_sector grow it from there.
;   in:  BC = the target sector-in-file, IX = the FCB, fat_open done
;   out: BC = wrblk_read_or_extend_sector steps still to take (>= 1);
;        FAT_CURCLUS/FAT_CLUSSEC set for the first of them
wrblk_seek:
                ld      h, b
                ld      l, c
                ld      a, (FAT_SECPERCLUS)
                dec     a
                and     l
                ld      (WRBLK_RECSEC), a   ; the sector-in-cluster (spc is a power of two)
                call    spc_div             ; HL = ci
                push    hl                  ; [ci]
                call    ci_cache
                jr      nc, ws_in           ; a real cached cluster -> walk from it
ws_first:
                pop     hl
                push    hl                  ; HL = ci steps from the first cluster
                ld      bc, (FAT_FIRSTCLUS)
ws_in:
                ex      de, hl              ; DE = clusters to walk
                ld      h, b
                ld      l, c                ; HL = the cluster
ws_walk:
                ld      a, d
                or      e
                jr      z, ws_at
                push    hl                  ; [the cluster]
                push    de
                call    fat_next_cluster    ; HL := its link (clobbers A/BC/DE)
                pop     de
                ld      a, l                ; D-DISKREREAD (2026-11-26): one 16-bit test,
                add     a, 8                ; frl_have's -- CF iff HL >= $0FF8 (a 12-bit
                ld      a, h                ; entry: the two tests agree on every value), 2 B
                adc     a, $F0
                jr      nc, ws_ok           ; < $0FF8: a real link
                pop     hl                  ; the chain ENDS after this cluster
                ld      (FAT_CURCLUS), hl
                ld      a, (FAT_SECPERCLUS)
                ld      (FAT_CLUSSEC), a    ; exhausted: the next step extends
                dec     de                  ; steps = (DE-1) x spc + sector-in-cluster + 1
                ld      hl, 0
                ld      b, a
ws_mul:
                add     hl, de
                djnz    ws_mul
                ld      a, (WRBLK_RECSEC)
                inc     a
                ld      e, a
                ld      d, 0
                add     hl, de
                jr      ws_tail
ws_ok:
                inc     sp
                inc     sp                  ; drop the saved cluster
                dec     de
                jr      ws_walk
ws_at:
                ld      (FAT_CURCLUS), hl
                ld      a, (WRBLK_RECSEC)
                ld      (FAT_CLUSSEC), a
                ld      hl, 1               ; one step: read the target sector
ws_tail:
                pop     de                  ; drop [ci]
                ld      b, h
                ld      c, l
                ret

; wrblk_fcb_keep -- after a WRBLK, the FCB carries what the CF-3300's does
; (D-WRBLKSEEK, read as data after block 5): +16..19 the size, +26 the first
; cluster, +28/+30 the cluster last written and its index in the chain.
;   in:  IX = the FCB; BDOS_WRBYTES = the new size; FAT_FIRSTCLUS; and, when the
;        call positioned (WRBLK_CURVALID), FAT_CURCLUS / WRBLK_CURSEC
wrblk_fcb_keep:
                call    fcb_size_keep       ; +16..19 (D-DSKFMT carve 12: runtime.asm)
                call    set_first
                push    ix
                pop     hl
                call    fcb_mark_written    ; +20..23 date/time, +24's 40h cleared
                ld      a, (WRBLK_CURVALID)
                or      a
                ret     z                   ; nothing positioned this call
wfk_cache:                                  ; (D-RNDFCB (c) enters here: rdrnd_ex)
                ld      hl, (FAT_CURCLUS)
                call    set_c28
                ld      hl, (WRBLK_CURSEC)
                call    spc_div
set_c30:
                ld      (ix+30), l
                ld      (ix+31), h
                ret
set_c28:
                ld      (ix+28), l
                ld      (ix+29), h
                ret

; spc_div -- HL = a sector's index in the file -> HL = its cluster's index in the
; chain (FAT_SECPERCLUS is a power of two). Out A = 0, Cy = 1. It stood three times,
; inline, in wrblk_seek, k47b2_seek and wfk_cache (D-DSKFMT's carve, 2026-11-10).
spc_div:
                ld      a, (FAT_SECPERCLUS)
spd_lp:
                srl     a
                ret     c
                call    hl_shr1
                jr      spd_lp

; ci_cache -- HL = ci, a cluster index; IX = the FCB, whose +28..29 hold the last
; cluster accessed and +30..31 its index. Out Cy = 0: walk HL = ci - that index steps
; from BC = that cluster; Cy = 1: walk from the first cluster (the cache is past ci,
; or holds no real cluster). DE = the cached index; A clobbered. It stood twice,
; inline, in wrblk_seek and k47b2_seek (D-DSKFMT's carve, 2026-11-10).
ci_cache:
                ld      e, (ix+30)
                ld      d, (ix+31)
                or      a
                sbc     hl, de              ; HL = ci - the cached index
                ld      c, (ix+28)
                ld      b, (ix+29)          ; BC = the cached cluster
                ret     c                   ; past ci
                ld      a, b
                or      a
                ret     nz                  ; Cy = 0: a real cluster
                ld      a, c
                cp      2                   ; Cy = 1: 0 or 1, no cluster
                ret

; k47b2_seek -- RDBLK's positioning (D-RDBLKSEEK), from k47b2_body's steps 6+7;
; its header there says what and why. Lives here because k47b2_body's region
; had ~10 B of slack before the $75A5 pin.
;   in:  IX = the FCB, RDBLK_RECSIZE resolved
;   out: Cy = 1 nothing to deliver (unreadable disk, or RR x RS past the end);
;        Cy = 0 positioned -- BDOS_BYTESLEFT, FAT_CURCLUS/FAT_CLUSSEC,
;        RDBLK_BUFPOS primed, FCB +28..31 := the cluster holding O and its index
; D-COPYSLOW 2.4b-2 S2 (2026-11-30): reordered at no cost -- RS and wrblk_off24 first,
; then the "never mounted" test -- so SEQREAD (srd_pos) can enter at k47b2_at with its
; own WRBLK_REC; the BUFPOS prime / k47b2_mid read is RDBLK's and INPUT#'s alone, so
; k47b2_at returns after the +30 store. `call seq_dirty` is gone: SEQREAD no longer
; reads BDOS_SEQREC, and seq_dirty only ever wrote it for a read-open file.
k47b2_seek:
                ld      hl, (RDBLK_RECSIZE)
                ld      (WRBLK_RS), hl
                call    wrblk_off24         ; WRBLK_REC = O, the 24-bit start BYTE offset
                call    k47b2_at
                ret     c                   ; unreadable, or past the end
                ; prime the byte source at O: a whole-sector start refills on the
                ; first byte; otherwise read the sector now and start inside it
                ld      hl, (WRBLK_REC)     ; D-DISKREREAD (2026-11-26): a word load, 3 B
                ld      a, h
                and     1
                ld      h, a                ; HL = O & 511
                or      l
                jr      nz, k47b2_mid
                ld      hl, 512             ; force a sector refill on the first byte
                jr      k47b2_pos           ; Cy = 0 (from the `or h` above; 💰 FB-ROOM (2026-12-03), 2 B)
k47b2_mid:
                push    hl
                call    fat_read_file_sector
                pop     hl
                ret     c
k47b2_pos:
                ld      (RDBLK_BUFPOS), hl
                ret                         ; Cy = 0 (fat_read_file_sector's)
; k47b2_at -- in WRBLK_REC = O; out as k47b2_seek, less the BUFPOS prime: Cy = 1
; unreadable or O > size; Cy = 0 with BDOS_BYTESLEFT, FAT_CURCLUS / FAT_CLUSSEC and
; +28..31 set.
k47b2_at:
                call    mnt_if              ; D-COPYSLOW step 3 S2: "never mounted", or A's image invalidated
                ret     c                   ; unreadable disk -> EOF, nothing delivered
                ; BDOS_BYTESLEFT := size (FCB+16..19) - O; past the end -> EOF
                ld      a, (ix+16)
                ld      hl, WRBLK_REC
                sub     (hl)
                ld      (BDOS_BYTESLEFT), a
                ld      a, (ix+17)
                inc     hl
                sbc     a, (hl)
                ld      (BDOS_BYTESLEFT + 1), a
                ld      a, (ix+18)
                inc     hl
                sbc     a, (hl)
                ld      (BDOS_BYTESLEFT + 2), a
                ld      a, (ix+19)
                sbc     a, 0
                ld      (BDOS_BYTESLEFT + 3), a
                ret     c                   ; O > size: nothing to deliver
                ; HL := O >> 9 (the sector index in the file; O is 24-bit)
                ld      hl, (WRBLK_REC + 1) ; D-DISKREREAD (2026-11-26): one word load, 5 B
                call    hl_shr1
                ; FAT_CLUSSEC := sector-in-cluster, HL := ci (spc is a power of two)
                ld      a, (FAT_SECPERCLUS)
                dec     a
                and     l
                ld      (FAT_CLUSSEC), a
                call    spc_div             ; HL = ci
                ld      (RDBLK_CNT), hl     ; ci, parked: step 8 reloads RDBLK_CNT per
                                            ; record, so it is free until then (no new RAM)
                call    ci_cache            ; the FCB's running cluster, at or before ci?
                jr      nc, k47b2_walk_in   ; a real cached cluster -> walk from it
k47b2_from_first:
                ld      hl, (RDBLK_CNT)      ; walk ci steps from the first cluster
                ld      c, (ix+26)
                ld      b, (ix+27)
k47b2_walk_in:
                ex      de, hl              ; DE = steps to walk
                ld      h, b
                ld      l, c                ; HL = the cluster
k47b2_walk:
                ld      a, d
                or      e
                jr      z, k47b2_walked
                push    de
                call    fat_next_cluster    ; HL := the next link (clobbers A/BC/DE)
                pop     de
                dec     de
                jr      k47b2_walk
k47b2_walked:
                call    set_c28
                ld      (FAT_CURCLUS), hl
                ld      hl, (RDBLK_CNT)
                jp      set_c30
; --- S10.D: two of the RANDOM record engine's helpers (disk/kernel-chanrand.asm hk_dget),
; in the free region before the $77B8 veneer.

; rnd_cmp -- CF = A:HL (24 bits) < the row's size (+16..19, 32 bits). IX = the
; row; A and HL are kept, DE is not.
rnd_cmp:
                push    hl
                ld      e, (ix+16)
                ld      d, (ix+17)
                or      a
                sbc     hl, de
                ld      l, a
                ld      h, 0
                ld      e, (ix+18)
                ld      d, (ix+19)
                sbc     hl, de
                pop     hl
                ret

; 🔴 D-GETEJECT (fat_rand_get's tail): frnd_locate's carry is BOTH "past the
; chain" and a chain-walk READ that failed. A failed DSKIO leaves its code in
; DISKOP_ERR and every successful one clears it, so a pending code is the failure.
frg_eofchk:
                ld      a, (DISKOP_ERR)
                or      a
                scf
                ret     nz                  ; a read failure
                jp      fill_rec            ; a clean end: the record is spaces, CF = 0
                                            ; (all FCH_RECMAX of it: hk_frnd's own
                                            ; fill. It was FAT_DBUF's whole 512 until
                                            ; D-FLDDESC -- at block+9 a 512 B fill
                                            ; would run into the next block)
; srd_pos -- D-BDOSFCB B2 (2026-11-10), SEQREAD's first act (wrseq_rd, IX = the FCB).
; The CF-3300 reads the record the FCB names, EX * 128 + CR: after RDRND RR 6 (CR 6)
; it reads record 6 and leaves CR 7 (scratchpad/bdosfcb_run4.out, row 23). Ours read
; on from its own iterator. BDOS_SEQREC is where that iterator stands ($FFFF after a
; random call: seq_dirty); a different record is re-positioned by rrnd_position's
; path, for every record (D-RRND256: it stopped at 255). Also seeds BDOS_DTA, as
; wrseq_rd did inline.
; 🔨 D-COPYSLOW 2.4b-2 S2 (2026-11-30): PER CALL, FROM THE FCB, AS RDBLK. BDOS_SEQREC and
; srd_same are gone from here, and so is the re-position through rrnd_pos_hl (a mount, a
; find, and a read of EVERY data sector from the file's start). Now: O = R x 128; O at or
; past the size is end of file with nothing changed (Cy = 1 -- the old "BYTESLEFT = 0"
; EOF also left the FCB alone, and k47b2_at would write +28 / +30); otherwise k47b2_at
; positions (BYTESLEFT, FAT_CURCLUS / CLUSSEC, +28 / +30 -- a walk from the FCB's own
; running cluster, FAT sectors only), RECIDX := R & 3, and srd_load fetches the sector
; unless DBUF_TAG names it. Out: Cy = 1 nothing to deliver; Cy = 0 ready for bsr_have.
srd_pos:
                call    dta_from_dos
                call    fcb_rec             ; HL = R
                ld      a, h
                srl     a                   ; A = R >> 9, O's top byte
                call    hl_x128             ; HL = O & $FFFF (A kept)
                call    rnd_cmp             ; Cy = O < the size
                ccf
                ret     c                   ; O >= size: end of file, the FCB untouched
                ld      (WRBLK_REC), hl
                ld      (WRBLK_REC + 2), a  ; WRBLK_REC = O
                call    k47b2_at
                ret     c                   ; unreadable disk
                ld      a, (ix+32)
                and     RECPERSEC - 1       ; R & 3 = CR & 3
                ld      (BDOS_RECIDX), a
                jp      srd_load            ; (disk/pageenv.asm, for room)
; (moved here from kernel.asm by the D-DSKFMT defrag)
; mulacc_cmp -- WRBLK_MULACC vs FAT_FILESIZE, 32-bit unsigned, MSB first: Z = equal,
; Cy = MULACC below. Shared by wrblk_zero_path and wrblk_size_max (the chain stood
; twice, 28 B each -- D-WRZER's carve, 2026-11-09). Clobbers A, HL, DE, B -- D-DISKREREAD
; (2026-11-26): a 4-pass loop, 10 B (16-bit `dec` and `djnz` keep the last `cp`'s flags);
; both callers load DE / BC before they use them (to_wrbytes, wrblk_shrink's).
mulacc_cmp:
                ld      de, WRBLK_MULACC + 3
                ld      hl, FAT_FILESIZE + 3
                ld      b, 4
mc_lp:
                ld      a, (de)
                cp      (hl)
                ret     nz
                dec     de
                dec     hl
                djnz    mc_lp
                ret
; hl_cmp_eoc -- D-DISKROMHOST step 2b: the run it replaces stood at 4 sites (kernel.asm). MOVED here, into the pad
; in front of the $77B8 pin, by step 4 (c) (2026-11-25): hrunc_h needed its 7 bytes in the $75A5 region.
hl_cmp_eoc:
                ld      de, $0FF8
hl_cmp_de:                                  ; (zb_host_cmp's tail too)
                or      a
                sbc     hl, de
                ret
; (moved here from the $607B..$75A5 region by D-DISKCARVE, 2026-12-02 -- D-WPFILE (a) S4's room; this pad is entered by nothing: scratchpad/AE_dc_padwatch.out)
; p1_patch -- install_p1blit's tail: P1_BLIT's flip operand := our page-1 bits XOR the RAM's
p1_patch:
                call    ram_p1bits
                ld      hl, HOOK_SLOT
                xor     (hl)
                and     $0C
                ld      (P1_BLIT + (pb_flip - p1_blit_tmpl) + 1), a
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $75A5 pad's region), for the room in front of $75A5.
; img_inval -- D-COPYSLOW step 3 S2: the image may not be this disk's FAT any more -- IMG_ST := 0, so the next
; fat_mount loads in full and mnt_if (WRBLK / RDBLK) mounts again. IMG_ST ONLY, not FAT_SECPERCLUS: Disk BASIC's
; output channel (hk_chout / hk_chclose -> dout_write) mounts once at OPEN and uses the geometry cells at every
; later PRINT# / CLOSE without a test -- a 0 there would make clus_sec's `djnz` run 256 times and write a wrong
; sector. Called at every swap prompt (dsl_prompt, dsel_bdos's DOS arm), by FORMAT (dskfmt_body), WRABS
; (wrabs_body), DSKO$ (hk_dsk) and a write through the $4010 entry (dskio_ext). (bdos_dskio's failed transfer
; and mnt_keep's full mount clear bit 0 inline, keeping a dirty image.)
; 🔨 D-COPYSLOW step 3 S3 (2026-12-01): A DIRTY IMAGE IS WRITTEN BACK FIRST (img_flush), while the disk it belongs
; to is still in the drive -- before a swap prompt prints, before FORMAT / WRABS / DSKO$ / an outside write
; touch the disk -- and then dropped WHATEVER the write-back answered: the image is not the next disk's FAT. A
; failed write-back leaves its code pending (DISKOP_ERR; DISKVE's Retry / Ignore / Abort under MSX-DOS) and the
; FAT on disk as it was; nothing here returns it (no caller has an error path at these points).
;   out: A = 0, Cy = 0. Keeps BC, DE, HL, IX.
img_inval:
                push    hl
                push    de
                push    bc
                push    ix
                call    img_flush
                pop     ix
                pop     bc
                pop     de
                pop     hl
                xor     a
                ld      (IMG_ST), a
                ret
                ds      $77B8 - $, $00
                jp      k_77B8          ; $77B8
; --- S10.D: the RANDOM record engine's chain walk, in the free region between the
; $77B8 and $782B veneers (no canonical entry inside). IX = the channel's row.

; frnd_locate -- GP_PHYS := the absolute sector of file sector GP_SEC, walking the
; chain from the row's first cluster -- and, if GP_FLAGS is 1 (PUT), extending it.
; CF = 1: past the end (GET) or disk full / I/O (the code pending).
; 🔴 FIXED ON THE WAY: the sub-ROM's copy divided GP_SEC by sectors-per-cluster
; on its LOW BYTE ONLY (`ld a,l / cp c`), so a record at or past 128 KB into the
; file (GP_SEC >= 256 on 512 B sectors -- record 513 at LEN=256) walked to the
; WRONG cluster. A 16-bit subtract now, and no bigger.
frnd_locate:
                ld      hl, (GP_SEC)
                ld      a, (FAT_SECPERCLUS)
                ld      c, a
                ld      b, 0
                ld      de, -1              ; DE = the cluster's index in the chain
frl_div:
                inc     de
                or      a
                sbc     hl, bc
                jr      nc, frl_div
                add     hl, bc              ; HL = the sector within that cluster
                ld      a, l
                ld      (GP_SECINCL), a
                ld      (GP_CLIDX), de
                call    frl_cache           ; D-PUTWALK: Z = start from the row's last
                jr      z, frl_have         ; cluster (HL), GP_CLIDX the steps left
                ld      l, (ix+DOUT_FIRST)
                ld      h, (ix+DOUT_FIRST+1)
                ld      a, h
                or      l
                jr      nz, frl_have
                call    frl_alloc           ; an empty file: its first cluster
                ret     c
                call    set_hl_first
frl_have:
                ld      (GP_CLUS), hl
                ld      hl, (GP_CLIDX)
                ld      a, h
                or      l
                jp      z, frl_done
                dec     hl
                ld      (GP_CLIDX), hl      ; one step fewer to walk
                ld      hl, (GP_CLUS)
                call    fat_next_cluster    ; HL = the next cluster (D-COPYSLOW step 3 S1: from
                                            ; the image, no read to fail -- frnd_next is gone)
                ld      a, l
                add     a, 8
                ld      a, h
                adc     a, $F0              ; CF iff HL >= $0FF8: the end of the chain
                jr      nc, frl_have        ; a real cluster
                ; 🐌 D-RECSLOW (2026-11-05): the chain ends -- extend it by GP_CLIDX + 1
                ; clusters. It was a read + two writes per mark and per link, ~6 commands a
                ; cluster: `PUT #1,32767` at LEN=1 issued 451 FDC commands where the
                ; CF-3300 issues none before CLOSE (scratchpad/recslow_fdc.out). 🔨 D-COPYSLOW
                ; step 3 S3 (2026-12-01): every mark and link dirties the RAM image only, and
                ; the FAT goes out at the channel's CLOSE (img_flush) -- D-RECSLOW's held
                ; sector and its per-call flush are gone. No chain read after the first new
                ; cluster: a fresh cluster's successor is the end of the chain.
                ld      a, (GP_FLAGS)
                or      a
                scf
                ret     z                   ; GET: past the end
                jp      frl_ext             ; PUT: disk/kernel.asm's $4E20 fill
; (frl_walked -- a `jp frl_done` veneer -- retired by D-DSKFMT carve 32: its callers jump there)
; cr_dir -- D-WRBLKDIR (2026-11-08): close_read's write of a written file's entry --
; its size and first cluster, from the FCB, as the per-call update in wrblk_body did.
; The CF-3300 writes the entry at FCLOSE only. Reached only for a file the
; SEQUENTIAL writer did not write (bdos_close sends that one to its own path): WRBLK
; keeps +16 / +26 current (wrblk_fcb_keep), WRRND +16 (wrrnd_extend), FOPEN / FMAKE
; +26. in DE = the FCB; out CF = an I/O error, else HL = the FCB + 25. For room.
cr_dir:
                push    de
                pop     ix                  ; IX = the FCB (wrblk_fcbstate's contract)
                call    wrblk_fcbstate      ; FAT_FIRSTCLUS / FAT_FILESIZE / the entry
                ret     c
                call    cr_copy1            ; -> BDOS_WRFIRST / BDOS_WRBYTES, then
                ret     c                   ; fat_dir_update
                push    ix
                pop     hl
                ld      de, 25
                add     hl, de              ; HL = the FCB + 25
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $53A7 pad's region), for the room in front of $75A5.
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
bb_version:
                ld      hl, $0022           ; MSX-DOS 1 answers version 2.2
                ld      b, h
                ld      a, l
                ret
                ds      $782B - $, $00
; --- contract bodies (stubs; filled in milestone 4; added as each veneer lands) ---
k_402D:                                     ; 2026-12-03: these four share k_782B's `ret` too (10 B)
k_41FD:
k_4558:
k_46C8:
; k_47B2 — M31: faithful Random Block Read (tier2-m31-rdblk-randrecord-spec.md
; §3); was M21b's "stream-from-0" simplification (ignored FCB+33..35, always
; read to EOF). The kernel's $27 RDBLK handler ($D887, ret=$C51D) CALLs $47B2
; for BOTH the boot-time COMMAND.COM self-load (DE=$DC5B) and the runtime
; typed-command TPA load (DE=$DA40) AND every running program's user-level $27
; (arbitrary RR/RS/HL, e.g. BDOSX) — one unified body serves all three by
; *contract*, never by caller identity (§2): position to the FCB's
; random-record field (FCB+33..35), transfer up to HL records of the FCB's
; record size (FCB+14..15, 0 -> 128 default), zero-pad a final partial record,
; and report the true delivered count. The boot callers pass RR=0/RS=1/huge-HL
; (§1-Q2), which is just this same contract instantiated at those values (§3.2
; "boot instantiation check") — no branching on caller shape.
;   in:  DE = FCB pointer (kernel work buffer); HL = requested record count
;   out: A = $00 all HL requested records delivered / $01 EOF-first (§1-Q3)
;        HL = BC = records actually delivered
;        FCB+33..35 (RR) := entry-RR + HL (write-back; unchanged when HL=0,
;        i.e. positioned at/past EOF already)
;        IY = the entry DE (kernel work pointer, §5.4/§8.50); IX = the drive-A
;        DPB (§8.50's original boot contract, extended unconditionally, §2).
;        $F306 cleared (Tier-2 dispatcher-flag rule, M20).
; Reuses the byte-granular rdblk_getbyte/fat_open engine (disk/driver.asm) —
; the same machinery bdos_rdblk uses — but with k_47B2's OWN record loop, so
; bdos_rdblk/rdb_recloop_body (the pre-kernel boot MSXDOS.SYS-load path, never
; reached once a program is running, §1-Q1) stay byte-identical.
; CLEAN-ROOM: our own file layer streaming into the caller's own DTA; COMMAND.COM
; is data we copy, never disassembled. Contract from the public map.grauw.nl
; _RDBLK doc + black-box behavioural characterisation (§1).
; 3b-relocation (M24/M28/M29 idiom): the faithful body outgrew the $47B2..
; $4919 span, so this veneer diverts to k47b2_body in the free kernel tail
; (below k_47B2 in this file); every k_* canonical address stays net-zero.
; (k_47B2 is fat.asm's `jp` at $47B2 itself since 2026-12-03)
; (the canonical entries with no body yet share ONE `ret` -- they stood as fifteen;
; D-DSKFMT defrag, 2026-11-09)
k_4919:
k_4935:
k_498C:
k_49B4:
k_4A39:
k_4B59:
k_4BE5:
k_4C25:
k_4E4B:
k_4EDE:
k_5FE5:
k_607B:
k_75A5:
k_77B8:
k_782B:         ret

; p1_blit_tmpl — clean-room blit routine (§8.35), LDIR'd to P1_BLIT ($E77A) by
; build_resident.  Called from dskio (page-1 ROM) via `call P1_BLIT` when the
; DSKIO transfer destination is in page 1 ($4000-$7FFF): the FDC read was
; redirected to SECTOR_BUF; this copies SECTOR_BUF to the original page-1 target
; by briefly switching page-1 sub-slot from disk ROM (3-1) to RAM (3-0).
;
; Runs from page-3 RAM (always-mapped), so the page-1 sub-slot flip is safe.
; The call return address (a page-1 ROM address) is still on the stack while
; page 1 = RAM; sub-slot 1 is restored BEFORE `ret`, so the RET lands in the ROM.
;
; $FFFF secondary register: write = direct sub-slot IDs (bits [3:2] = page-1
; sub-slot); read = complement of the written value (MSX2 TH §2.4).  We CPL
; after reading to recover the "write" form, mask bits 3:2 to 00 (sub-slot 0 =
; RAM), then write; on return CPL to restore original sub-slot 1.
;
; Source: MSX2 TH §2.4 (expanded-slot secondary register semantics); sub-slot
; layout confirmed by black-box differential (set_ramad / page0_ram_in, same
; host).  Clean-room: never reads the stock $EF95 or any proprietary driver.
; Lives in the free tail (LDIR-relocated; moved here from the cramped pre-$41FD
; region so the wa_seg M5.6 additions fit, §8.58). wa_seg_*_tmpl follows it
; immediately so build_resident copies BOTH with one LDIR (RAM-contiguous).
;   in:  HL = source, DE = page-1 destination, BC = the length (D-P1RDBLK:
;        the caller loads them -- dskio's 512-byte sector, RDBLK's single bytes)
;   out: the bytes copied with page 1 = RAM; page-1 sub-slot restored; DE / HL
;        past the copy (LDIR)
; 🔴 D-TPAPTAIL (b), 2026-10-23: THE WINDOW IS ATOMIC NOW. The flip writes $FFFF and
; not the SLTTBL[3] mirror, so an interrupt landing mid-copy whose hooks switch slots
; (BASIC's PLAY / trap hooks call the sub ROM in slot 3-2; the BIOS restores page 1
; from the mirror) would put the disk ROM back under the LDIR and lose the rest of
; the copy. DI around the window, and the caller's interrupt state back after.
;   (A and the flags are not kept; they never were.)
; 🔴 D-IFFREAD2 (2026-11-14): ASKED TWICE, as fdc_di_save (D-IFFREAD). On an NMOS Z80
; (and openMSX) an interrupt ACCEPTED during `ld a,i` reads P/V 0 though interrupts were
; on; only a false 0 is possible, and by the second read the handler has returned with
; EI -- so PE from either read is the truth. One read here would leave the caller masked.
; ONE push carries both: `di`, `ld a,(nn)` and `cpl` leave P/V alone, so the pushed F
; is still the IFF read's. That pays for the second read -- the installed copy has
; 27 B ($EFFE..$F018, FLD_END at $F019), and this is 27.
p1_blit_tmpl:
                ld      a, i                ; P/V = IFF2: were interrupts on?
                jp      pe, P1_BLIT + (pb_iff - p1_blit_tmpl) ; the RAM copy (absolute)
                ld      a, i                ; a false 0 is possible: ask again
pb_iff:         di
                ld      a, ($FFFF)          ; A = inverted sub-slot state (MSX2 TH)
                cpl                         ; A = actual sub-slot write value (P/V kept)
                push    af                  ; A = the sub-slot state, F's P/V = IFF2
pb_flip:        xor     0                   ; page-1 bits: OUR subslot -> the RAM's (install_p1blit
                                            ; patches ours XOR the RAM's; D-DISKMSX2HOST: was
                                            ; `and $F3`, "the RAM is subslot 0" -- the sub ROM on MSX2)
                ld      ($FFFF), a          ; page 1 now maps to RAM
                ldir
                pop     af                  ; A = original sub-slot write value
                ld      ($FFFF), a          ; page 1 back to the disk ROM
                ret     po                  ; they were off: leave them off
                ei
                ret
p1_blit_end:

; wa_seg_*_tmpl — clean-room bodies for the $F368/$F36B work-area segment-switch
; hooks (§8.58), LDIR'd to WA_SEG by build_resident and wired into the $F368 table
; by build_wa_table. The relocated kernel CALLs $F368 to map the disk ROM into
; page 1 (so it can run a page-1 disk-ROM routine) and $F36B to map RAM into page 1
; (so it can read its data living UNDER the page-1 ROM). On this expanded slot 3,
; subslot 1 = disk ROM, subslot 0 = RAM (machine config); the page-1 subslot is
; bits [3:2] of the slot-3 secondary register, $04 = subslot 1, $00 = subslot 0.
;
; Contract (measured stock, §8.58): register-TRANSPARENT (entry regs == exit regs);
; only persistent effect = SLTTBL[3] ($FCC8) and the live secondary register
; ($FFFF) set to $04 (rom) / $00 (ram). We read-modify-WRITE only the page-1 bits
; (mask $F3) so the other pages' subslots are preserved, source the current value
; from the SLTTBL mirror (write-form; $FFFF reads back complemented, so the mirror
; is the safe source), update the mirror then the live register, under DI. No EI:
; faithful -- the kernel calls these with interrupts already off (§8.58 trace).
; Bodies run from page-3 RAM (always mapped), so the page-1 flip never unmaps them.
; Lives in the free tail (LDIR-relocated; ROM position must not disturb canonical
; addresses -- the inline-before-$41FD placement overflowed that gap, §M5.6).
;
; Clean-room: our own standard expanded-slot switch (MSX2 TH §2.4 secondary-slot +
; SLTTBL); the stock $DF57/$DF59 bytes are never read. Straight-line + one PC-
; relative jr, so a plain LDIR relocates it verbatim.
;   in:  -            ; out: page-1 subslot of slot 3 set; all registers preserved
wa_seg_rom_tmpl:                            ; $F368 body: map disk ROM into page 1
                push    af
                push    bc                  ; B is our scratch -> preserve (transparent)
wsr_ld:         ld      a, $04              ; page-1 bits = OUR subslot (install_dos_env patches it
                jr      wa_seg_set_tmpl     ; from HOOK_SLOT; D-DISKMSX2HOST) (relocatable: PC-relative)
wa_seg_ram_tmpl:                            ; $F36B body: map RAM into page 1
                push    af
                push    bc
wsm_ld:         ld      a, $00              ; page-1 bits = the RAM's subslot (patched: ram_p1bits)
wa_seg_set_tmpl:
                di
                ld      b, a                ; B = desired page-1 subslot bits
                ld      a, (SLTTBL3)        ; current slot-3 subslot (write-form mirror)
                and     $F3                 ; clear page-1 bits, keep pages 0/2/3
                or      b                   ; merge new page-1 bits
                ld      (SLTTBL3), a         ; update RAM mirror first
                ld      ($FFFF), a          ; ...then the live secondary-slot register
                pop     bc
                pop     af
                ret
wa_seg_end_tmpl:

; f365_iord_tmpl — clean-room body for the fixed disk-work-area slot-read stub at
; $F365 (M15 OI-1/§7 pin: unbuilt/FF on ours; §7.1 causally BOUNDS the func-9 STROUT
; output blocker to completing `wa_seg` + this stub). Reads the PPI primary-slot-
; select register (port $A8) and returns; the disk-ROM work area's own per-char
; output loop CALLs this fixed address (observed black-box: reader PC = $F365 itself,
; i.e. an executed 2-instruction stub, never disassembled — see docs/tier2-m15-spec.md
; §7.2). Installed at the FIXED address $F365 (not WA_SEG-relative: the kernel calls
; it by that absolute address, like WA_JMPTAB), by install_f365 below.
; CLEAN-ROOM: IN A,(n) reading port $A8 is the documented i8255 PPI primary-slot-
; select register (MSX2 TH ch.2 / i8255 PPI datasheet, docs/allowed-sources.md class
; A) — our own encoding of a public 2-instruction sequence, not read from the ROM.
;   in: - ; out: A = primary-slot register; other registers preserved
f365_iord_tmpl:
                in      a, ($A8)
                ret
f365_iord_end:
    IF f365_iord_end - f365_iord_tmpl != 3
                db      LDIR3_NEEDS_A_3_BYTE_F365_TEMPLATE  ; k47b2_body calls ldir3 for 3 bytes
    ENDIF


; install_resident — copy the page-3-resident BLIT and the two HOOK BODIES to
; their RAM homes (D-ALIASBITE carve, 2026-09-23). Two LDIRs because the two
; blocks are no longer contiguous in RAM: they used to sit at $E77A/$E795, i.e.
; INSIDE main's `FSECTOR_BUF` ($E5C0..$E7BF), and main now RE-READS that buffer
; after a disk-ROM crossing -- which overwrote 54 B of executable code. The
; templates are still adjacent in ROM (wa_seg_rom_tmpl follows p1_blit_end), so
; only the destinations differ.
; ⚠️ Sited HERE and not inline at the call site: the pre-$41FD init region is at
; capacity, and overflowing the `ds $41FD - $` anchor assembles to an EMPTY
; object file with NO error (tools/pad_rom.py is what catches it).
install_resident:
                ; (P1_BLIT is installed on every host now -- install_p1blit, D-P1RDBLK)
                ld      hl, wa_seg_rom_tmpl
                ld      de, WA_SEG
                ld      bc, wa_seg_end_tmpl - wa_seg_rom_tmpl
                ldir
                ret

; res_print_tmpl — clean-room body for the resident $-string print routine, relocated
; to RES_PRINT ($F1C9) by install_res_print (M15 §9.2/§9.3(ii)). The kernel CALLs
; $F1C9 with DE -> a '$'-terminated string. Emits each char via conout_body (the
; proven $5454 CONOUT path func-2/conin_line_body already use) before advancing --
; the M15 root cause was that our first cut consumed the string without emitting it.
; conout_body preserves BC/DE/HL/IX/IY internally, but only across ITS OWN entry
; state; since E is overwritten with the char before the call, DE (the string
; pointer) is saved/restored around the call here. Straight-line + one PC-relative
; jr, so a plain LDIR relocates it verbatim.
; CLEAN-ROOM: derives from the published func-9 STROUT contract ('$'-terminated
; string at DE) + our own conout_body; no stock bytes (never reads $F392/$F2AC/
; $F237/$D88A-region routine bytes, docs/tier2-m15-spec.md §5/§9).
;   in:  DE -> '$'-terminated string ; out: DE past the '$', A=$24, others as Z80 CP
res_print_tmpl:
                ld      a, (de)         ; A = next string byte
                inc     de
                cp      '$'             ; $24 = MS-DOS string terminator
                ret     z               ; done -> return to the kernel
                push    de              ; save the string pointer (E about to change)
                ld      e, a            ; conout_body's ABI: char in E (M10)
                call    conout_body     ; emit via $5454 CONOUT path -> CHPUT
                pop     de              ; restore the string pointer
                jr      res_print_tmpl  ; (relocatable: PC-relative loop)
res_print_end:

; install_res_print — copies res_print_tmpl to RES_PRINT ($F1C9). Lives in the free
; tail (no budget limit) and is reached by a single 3-byte `call` from build_resident's
; cramped pre-$41FD path (init.asm), same rationale as install_f365 (§7.1/§7.2/§9.3).
install_res_print:
                ; 🔴 D-DRVINT (2026-11-08): DRVINT ($FB21 drives on interface 1, $FB22 its
                ; slot) -- the CF-3300 holds 2 / $87 from the prompt on; ours left C-BIOS's
                ; 0 / 0, so a program finding the disk ROM through them to call DSKIO /
                ; DSKCHG / GETDPB direct CALSLTed slot 0 (scratchpad/dskent_drvtbl.out).
                ; DRVCNT ($F347) and DRVTBL+0 ($F348) lie in that order already: one
                ; word. Here, in the $7F7C region, for room (init's callers set both first).
                ld      hl, (DRVCNT)        ; L = the drive count, H = DRVTBL+0 = our slot
                ld      ($FB21), hl
                ld      hl, res_print_tmpl
                ld      de, RES_PRINT
                ld      bc, res_print_end - res_print_tmpl
                ldir
                ret

; seldsk_drv_body — the $50D5 kernel SELDSK-time entry (M17; tier2-m17-spec.md).
; The relocated kernel CALLs $50D5 while processing BDOS SELDSK ($0E) to read the
; logical-drive count. Black-box contract (M17 §2.1, readwatch causal pin): read
; $F347 into A, preserve BC/DE/HL/IX/IY. Reached directly from the fixed $50D5 veneer
; (jp seldsk_drv_body) -- lives here in the free tail like conin_line_body/conout_body.
; CLEAN-ROOM: derives from the observed DATA-cell read contract (return [$F347]) +
; our own code; no stock/kernel bytes decoded (only entry/exit regs + the $F347 read).
;   in: -    ; out: A = ($F347) = drive count ; BC/DE/HL/IX/IY preserved
; (the body is in front of the $55E6 pin since D-SFIRSTVOL)

; curdrv_body — the $50C4 kernel CURDRV-time entry (M18; tier2-m18-spec.md).
; The relocated kernel CALLs $50C4 while processing BDOS CURDRV ($19) to read the
; CURRENT-drive index. Black-box contract (M18 §2.1, readwatch causal pin): read
; $F247 into A, preserve BC/DE/HL/IX/IY. Reached directly from the fixed $50C4 veneer
; (jp curdrv_body) -- lives here in the free tail like seldsk_drv_body.
; CLEAN-ROOM: derives from the observed DATA-cell read contract (return [$F247]) +
; our own code; no stock/kernel bytes decoded (only entry/exit regs + the $F247 read).
;   in: -    ; out: A = ($F247) = current drive ; BC/DE/HL/IX/IY preserved
; (the body is in front of the $55E6 pin since D-SFIRSTVOL)

