; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; RANDOM file channels and their record engine; the DOS date.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== S10.D (2026-10-15): a RANDOM channel is the same FCB row, and its record
; I/O runs HERE ==============================================================
; D-ROMSIZE step 1 / spec-diskcode-eviction.md S10.D. Until now OPEN ... AS #n,
; GET, PUT and a RANDOM CLOSE ran main's head over the sub-ROM's record engine
; (sub/randio.asm, fatprim rows 15-17) with the channel's state in MAIN's engine
; globals (FWR_FIRST / FWR_BYTES / FWR_DIRSEC / FWR_DIROFF), saved per channel by
; the sub-ROM's t_fch_save. S10.B's lesson holds here too: the record path can
; only move if the state is disk-side FROM OPEN. So a RANDOM channel's row is the
; S10.B FCB row -- name +1..11 (hkk_open_check), size +16..19 (LOF), DOUT_FIRST,
; DOUT_DIRSEC / DOUT_DIROFF (CLOSE's stamp), DOUT_BLK -- filled by hk_frnd and
; kept by hk_dget's engine through IX.
; ⚠️ WHAT DID NOT MOVE WITH S10.D: THE RECORD. FIELD, LSET / RSET, fld_lookup and
; GET / PUT all worked on the LIVE channel's record in FSECTOR_BUF (= this ROM's
; FAT_DBUF, the merged buffer pair), saved to the block's +9 when another channel
; went live by the sub-ROM's t_fch_save / t_fch_load.
; 🏗️ D-FLDDESC (2026-10-17): NOW IT HAS. The record LIVES at the channel's block
; +9 (FCH_HDRSZ), as on the CF-3300 -- where FIELD points each variable's own
; descriptor at block+9+offset (scratchpad/fieldram_run.out) -- and nothing
; copies it on a channel switch. So the engine below reads and writes the
; record through the row's cached block address (rnd_rec), and FAT_MBUF is still
; the sector it overlays; FAT_DBUF is no channel's record any more, which also
; ends every directory / FAT verb's licence to clobber a RANDOM record there.
; The reference's contract at $FE80 (scratchpad/dget_run*.out, CF-3300): main has
; done the "File not OPEN" check and nothing else; the RECORD NUMBER IS PARSED
; HERE (record 0 -> 5, past EOF / -1 -> 55 are raised by the disk side). Ours
; crosses with A / C / FN_RESUME rather than its HL = PTRFIL and a stacked text
; pointer -- own-design ABI, the reference's split.

; hfr_copy -- the FCB's +16..19 := FAT_FILESIZE, the whole 32-bit size (D-PUTU32). hk_finp
; calls it, then reads one ahead before hfm_ok (D-COPYSLOW step 1a slice 4).
hfr_copy:
                push    ix
                pop     hl
                ld      de, 16
                add     hl, de
                ex      de, hl              ; DE = the FCB's size, +16
                ld      hl, FAT_FILESIZE
                jp      copy4
; set_first -- the row's DOUT_FIRST := FAT_FIRSTCLUS (HL = it on return). D-DISKREREAD
; (2026-11-26): it stood inline in hk_frnd and hk_fapp's hfa_found; 2 B.
set_first:
                ld      hl, (FAT_FIRSTCLUS)
set_hl_first:                               ; (dk_clus: HL = FWR_FIRST)
                ld      (ix+DOUT_FIRST), l
                ld      (ix+DOUT_FIRST+1), h
                ret

; toupper_cmp -- D-DISKROMHOST step 2b: the run it replaces stood at 3 sites (fat-prim-body.inc, kernel.asm)
toupper_cmp:
                call    toupper             ; names keep the typed case now, and
                ld      c,a                 ; `COPY "a.txt" TO "A.TXT"` IS a self-copy --
                ld      a,(hl)              ; byte-wise it would delete the source and
                call    toupper             ; copy from its freed chain
                cp      c
                ret
