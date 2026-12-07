; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; RANDOM file channels (hk_dget) and the DOS date (gdate_core).
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; ===== a RANDOM channel is the same FCB row, and its record I/O runs here ========
; (spec-diskcode-eviction.md) A RANDOM channel's row is the FCB row of the output channels: name
; +1..11 (hkk_open_check), size +16..19 (LOF), DOUT_FIRST, DOUT_DIRSEC / DOUT_DIROFF (CLOSE's stamp),
; DOUT_BLK. hk_frnd fills it and hk_dget's engine keeps it through IX.
; The record lives at the channel's block +9 (FCH_HDRSZ), as on the CF-3300, where FIELD points each
; variable's descriptor at block+9+offset (scratchpad/fieldram_run.out); nothing copies it on a channel
; switch. The engine reads and writes it through the row's cached block address (rnd_rec); FAT_MBUF is
; the sector it overlays, and FAT_DBUF is no channel's record.
; The reference's contract at $FE80 (scratchpad/dget_run*.out, CF-3300): main has done the "File not OPEN"
; check and nothing else; the record number is parsed here (record 0 -> 5, past EOF / -1 -> 55 are raised
; by the disk side). Ours crosses with A / C / FN_RESUME rather than its HL = PTRFIL and a stacked text
; pointer: own-design ABI, the reference's split.

; hfr_copy -- the FCB's +16..19 := FAT_FILESIZE, the whole 32-bit size. hk_finp calls it, then reads
; one ahead before hfm_ok.
hfr_copy:
                push    ix
                pop     hl
                ld      de, 16
                add     hl, de
                ex      de, hl              ; DE = the FCB's size, +16
                ld      hl, FAT_FILESIZE
                jp      copy4
; set_first -- the row's DOUT_FIRST := FAT_FIRSTCLUS (HL = it on return). Shared by hk_frnd and hk_fapp's
; hfa_found.
set_first:
                ld      hl, (FAT_FIRSTCLUS)
set_hl_first:                               ; (dk_clus: HL = FWR_FIRST)
                ld      (ix+DOUT_FIRST), l
                ld      (ix+DOUT_FIRST+1), h
                ret

; toupper_cmp -- flags of upper(A) against upper((HL)). Names keep the typed case, and
; `COPY "a.txt" TO "A.TXT"` is a self-copy: compared byte-wise it would delete the source and copy
; from its freed chain.
toupper_cmp:
                call    toupper
                ld      c,a
                ld      a,(hl)
                call    toupper
                cp      c
                ret
; dirrem_z -- Z iff FAT_DIRREM = 0.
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
; The channel is made live after the evaluator, not before: the record is an expression, and
; `GET #1,LOF(2)` makes channel 2 live (LOF sets FCH_ACTIVE for H_CHIN's op 6).
hk_dget:
                ei                          ; the hook arrives DI
                ld      b, a
                push    bc                  ; [B = GET / PUT, C = the channel]
                ld      hl, (FN_RESUME)
                call    hkp_sp              ; A = the first non-blank
hdg_cmp:
                cp      ','
                jp      nz, hdg_next
                inc     hl
                ld      ix, eval
                call    calbak              ; FAC = the record (DE = it, an int)
                ld      (FN_RESUME), hl
                call    rnd_parse           ; GP_RECNO = the record, the CF-3300's rule
                jp      hdg_have
; fcb_ix / fcb_drv -- under MSX-DOS an FCB function follows the FCB's own drive. At A> the CF-3300 asks
; "Insert diskette for drive B:" for `DIR B:MSX*.*`, then for `DIR A:..` (scratchpad/drvb_probe.py). The DOS
; kernel's FCB copy (DE $DA40) arrives with drive byte $80 + the named drive ($80 the default, $81 A:,
; $82 B:); DK_FCB_DRV (mnt_keep's input to dsel_bdos) is otherwise written only by BASIC's parser. Each
; BDOS FCB body calls one of these at its head, before anything can mount: FOPEN, FCLOSE, FMAKE, FDEL,
; FREN, FSIZE, SFIRST, RDSEQ / WRSEQ, RDRND / WRRND, RDBLK / WRBLK, WRZER and SNEXT (its DE is the search
; FCB the DOS kernel kept from SFIRST, so an FCB call on the other drive in between does not move the
; search; the CF-3300 asks for the search's drive again, scratchpad/AE_xd_snext_scr.out). Not SETRND (no
; disk access). A drive past B: is stored as it is and dsel_bdos's DOS arm leaves the selection alone.
; With the BIOS in page 0 (BASIC; a $F37D call) nothing is written: DK_FCB_DRV stays BASIC's.
; GETALLOC (no FCB) takes its drive from E (getalloc_body).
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
                                            ; DK_FCB_DRV := it AND the drive selected there, so a call that
                                            ; does not mount asks for its drive, as the CF-3300
; dsel_keep -- fcb_drv's tail under MSX-DOS: DK_FCB_DRV := A (the FCB's drive code), then
; dsel_bdos (the swap prompt) with HL / DE / BC kept: fcb_drv's callers hold the FCB in DE. (IX: dsel_bdos's DOS
; path keeps it -- img_inval saves it; CHPUT, CHGET and innoe_body do not touch it.) Reached by `jp` from fcb_drv.
dsel_keep:
                ld      (DK_FCB_DRV), a
                push    hl
                push    de
                push    bc
                call    dsel_bdos
                jp      dbf_out             ; pop bc / de / hl, ret
; --- ig_dpb: init_gate's DPBLIST tail -------------------------------------------
; ig_dpb -- DPBLIST ($F355) := the drive-A DPB: $F195 as the CF-3300 at N = 0; one byte lower only at N = 473,
; where $F1A7 (its last byte) is the claim's. The CF-3300 moves its DPB by N (scratchpad/AE_claim_dpb.out);
; ours stays put and $F355 says where it is.
;   in: HL = GETWRK_AREA - N.   out: HL kept; A, DE clobbered
; A claim past NMAX declines as SHIFT held does (init_gate's ig_out), as the CF-3300 ends up at 474: at its
; BASIC prompt HIMEM is the cartridge's $F380 - N, SLTWRK empty, no drive (scratchpad/AE_claim473_guard1.out).
; Its HIMEM = SLTWRK = $F1BF - N at 25 s (AE_claim473_1.out) is a transient on the way there, not the end state.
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
dxw_bad:
                pop     af
                ld      a, 2
                scf
                ret
f83_bad:
                db      '+', ',', '/', ':', ';', '=', '[', $5C, ']', $FF
; kr_clip_sub / kr_clip: k47b2_run's limits: B := min(B, HL - DE) / min(B, HL), HL unsigned (B <= 255). Trash A, H.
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
; rh_flush -- D-PUTCACHE: write the sector a PUT left in FAT_MBUF (RND_HSEC) and
; forget it. CF / A as fatprim_write_sector's (the tag is cleared either way: a
; failed write is reported once, not retried at every read after). Keeps BC, DE.
rh_flush:
                ld      hl, (RND_HSEC)
                ld      a, h
                or      l
                ret     z                   ; nothing held (CF = 0)
                ei                          ; the write's rotational wait with the ISR
                                            ; running, as the PUT that left it had: this
                                            ; runs inside whatever hook reads next, and a
                                            ; hook arrives through CALSLT masked -- a
                                            ; 352 ms masked gap in L5_stock (D-GCDI's
                                            ; rule; D-LOADDI / D-HOOKDI's reasoning).
                                            ; Only with a sector held: BDOS / DOS paths
                                            ; never hold one, and return above.
                push    bc
                push    de
                ex      de, hl              ; DE = the held sector
                ld      hl, 0
                ld      (RND_HSEC), hl
                call    fws_mbuf
                pop     de
                pop     bc
                ret
; dbuf_drop -- D-WPFILE (a) S4: forget the held sector unwritten (BASENT's trampoline overwrites FAT_DBUF; the
; unclosed file's last sector is lost there, as ruled). HL kept.
dbuf_drop:
                push    hl
                ld      hl, 0
                ld      (DBUF_DIRTY), hl
                pop     hl
                ret
; swr_pos -- 🔨 D-COPYSLOW 2.4b-2 S3 (2026-11-30): SEQWRITE positions itself from ITS FCB on
; every call, as WRBLK does (bdos_seqwrite_body, disk/kernel.asm, ran wrblk_fcbstate just
; before: FAT_FIRSTCLUS / FAT_FILESIZE from +26 / +16..19). WRFIRST := +26, WRBYTES := the
; size, WRBLK_CURSEC := n, the sector the record goes to (wrseq_wr_writeback's +30 is n's
; cluster index, through wfk_cache), and wrblk_seek walks to n: FAT_CURCLUS / FAT_CLUSSEC
; = n's cluster and sector in it, or the chain's last cluster and SPC ("exhausted": the
; flush extends) when n starts a cluster the chain does not have yet.
; 🔨 D-COPYSLOW 2.4b-2 S4 (2026-11-30): n = R >> 2, R = the FCB's record EX * 128 + CR --
; the CF-3300 writes AT THE RECORD, not at the size: FOPEN on a 4-record A.DAT, two
; SEQWRITEs, FCLOSE left "abCD", 512 B (scratchpad/AE_s4wrmode.out, W1). It was
; size >> 9; for a file written only by SEQWRITE from FMAKE the two agree (CR = size / 128).
; Size 0 after FMAKE: n = 0, +28 / +30 = 0 / 0 (fcb_clear_tail), so the walk takes 0 steps
; from +26 = 0, and the body's WRCLUS = 0 test allocates (bsw_first). A record past the
; chain's end + 1 cluster (CR set beyond the size by hand) is not handled -- not measured
; on the CF-3300 (D-COPYSLOW). In: IX = the FCB. Clobbers all but IX.
swr_pos:
                call    wrblk_set_wrfirst   ; BDOS_WRFIRST := FAT_FIRSTCLUS (💰 FB-ROOM (2026-12-03), 3 B)
                ld      hl, FAT_FILESIZE
                call    to_wrbytes          ; BDOS_WRBYTES := FCB +16..19
                call    swr_r               ; HL = R (or the end: swr_r, disk/kernel.asm)
                call    hl_shr1
                call    hl_shr1             ; HL = n = R >> 2
                ld      b, h
                ld      c, l
                ld      (WRBLK_CURSEC), hl  ; for the write-back's +30 (no WRBLK runs between)
                jp      wrblk_seek          ; FAT_CURCLUS / FAT_CLUSSEC := n's place
                ds      $5C11 - $, $00
; k_5C11 -- a CF-3300 disk-kernel address that software calls: ROBOCOP.DSK's boot code CALSLTs $5C11
; (IY $87) with A $F1, BC 0, DE $8780, HL $8680 (scratchpad/roboirq_run9.out). There it returns with no
; effect our own calls could see: registers out the same for every input, no byte of the caller's buffers
; changed (scratchpad/k5c11_run2.out, k5c11_run3.out). A bare `ret`, as the other bodiless canonical
; entries (k_4919 ..). Must stay at $5C11.
k_5C11:         ret
hdg_next:
                ; No record number means the next one, LOC + 1: the CF-3300's disk FCB already holds it
                ; (+33 = 2 after `GET#1,2`), and so does ours (rnd_loc): the row's +33..34.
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
                jp      z, hdg_raise        ; record 0 is Illegal function call, raised (trappable), GET and PUT
                pop     bc
                push    bc
                ld      a, c
                ld      (FCH_ACTIVE), a     ; the channel live: a store, not a call-back to main's fch_select
                ei                          ; the record's I/O runs unmasked; the evaluator call-back's CALSLT returned DI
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
                call    c, calbak           ; the pending code raised (70 with the disk out); none -> `load error`, which returns
                scf                         ; claimed
                ret


; frnd_calc -- split the record's offset into GP_SEC (the file sector) and GP_WITHIN
; (the offset in it): offset = k * reclen (frnd_off; CF = 1 past 2^24, which no
; disk holds -- PUT's Disk full, GET's Input past end), reclen =
; FCH_RECLENS[FCH_ACTIVE] (OPEN's LEN=, 1..256) into GP_RECLEN -- and arm the
; pass cursor: GP_SRC := the record (block+9, rnd_rec), GP_LEFT := its length. IX = the row.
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


; ===== the DOS date, kept as the CF-3300 keeps it ====
; DATE_DAYS ($F33B) is a day count since 1980-01-01 (a Tuesday): 1461 from boot
; (1984-01-01). Measured on the CF-3300 (oracle: scratchpad/sdatebad.out): SDATE stores
; 1980-01-01 .. 2099-12-31 with real month lengths and leap years (A = 0) and
; rejects anything else with A = $FF, leaving the count alone; GDATE returns it
; with the day of week; every file stamp is it. Over 1980..2099 every fourth year
; is a leap year, exactly.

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
                cp      e                   ; length - 1 < day - 1, tested in E
                jr      c, sd_bad           ; past the month's last day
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
sd_yr:                                      ; one loop, tested at the top
                ld      a, c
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
; cleared so the kernel passes HL through.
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
gc_yl:                                      ; no `or a`: CF = 0 from `and 3`, which `jr nz` / `inc de` keep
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
                inc     l                   ; through L, not A (L is overwritten next)
                ld      e, l                ; E = day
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
                ; built in place in DE, one rotate of the month serving both bytes, and year - 1980
                ; from L alone (1980 = $07BC; year - 1980 < 120)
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