; dirrem_z -- D-DISKROMHOST step 2b: the run it replaces stood at 5 sites (fat-prim-body.inc, kernel.asm)
dirrem_z:
                ld      hl,(FAT_DIRREM)
                ld      a,h
                or      l
                ret
; hk_dget -- GET / PUT (H_DGET, $FE80). Main (basic/field.asm gp_common) has
; parsed `#n` and raised 5 / 59 / 52 / 58 / 61 itself, so the channel is OPEN
; and RANDOM.
;   in   A = 0 GET / 1 PUT, C = the channel, FN_RESUME = the cursor past `#n`
;   out  FN_RESUME = the cursor past `, recno`; CF = 1 (claimed)
;   raises (never returns): the evaluator's own (13, 6, ...), 5 record 0, 55 a
;        GET at or past EOF, a pending DSKIO / disk-full code (disk_error)
; ⚠️ THE CHANNEL IS MADE LIVE AFTER THE EVALUATOR, NOT BEFORE: the record is an
; EXPRESSION, and `GET #1,LOF(2)` or a FIELDed variable of another channel in it
; makes THAT channel live (LOF sets FCH_ACTIVE for H_CHIN's op 6 since S10.E; it
; ran fch_select before). Main used to parse first and select second for
; the same reason; the order survives the move. (D-FLDDESC, 2026-10-17: a FIELDed
; variable no longer selects anything when read -- its descriptor points into
; its own block -- so `GET #1,LOF(2)` is the case left, and the order still
; matters for it.)
hk_dget:
                ei                          ; D-HOOKDI: the hook arrives DI
                ld      b, a
                push    bc                  ; [B = GET / PUT, C = the channel]
                ld      hl, (FN_RESUME)
                call    hkp_sp              ; A = the first non-blank
                jr      hdg_cmp             ; over the pinned $5C11 below
; (wroe_step -- D-COPYSLOW A' (2026-11-27): "the cluster this operation allocated LAST is our end of chain"
; (FAT_CURCLUS + 1 = FAT_ALLOCHINT), said without reading the FAT -- is GONE, D-COPYSLOW step 3 S1 (2026-12-01):
; fat_advance reads that entry from the RAM image, so A' saves nothing; wrblk_read_or_extend_sector calls
; fat_advance again.)
; fcb_ix / fcb_drv -- 🎯 D-DOSDRVBX (2026-12-02): UNDER MSX-DOS AN FCB FUNCTION FOLLOWS THE FCB'S OWN DRIVE. At
; A> the CF-3300 answers `DIR B:MSX*.*` with "Insert diskette for drive B:" and the key, then `DIR A:..` the same
; for A:; this listed drive A every time. Measured (scratchpad/drvb_probe.py): the DOS kernel's FCB copy (DE $DA40)
; arrives with its drive byte $80 + the NAMED drive ($80 the default, $81 A:, $82 B:), and DK_FCB_DRV -- mnt_keep's
; input to dsel_bdos -- had only BASIC's parser as a writer, so under MSX-DOS it stayed 0 (the default). Each BDOS
; FCB body the disk ROM serves calls one of these at its head, before anything can mount (fcb_ix where it had
; `push de / pop ix` -- 3 B either way; fcb_drv elsewhere, +3 B): FOPEN, FCLOSE, FMAKE, FDEL, FREN, FSIZE, SFIRST,
; RDSEQ / WRSEQ, RDRND / WRRND, RDBLK / WRBLK, WRZER, and SNEXT (D-DOSDRVBX2 (1): its DE is the search FCB the DOS
; kernel kept from SFIRST, so an FCB call on the other drive in between does not move the search -- the CF-3300 asks
; for the search's drive again, scratchpad/AE_xd_snext_scr.out). Not SETRND (no disk access). There is no shared FCB-prep
; routine under the pinned entries to hold it once: each entry `jp`s straight to its own body. A drive past B: (3..)
; is stored as it is and dsel_bdos's DOS arm leaves the selection alone, as it did for SELDSK. With the BIOS in
; page 0 (BASIC; a $F37D call) nothing is written: DK_FCB_DRV stays BASIC's (its own statements set it), as before.
; GETALLOC (no FCB) takes its drive from E (D-DOSDRVBX2 (2), getalloc_body).
;   in  DE = the FCB. out (fcb_ix) IX = DE. Clobbers AF only.
fcb_ix:
                push    de
                pop     ix
fcb_drv:
                in      a, ($A8)
                and     3                   ; page 0's primary slot: 0 = the BIOS (dsel_bdos's test)
                ret     z                   ; BASIC: DK_FCB_DRV is its parser's
                ld      a, (de)
                and     $7F                 ; $80 + n from the DOS kernel -> n: 0 default, 1 A:, 2 B:
                jp      dsel_keep           ; D-DOSDRVBX2 (3) (2026-12-02): DK_FCB_DRV := it AND the drive selected
                                            ; there -- a call that does not mount asks for its drive, as the CF-3300
; --- D-CLAIM473 (2026-11-27): init_gate's DPBLIST tail, here for room (D-COMLOAD, 2026-12-02) ---------------
; ig_dpb -- DPBLIST ($F355) := the drive-A DPB: $F195 as the CF-3300 at N = 0; one byte lower only at N = 473,
; where $F1A7 (its last byte) is the claim's. The CF-3300 moves its DPB by N (scratchpad/AE_claim_dpb.out);
; ours stays put (Joost: option 1) and $F355 says where it is -- zerobas never wrote $F355 before ($C9C9).
;   in: HL = GETWRK_AREA - N.   out: HL kept; A, DE clobbered
; A claim past NMAX declines as SHIFT held does (init_gate's ig_out) -- AS THE CF-3300 ENDS UP at 474 (Joost:
; "Copy the CF-3300 exactly"): at its BASIC prompt HIMEM is the cartridge's $F380 - N, SLTWRK empty, no drive
; (scratchpad/AE_claim473_guard1.out). Its HIMEM = SLTWRK = $F1BF - N at 25 s (AE_claim473_1.out) is a
; TRANSIENT on the way there -- $0006 reads garbage then -- not the end state; first misread as one.
; CLEAN-ROOM: HIMEM, SLTWRK, $F355, DRVINF -- published cells read as RAM on the CF-3300; own code.
ig_dpb:
                push    hl
                ld      de, -(GETWRK_AREA - CLAIM_NMAX)
                add     hl, de              ; 0 iff N = NMAX
                ld      a, h
                or      l
                ld      hl, DRVA_DPB
                jr      nz, igd_put
                dec     hl
igd_put:
                ld      (DPBLIST), hl
                pop     hl
                ret
; dxe_wrap -- dskio_ext's tail: 🔨 D-PHYDIOWRAP16 (2026-12-03): a transfer whose last sector DE + B - 1 (B 0: 256) does not
; fit 16 bits is refused before any sector, A 2 (not ready), Cy, B as asked -- the reference's (docs/bios/PHYDIO.md
; R-PD-PAST, scratchpad/XDSK6_run1.out D73: 2 from $FFFF; 1 from $FFFF reads). It read $FFFF and went on at sector 0.
dxe_wrap:
                push    af
                push    hl
                ld      a, b
                dec     a
                ld      l, a
                ld      h, 0                ; HL = B - 1
                add     hl, de              ; Cy: the last sector is past $FFFF
                pop     hl
                jr      c, dxw_bad
                pop     af
                jp      dskio
dxw_bad:
                pop     af
                ld      a, 2
                scf
                ret
; dsb_key -- dsel_bdos's tail under MSX-DOS: the key (no echo), THEN CR LF -- D-SWAPCRLF (2026-12-03): the CF-3300 waits
; with the cursor after "ready" (scratchpad/AE_xd_snext_scr.out). A: fmt_pr's (no caller reads the key).
dsb_key:
                call    innoe_body
dsb_nl:                                     ; (fmt_key_nl's CR LF too, D-P1NONEXP's room)
                ld      hl, dsl_text_nl
                jp      fmt_pr
; fb_stmt_end -- a STATEMENT hook's exit on any BASIC (D-FOREIGNBASIC step 3b): HL = the text past the statement.
; SP := (SAVSTK), then NEWSTT ($4601) with page 1 := BASIC through RDPRIM (hk_fn_exit's tail, hfx_page) -- the exit
; measured on the VG-8020 and zerobas (scratchpad/AE_fb_gt2_newstt.out, D-FOREIGNBASIC step 1).
fb_stmt_end:
                ld      sp, (SAVSTK)
                ld      de, $4601           ; NEWSTT
                push    de
                ei
                jp      hfx_page
; 📍 FB-ROOM (2026-12-03): moved here from disk/driver.asm (the $436C pad's region), for the room in front of $75A5.
; 💰 D-DSKFMT carve 16: the per-sector advance, once for both directions.
; dskio_bump: FDC_DEST := HL; FDC_LSEC += 1; FDC_CNT -= 1. Both read arms MUST store the
; destination: the page-1 arm's FDC_DEST is SECTOR_BUF until this puts the real one back.
dskio_bump:
                ld      (FDC_DEST), hl
                ld      hl, (FDC_LSEC)
                inc     hl
                ld      (FDC_LSEC), hl
                ld      a, (FDC_CNT)
                dec     a
                ld      (FDC_CNT), a
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/driver.asm (the $436C pad's region), for the room in front of $75A5.
; (moved here from kernel.asm by the D-DSKFMT defrag)
; new_taken -- is DISK_FCB_NAME (the NEW name) already in the directory? fat_find,
; with FWR_DIRSEC / FWR_DIROFF (the OLD entry, which a rename then rewrites) kept.
; Out: CF clear = taken; HL clobbered (POP and LD (nn),HL touch no flag). It stood
; twice, inline, in bb_rename and hkn_a (D-DSKFMT's carve, 2026-11-10).
new_taken:
                ld      hl, (FWR_DIRSEC)
                push    hl
                ld      hl, (FWR_DIROFF)
                push    hl
                call    ff_name
                pop     hl
                ld      (FWR_DIROFF), hl
                pop     hl
                ld      (FWR_DIRSEC), hl
                ret
; 📍 D-FOREIGNBASIC step 1a (2026-12-04): moved here from the $607B..$75A5 region (kernel.asm), for the room in front of $75A5.
; div_hl_bc -- DE := HL / BC by subtraction (HL ends one BC past the remainder, Cy set);
; wrblk_shrink's. Clobbers A, BC, HL. (recperclus_div, the records-per-cluster divide in
; front of it, went with D-COPYSLOW 2.4b-2 S2 / S3: its two callers, wrseq_writeback and
; wrseq_wr_writeback's seq_k30, take CR / EX from their own FCB now.)
div_hl_bc:
                ld      de, 0
dhb_lp:
                or      a
                sbc     hl, bc
                ret     c
                inc     de
                jr      dhb_lp
                ds      $5C11 - $, $00
; 📌 k_5C11 -- D-ROBOREG (2026-11-13): a CF-3300 disk-kernel address that software CALLS.
; ROBOCOP.DSK's boot code CALSLTs $5C11 (IY $87) with A $F1, BC 0, DE $8780, HL $8680 on
; the CF-3300 as here (scratchpad/roboirq_run9.out); there it returns with no effect our
; own calls could see -- registers out the same for every input, no byte of the caller's
; buffers changed (scratchpad/k5c11_run2.out, k5c11_run3.out). Here it was 13 B into
; hk_dget: an eval of main's text pointer, a Syntax error raised with SAVSTK 0, the stack
; over the hooks and an interrupt storm. A bare `ret`, as the other bodiless canonical
; entries (k_4919 ..).
k_5C11:         ret
hdg_cmp:
                cp      ','
                jr      nz, hdg_next
                inc     hl
                ld      ix, eval
                call    calbak              ; FAC = the record (DE = it, an int)
                ld      (FN_RESUME), hl
                call    rnd_parse           ; GP_RECNO = the record, the CF-3300's rule
                jr      hdg_have
hdg_next:
                ; ✅ D-RECAUTO: NO RECORD NUMBER MEANS THE NEXT ONE -- LOC + 1. The
                ; CF-3300's disk FCB already holds it (+33 = 2 after `GET#1,2`),
                ; and so does ours since D-RECBIG (rnd_loc): the row's +33..34.
                ld      a, c
                call    dout_row            ; HL = channel C's row
                ld      de, 33
                add     hl, de
                ld      de, GP_RECNO
                call    copy4                ; GP_RECNO = LOC (32 bits) ...
                ld      hl, GP_RECNO
                ld      b, 4
hdg_inc:
                inc     (hl)                ; ... + 1
                jr      nz, hdg_have
                inc     hl
                djnz    hdg_inc
hdg_have:
                ld      hl, GP_RECNO
                ld      a, (hl)
                inc     hl
                or      (hl)
                inc     hl
                or      (hl)
                inc     hl
                or      (hl)
                ld      a, 5
                jr      z, hdg_raise        ; 🔴 D-GETREC: record 0 is Illegal function
                                            ; call, RAISED (trappable), GET and PUT
                pop     bc
                push    bc
                ld      a, c
                ld      (FCH_ACTIVE), a     ; the channel live. S10.E (2026-10-19):
                                            ; a STORE, not a call-back to main's
                                            ; fch_select -- the switch it ran
                                            ; (t_fch_load's LOF / LOC mirror) is
                                            ; gone, and FCH_ACTIVE is what this ROM
                                            ; reads. D-FLDDESC: the record does not
                                            ; move -- it is block+9
                ei                          ; the record's I/O runs unmasked on BOTH
                                            ; paths: the call-back's CALSLT returned
                                            ; DI (dout_open's note), and `, recno`'s
                                            ; evaluator call-back above still does
                call    dout_live           ; IX = its row
                call    rnd_loc             ; LOC := n - 1 now: a GET / PUT that
                scf                         ; fails leaves it there (CF-3300: PUT
                ld      b, 4                ; 1E9 is Disk full with LOC 999999999,
hdg_dec:                                    ; `PUT 5:GET 9` past EOF LOC 8)
                ld      a, (de)
                sbc     a, 0
                ld      (de), a
                inc     de
                djnz    hdg_dec
                pop     bc
                ld      a, b
                ld      (GP_FLAGS), a       ; 1 = PUT extends the chain, 0 = GET stops
                djnz    hdg_get             ; B was 0: GET
                call    fat_rand_put
                jr      hdg_fin
hdg_get:
                call    fat_rand_get
hdg_fin:
                call    nc, rnd_loc         ; done: LOC := n
                ld      ix, disk_error
                call    c, calbak           ; D-GETEJECT: the pending code RAISED (70
                                            ; with the disk out); none -> `load error`,
                                            ; which returns -- so this is a call
                scf                         ; claimed
                ret
hdg_raise:
                ld      ix, raise_error     ; A = the code; never returns
                jp      calbak


; frnd_calc -- split the record's offset into GP_SEC (the file sector) and GP_WITHIN
; (the offset in it): offset = k * reclen (frnd_off; CF = 1 past 2^24, which no
; disk holds -- PUT's Disk full, GET's Input past end), reclen =
; FCH_RECLENS[FCH_ACTIVE] (OPEN's LEN=, 1..256) into GP_RECLEN -- and arm
; D-STRADDLE's pass cursor: GP_SRC := the record, GP_LEFT := its length.
; D-FLDDESC: the record is the block's +9 (rnd_rec), not FAT_DBUF. IX = the row.
;   out: A:HL = the offset (GET's EOF bound reads it). Clobbers BC, DE.
frnd_calc:
                ld      a, (FCH_ACTIVE)
                ld      de, FCH_RECLENS
                call    rnd_tab
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                ld      (GP_RECLEN), de
                ld      (GP_LEFT), de       ; the pass cursor: all of the record...
                call    rnd_rec
                ld      (GP_SRC), hl        ; ...from its first byte (block+9)
                call    frnd_off            ; A:HL = k * reclen
                ret     c                   ; past any disk
                ld      c, a
                ld      e, l
                ld      a, h
                and     1
                ld      d, a
                ld      (GP_WITHIN), de     ; offset & 511
                ld      e, h
                ld      d, c
                srl     d
                rr      e
                ld      (GP_SEC), de        ; offset >> 9: 16 bits on any disk that holds it
                ld      a, c
                or      a                   ; CF = 0
                ret


; ===== D-DOSDATE (2026-10-01): the DOS date, kept as the CF-3300 keeps it ====
; DATE_DAYS ($F33B) is a day count since 1980-01-01 (a Tuesday): 1461 from boot
; (1984-01-01). Measured on the CF-3300 (scratchpad/sdatebad.out): SDATE stores
; 1980-01-01 .. 2099-12-31 with real month lengths and leap years (A = 0) and
; rejects anything else with A = $FF, leaving the count alone; GDATE returns it
; with the day of week; every file stamp is it (Joost 2026-10-01, "Stamp as
; 3300"). Over 1980..2099 every fourth year is a leap year, exactly.

; sdate_body -- in: HL = year, D = month, E = day; out: A = 0 stored / $FF not.
; $F306 is left as the dispatcher set it: A is the result, mirrored into L.
sdate_body:
                ld      bc, -1980
                add     hl, bc
                jr      nc, sd_bad          ; before 1980
                ld      a, h
                or      a
                jr      nz, sd_bad
                ld      a, l
                cp      120
                jr      nc, sd_bad          ; after 2099
                ld      c, a                ; C = year - 1980
                ld      a, d
                dec     a
                cp      12
                jr      nc, sd_bad          ; month not 1..12 (0 wraps to 255)
                ld      b, a                ; B = month - 1
                dec     e                   ; E = day - 1 (day 0 wraps to 255)
                call    month_len           ; A = this month's length (keeps DE)
                dec     a
                cp      e                   ; D-DISKREREAD (2026-11-26): length - 1 < day - 1, tested
                jr      c, sd_bad           ; in E (no push/pop, no D), 3 B -- past the month's last day
                ld      l, e
                ld      h, 0                ; HL = day - 1
sd_mon:
                ld      a, b
                or      a
                jr      z, sd_yr
                dec     b
                call    month_len           ; + every earlier month of this year
                ld      e, a
                ld      d, 0
                add     hl, de
                jr      sd_mon
sd_yr:                                      ; D-DISKREREAD (2026-11-26): one loop tested at the top, not a
                ld      a, c                ; guard plus a bottom test, 2 B
                or      a
                jr      z, sd_store
                dec     c                   ; + every earlier year
                ld      de, 365
                ld      a, c
                and     3
                jr      nz, sd_yadd
                inc     de                  ; 1980 + C is a leap year
sd_yadd:
                add     hl, de
                jr      sd_yr
sd_store:
                ld      (DATE_DAYS), hl
                xor     a
                ret
sd_bad:
                ld      a, $FF
                ret

; gdate_body -- _GDATE's contract (docs/tier2-gdate-spec.md §4): HL = year,
; D = month, E = day, A = day of week (0 = Sunday), BC = 0, F = $44, and $F306
; cleared so the kernel passes HL through (the M20 rule).
gdate_body:
                call    gdate_core
                ld      b, a
                call     clr_f306   ; F = $44 (Z, P/V) from the xor
                ld      a, b                ; A = day of week, flags untouched
                ld      bc, 0
                ret

; gdate_core -- DATE_DAYS as a date. No side effects outside the registers (the
; stamps call it mid-BDOS, where $F306 must stay as the dispatcher set it).
;   out: HL = year, D = month, E = day, A = day of week; trashes BC, F
gdate_core:
                ld      hl, (DATE_DAYS)
                push    hl
                inc     hl
                inc     hl                  ; days + 2: 1980-01-01 was a Tuesday
                ld      e, l
                ld      l, h
                ld      h, 0
                add     hl, hl
                add     hl, hl              ; high byte x 4 (256 = 4 mod 7)
                ld      d, 0
                add     hl, de              ; + low byte: the same remainder mod 7
                ld      de, -7
gc_mod7:
                add     hl, de
                jr      c, gc_mod7
                ld      de, 7
                add     hl, de              ; L = (days + 2) mod 7
                pop     de                  ; DE = days
                push    hl                  ; [day of week]
                ex      de, hl              ; HL = days
                ld      c, 0                ; C = year - 1980
gc_yr:
                ld      de, 365
                ld      a, c
                and     3
                jr      nz, gc_yl
                inc     de
gc_yl:                                      ; D-DISKREREAD (2026-11-26): no `or a` -- CF = 0 from `and 3`
                                            ; (`jr nz` / `inc de` keep it), 1 B
                sbc     hl, de
                jr      c, gc_yrd           ; inside this year
                inc     c
                jr      gc_yr
gc_yrd:
                add     hl, de              ; HL = the day of the year, from 0
                ld      b, 0                ; B = month - 1
gc_mon:
                call    month_len
                ld      e, a
                ld      d, 0
                or      a
                sbc     hl, de
                jr      c, gc_mond          ; inside this month
                inc     b
                jr      gc_mon
gc_mond:
                add     hl, de              ; L = the day of the month, from 0
                inc     l                   ; D-DISKREREAD (2026-11-26): through L, not A (L is
                ld      e, l                ; overwritten next), 1 B -- E = day
                ld      d, b
                inc     d                   ; D = month
                ld      l, c
                ld      h, 0
                ld      bc, 1980
                add     hl, bc              ; HL = year
                pop     bc                  ; C = day of week
                ld      a, c
                ret

; month_len -- A := the length of month B (0 = January) in year 1980 + C.
; Keeps BC, DE, HL.
month_len:
                push    hl
                ld      hl, month_days
                ld      a, l
                add     a, b
                ld      l, a
                jr      nc, ml_nc
                inc     h
ml_nc:
                ld      a, (hl)
                pop     hl
                cp      28
                ret     nz                  ; not February
                bit     0, c
                ret     nz
                bit     1, c
                ret     nz                  ; not a leap year
                inc     a                   ; 29
                ret
month_days:     db      31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31

; date_fat_word -- DE := DATE_DAYS as a FAT date word: (year - 1980) << 9 |
; month << 5 | day (1984-01-01 = 0821h, 1999-12-31 = 279Fh). Trashes AF, BC, HL.
date_fat_word:
                call    gdate_core          ; HL = year, D = month, E = day
                ; D-DISKREREAD (2026-11-26): built in place in DE, one rotate of the month serving
                ; both bytes, and year - 1980 from L alone (1980 = $07BC; year - 1980 < 120), 6 B
                ld      a, l
                sub     $BC
                add     a, a                ; (year - 1980) << 1: bits 15..9
                ld      h, a
                ld      a, d
                rrca
                rrca
                rrca                        ; bit 0 = month >> 3, bits 7..5 = month << 5
                ld      l, a
                and     1                   ; month >> 3: bit 8
                or      h
                ld      d, a
                ld      a, l
                and     $E0                 ; (month << 5) & $E0: bits 7..5
                or      e                   ; day: bits 4..0
                ld      e, a
                ret

