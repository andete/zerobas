; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; BSAVE / BLOAD to disk, LSET / RSET, DSKI$ / DSKO$ and the console kernel entries.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- hk_dpbsave: BSAVE to disk, in the disk ROM ---
; Reached through H_FOPEN's dispatcher (hk_dpload) with FOPEN_SEL = FOPEN_SEL_BSAVE.
; The CF-3300's BSAVE enters $FE5D exactly once, never $FE71, and no claimed cell per byte; a bad
; drive is 62 before it, no disk 70 after it; trailing junk is a Syntax error with no file written
; (scratchpad/bsave_hook_probe.py -> bsave_hook_run.out). Main does the 62 (parse_disk_fcb) and the
; junk (do_bsave's mxf_require_end) before it crosses; the 70 is this ROM's mount, as for SAVE.
; Clean-room: own code over our own FAT12 engine; the hook contract is a black-box measurement of
; entry counts and registers -- no reference ROM byte read.
;   in   FOPEN_SEL = FOPEN_SEL_BSAVE; DISK_FCB_NAME = the 8.3 name; CURPTR =
;        start, DSV_END = end (inclusive), EXECPTR = exec, VRAM_FLAG = 1 for `,S`
;   out  CF = 1 claimed; DISKOP_STATUS = 0 written / 3 mount, create, disk full
;        or I-O (DISKOP_ERR carries the mapped code: 70, 66, 68, ...)
hk_dpbsave:
                ld      hl,bsv_open         ; the engine, for hkds_run's `jp (hl)`
                jp      hkds_go             ; hk_dpsave's prologue, unwind and tail
                include "basic/sv-bsvdisk.inc"       ; disk_putword, bsv_open .. bsv_full

; --- hk_dpbload: BLOAD from disk, in the disk ROM ---
; Reached through H_FOPEN's dispatcher (hk_dpload) with FOPEN_SEL = FOPEN_SEL_BLOAD.
; Measured on the CF-3300 (disk/docs/spec-diskcode-eviction.md §6.6ab / §6.6v / §8.2): BLOAD enters
; $FE5D once with DE = $0001 (INPUT) and HL = the program-verb buffer, as LOAD and MERGE do; it never
; enters $FE76 (tokenised LOAD's) and no claimed cell per byte -- so the whole load is one crossing.
; Main parses the tail first (pcr_bload: `,R` / `,S` / `,offset`; the CF-3300 parses it before the
; lookup); the sub-ROM BLOAD tenant decides the device and builds DISK_FCB_NAME (62 / 56 for a bad
; drive / name, before this hook), then main crosses. Main keeps the `,R` hand-off (basic/bload.asm
; load_handoff / lh_back, the $6CF3 pin's continuation): it reads EXECPTR after this returns.
; The loop runs over this ROM's fat_mount / fat_io_find / fat_io_getbyte.
; Clean-room: our own code over our own FAT12 engine; the BSAVE binary layout is the public one
; (basic/PROVENANCE.md); the hook contract is a black-box measurement of entry counts and registers
; -- no reference ROM byte read.
;   in   FOPEN_SEL = FOPEN_SEL_BLOAD; DISK_FCB_NAME = the 8.3 name; BL_OFS = the
;        `,offset` (0 = none); VRAM_FLAG = 1 for `,S`
;   out  CF = 1 claimed; DISKOP_STATUS = 0 loaded / 1 no volume, I-O, or a file
;        that ends early (DISKOP_ERR carries a DSKIO failure's code, 70 for an
;        empty drive; with none main prints `load error`) / 53 not found /
;        61 not a BSAVE file -- BL_STAT's code, which main decodes;
;        CURPTR = ENDPTR, EXECPTR = the header's + the offset
hk_dpbload:
                ei                          ; the hook arrives DI (CALSLT); the load runs with interrupts on,
                                            ; the driver keeps the caller's state per sector
                call    dc_ok               ; no DSKIO failure pending yet
                call    fat_mount
                jr      c,hbl_err           ; no volume / I-O: 1 (70 pending if empty)
                call    fat_io_find
                ld      a,53                ; mounted, and the 8.3 name is not there
                jr      c,hbl_answer
                call    f0_fill             ; FCB #0, as the CF-3300
                call    fat_io_getbyte      ; header byte 0: the BSAVE disk marker
                jr      c,hbl_err           ; an empty file: the safe default, as before
                cp      BSAVE_DISK_ID
                ld      a,61                ; the file exists and is not a BSAVE binary
                jr      nz,hbl_answer       ; (PROG.BAS and a non-$FE TEST.BIN alike)
                ld      hl,CURPTR           ; header bytes 1..6 -- start, end, exec (LE)
hbl_hdr:                                    ; -- into CURPTR / ENDPTR / EXECPTR, six
                push    hl                  ; contiguous bytes, the tape path's loop
                call    fat_io_getbyte      ; (CALSLT-free here, but a sector refill
                pop     hl                  ; clobbers every register)
                jr      c,hbl_err
                ld      (hl),a
                inc     hl
                ld      a,l
                cp      low (EXECPTR + 2)
                jr      nz,hbl_hdr
                ld      de,(BL_OFS)         ; + the `,offset` to start, end
                ld      hl,CURPTR           ; and exec, wrapping at 16 bits, as the
                ld      b,3                 ; CF-3300 does
hbl_ofs:
                ld      a,(hl)
                add     a,e
                ld      (hl),a
                inc     hl
                ld      a,(hl)
                adc     a,d
                ld      (hl),a
                inc     hl
                djnz    hbl_ofs
                ; the data, into [start..end] inclusive -- RAM, or with `,S` VRAM
                ; through WRTVRM (the header words are VRAM addresses then)
hbl_data:
                call    fat_io_getbyte
                jr      c,hbl_err           ; ran out before the end: 1, as before
                ld      hl,(CURPTR)
                ld      c,a
                ld      a,(VRAM_FLAG)
                or      a
                ld      a,c
                jr      z,hbl_ram
                call    WRTVRM              ; HL = the VRAM address, A = the byte
                jr      hbl_adv
hbl_ram:
                ; Page 1 is this ROM: a byte aimed at $4000-$7FFF would reach disk.rom's slot, its FDC
                ; window included, so it is dropped, exactly as a ROM drops it.
                ld      a,h
                sub     $40
                cp      $40                 ; CF iff $40 <= H < $80
                jr      c,hbl_adv
                ld      (hl),c
hbl_adv:
                ld      hl,(CURPTR)
                ld      de,(ENDPTR)
                or      a
                sbc     hl,de
                jr      z,hbl_ok            ; cur == end: the last byte is stored
                add     hl,de
                inc     hl
                ld      (CURPTR),hl
                jr      hbl_data
hbl_ok:
                xor     a                   ; 0: loaded
                jr      hbl_answer
hbl_err:
                ld      a,1                 ; 1: main's disk_error -- the pending code,
hbl_answer:                                 ;    else a printed `load error`
                jp      hdl_answer          ; DISKOP_STATUS := A, FOPEN_SEL disarmed, CF = 1

; --- MSX-DOS-1 kernel CONOUT-worker entry: $53A7 (tier2-m22b-conout53a7-spec.md) --
; The relocated kernel CALLs this page-1 disk-ROM entry for every BDOS CONOUT ($02) character
; (ret=$D88A, B=$A7 fingerprint, C=$02, char in E). It emits E via CHPUT, A:=E (body = conout_body).
; CLEAN-ROOM: $53A7 is a
; de-facto page-1 kernel-ABI address (class of $4010/$5454), pinned by
; call-target + register observation only (400/400 region-entry samples);
; body = conout_body, the proven $5454 implementation (tier2-m8-spec.md).
; --- hk_lrset: LSET/RSET's body, running in the disk ROM --------------------
; docs/spec-basic-nodisk.md §9 for the hook; disk/docs/spec-diskcode-eviction.md §7.3-§7.5.
; hk_lrset: LSET / RSET v$ = s$, parsed here: the parse runs in the disk ROM and calls back one
; helper at a time, as a disk ROM reaches BASIC through CALBAS; main keeps the gate (a diskless
; machine's ERR 5 comes before any of this) and lrset_finish, whose store dispatches a sub-ROM tenant.
; 8 crossings per statement (~0.17 ms each). A / HL / DE / BC and CF cross both ways; Z does not, so
; every test here re-derives its flag from A or CF after the call-back. Each helper may raise, which
; is safe from a call-back (main page 1 is mapped; the unwind resets SP and discards this frame) --
; the precedent is hk_dget's record call-backs.
;   in   FN_RESUME = the cursor just past the LSET / RSET token
;   out  FN_RESUME = the resume cursor; CF = 1 (claimed)
hk_lrset:
                ld      hl,(FN_RESUME)
                dec     hl
                ld      a,(hl)              ; the verb's own token: bit 0 = RSET
                inc     hl                  ; (main asserts LSET even, RSET = LSET+1)
                ld      (LRSET_JUST),a      ; a diskless machine never gets here
                ld      ix,req_letter
                call    calbak              ; a target must be a name, else ERR 2
                ld      ix,var_str_type
                call    calbak              ; A = 1 if `$` (or DEFSTR)
                or      a
                jr      z,hklr_tm           ; a numeric target -> ERR 13
                ld      ix,tgt_parse_req
                call    calbak              ; BC = key, (TGT_ADDR); HL past it all
                push    hl
                ld      ix,tgt_desc
                call    calbak              ; HL = the descriptor / element offset
                ld      (MIDS_DEST),hl
                pop     hl
                ld      ix,skip_eq
                call    calbak              ; A = the next non-space byte
                cp      EQ_TOKEN
                jr      nz,hklr_syn         ; no `=` -> ERR 2
                inc     hl
                ld      ix,req_operand
                call    calbak              ; `LSET A$=` / `= :` -> ERR 24
                ld      ix,str_eval
                call    calbak              ; STRPTR -> [len][ptr]; HL advanced
                jr      nc,hklr_tm          ; a non-string RHS -> ERR 13
                ld      (FN_RESUME),hl
                ld      ix,lrset_finish
                call    calbak              ; destination, then the store
                scf
                ret
hklr_tm:
                ld      ix,type_mismatch_error
                jr      hklr_raise          ; one `jp calbak`
hklr_syn:
                ld      ix,stmt_error
hklr_raise:
; --- calbak: ONE inter-slot call back into main page 1 (MSX2 TH) ------------
; D-DISKVERB. IX = the main page-1 target (an address from the GENERATED
; basic-resident-abi.inc, so a page-1 shift cannot leave us calling a stale one).
; A/HL/DE/BC pass through in both directions -- MEASURED, not assumed
; (D-XSLOTABI, scratchpad/xslot_abi.py); IY is ours and IX is consumed.
; 🔴 D-HOOKDI: and it RETURNS WITH INTERRUPTS ON. CALSLT returns DI, and the FDC
; driver keeps the caller's state per sector (fdc_di_save), so every disk verb
; whose work followed a calbak ran masked to its end: TIME stood still for a
; whole SAVE / KILL / COPY / NAME, keys typed meanwhile were lost
; (scratchpad/verbclock_run.out, against the CF-3300's 30-75 %). Every caller is
; a BASIC-facing hook handler; the one that hands over to MSX-DOS masks again
; itself (hsy_ok). It was `jp CALSLT`, CALSLT's `ret` landing on our caller.
calbak:
                ld      iy,(EXPTBL-1)   ; IYh = main-ROM slot id (MSX2 TH idiom)
                call    CALSLT
                ei
                ret

; --- hk_dski / hk_dsko: DSKI$ / DSKO$ on MS-BASIC's hooks (H.DSKI / H.DSKO), one handler set for both BASICs ---
; CLEAN-ROOM: the hook cells, CHRGTR / FRMEVL / NEWSTT / ERROR and DSKBUF_PTR are the MSX2 TH's published interface;
; the references are black-box oracles (registers, RAM >= $8000 and screens only).
; Measured on the VG-8020 (scratchpad/AE_sliceB_hooks.out, _hooks2.out): H.DSKO is a statement hook --
; HL / A are CHRGTR's state past DSKO$ (HL = $46E6 after a number constant: only BASIC's own CHRGTR /
; FRMEVL go on from there, so the arguments are read through FRMEVL, never by hand) -- and it leaves
; by NEWSTT (fb_stmt_end). H.DSKI fires at the DSKI$ token, before BASIC reads anything (HL = the
; token, whatever the arguments): the handler reads `(d,s)` itself and leaves as a function with HL
; past `)`, the value "" (DAC+2 -> a length-0 descriptor in DAC itself, VALTYP 3). zerobas's main
; calls both the same way (basic/str-engine.asm ex_dsko, basic/strvar.asm str_dski). The sector moves
; between (DSKBUF_PTR) and the disk with this ROM's own DSKIO; a failure raises the mapped code
; (DISKOP_ERR). Errors as measured on the VG-8020 + NMS 1200, the CF-3300 and zerobas
; (scratchpad/AE_step2_basic.out): `DSKI$(0)` / `DSKO$ 0,700,1` Syntax error, `DSKO$` Missing
; operand (FRMEVL's), a string Type mismatch, drive 3.. Bad drive name, 2 the B: swap prompt (drv_select).
hk_dski:
                call    hkd_chr             ; HL -> `(`
                cp      '('
                jp      nz, hkd_syn
                call    hkd_chr             ; HL -> the drive
                call    hkd_ds              ; DE = the sector, the drive selected; HL at the byte after it
                cp      ')'
                jp      nz, hkd_syn
                call    hkd_chr             ; past `)`
                push    hl
                ld      hl, (DSKBUF_PTR)    ; HL = the buffer, DE = the sector
                call    read_sector
                call    hkd_chk             ; a failure raises its code
                ld      hl, FAC + 4         ; "": a length-0 descriptor in DAC itself
                ld      (FAC + 2), hl
                ld      (hl), 0
                ld      a, 3
                ld      (FACTYP), a         ; VALTYP 3
                pop     de                  ; DE = the text past `)`: hk_fn_exit hands it to BASIC in HL
; hk_fn_exit: a FUNCTION hook's exit under any BASIC. The result is in DAC typed by VALTYP; SP = the
; handler's entry SP. Drops the CALLF frame -- 3 words, 7 when this ROM's slot is expanded, as the
; references (scratchpad/AE_xcallf.out) -- and BASIC's own `call` word (MS-BASIC's, measured:
; scratchpad/AE_fbdskf_all.out), then RDPRIM ($F380, page-3 RAM on every BIOS: `out ($A8),a / ld e,(hl) /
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
hk_dsko:
                call    hkd_ds              ; DE = the sector, HL at the statement's end (NEWSTT checks it)
                push    hl
                ld      hl, (DSKBUF_PTR)    ; HL = the buffer, DE = the sector
                call    img_inval           ; DSKO$ may write the FAT (A, F only)
                call    fatprim_write_sector
                call    hkd_chk
                pop     hl
; fb_stmt_end -- a STATEMENT hook's exit on any BASIC: HL = the text past the statement. SP := (SAVSTK),
; then NEWSTT ($4601) with page 1 := BASIC through RDPRIM (hk_fn_exit's tail, hfx_page): the exit measured
; on the VG-8020 and zerobas (scratchpad/AE_fb_gt2_newstt.out).
fb_stmt_end:
                ld      sp, (SAVSTK)
                ld      de, $4601           ; NEWSTT
                push    de
                ei
                jr      hfx_page

; hk_field: FIELD #f, w AS v$ [, ...]. `#` and the comma are read locally (hkp_sp is main's
; skip_spaces); the channel expression, fch_check (5 / 59 / 52) and fch_mode_class (59 if not open;
; CF = disk) are call-backs; the record's address comes from this ROM's own RANDOM row (dout_row +
; rnd_rec: block+9, where FIELD has pointed descriptors). Then the item loop.
;   in   FN_RESUME = the statement cursor, just past the FIELD token
;   out  the statement is DONE; FN_RESUME = the resume cursor; CF = 1
hk_field:
                ei                          ; entered through CALLF, masked
                ld      hl,(FN_RESUME)
                call    hkp_sp
                cp      '#'
                jr      nz,hkf_ch
                inc     hl
hkf_ch:
                ld      ix,eval
                call    calbak              ; DE = the channel; HL advanced
                ld      ix,fch_check
                call    calbak              ; D!=0 -> 5, 0 -> 59, > MAXFILES -> 52
                push    hl
                ld      ix,fch_mode_class
                call    calbak              ; A = FCH_MODES[E]; 59 if NOT OPEN;
                pop     hl                  ; CF = a disk channel (E survives)
                jr      nc,hkf_dev          ; LPT: / CRT: -> 5
                cp      4
                jr      nz,hkf_bfm          ; disk, not RANDOM -> 61
                push    hl                  ; the cursor
                ld      a,e
                push    af                  ; the channel
                ld      de,FCH_RECLENS
                call    rnd_tab             ; HL = &FCH_RECLENS[ch]
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the record length, 1..256
                pop     af
                push    bc
                call    dout_ix             ; HL = IX = the channel's row
                call    rnd_rec             ; HL = its record, block+9
                ld      (FLD_CUROFF),hl     ; where the first field starts
                pop     bc
                add     hl,bc
                ld      (FLD_END),hl        ; field_item's ERR 50 bound
                pop     hl
                call    hkp_sp
                cp      ','                 ; FIELD #f , w AS v$
                jp      nz,hklr_syn         ; ERR 2, as req_comma raised it
                inc     hl
hkf_next:                                   ; the item loop
                ld      (FN_RESUME),hl      ; re-enters here: one store, not two
hkf_item:
                ; field_item only parses (`w AS v$`: DE = w, BC = the variable's key, TGT_ADDR, HL past
                ; it); the descriptor, the bound and the comma are here.
                ld      ix,field_item
                call    calbak              ; DE = width, BC = key, HL = cursor
                push    hl
                ld      hl,(FLD_CUROFF)     ; this field's first byte
                ld      a,e
                ld      (RVDESC),a          ; [w]
                ld      (RVDESC+1),hl       ; [ptr]
                add     hl,de               ; the byte past this field
                ld      (FLD_CUROFF),hl
                ex      de,hl
                ld      hl,(FLD_END)
                or      a
                sbc     hl,de               ; CF iff it runs past the record
                ld      a,50                ; FIELD overflow, before the store
                jr      c,hkf_raise
                ld      ix,tgt_store_desc
                call    calbak              ; the variable := [w][ptr] (BC = key)
                pop     hl
                call    hkp_sp
                cp      ','
                jr      nz,hkf_done
                inc     hl
                jr      hkf_next
hkf_done:
                ld      (FN_RESUME),hl      ; the end of the field list
                scf
                ret
hkf_dev:
                ld      a,5                 ; illegal function call (LPT: / CRT:)
                jr      hkf_raise
hkf_bfm:
                ld      a,61                ; bad file mode
hkf_raise:
hdg_raise:
                ld      ix, raise_error     ; A = the code; never returns
                jp      calbak

; dsm_p1_pre / dsm_p1_post: SFIRST / SNEXT's 33-byte entry reaches a DTA in page 1. The fill
; (disk/kernel-dirsearch.asm dsm_found) stores byte by byte and with an overlapping LDIR into
; (DOS_DTAPTR) -- into this ROM when the DTA is in page 1: the CF-3300 had the entry at $4200, zerobas
; $FF (scratchpad/p1dta_run4.out). So the fill goes to a scratch and one P1_BLIT carries it. The
; scratch is the half of SECTOR_BUF the matched entry is not in -- the directory sector is not needed
; after the match (SNEXT reads it again), so no new RAM. The real DTA waits in P1_DEST (dskio's
; bounce word; no dskio runs during the fill).
;   pre:  in HL = the matched entry (kept)     post: clobbers A, BC, DE, HL
dsm_p1_pre:
                ld      de, (DOS_DTAPTR)
                ld      (P1_DEST), de       ; the real DTA
                ld      de, FAT_MBUF + 256  ; the directory buffer's other half
                or      a
                sbc     hl, de              ; CF: the entry is in the first half
                add     hl, de              ; HL back (the carry is the sbc's)
                jr      c, dpp_set
                dec     d                   ; FAT_MBUF (+256 - 256)
setdta_cache_body:                          ; $F23D := DE (runtime DTA pointer; the $5058 entry's body)
dpp_set:
                ld      (DOS_DTAPTR), de    ; the fill goes to the scratch
                ret
dsm_p1_post:
                ld      hl, (DOS_DTAPTR)    ; the scratch
                ld      de, (P1_DEST)       ; the real DTA
                ld      (DOS_DTAPTR), de
                call    dsm_rc              ; +15 = the record count
                ld      a, d
                and     $C0
                cp      $40
                ld      bc, 33
                jp      nz, P1_BLIT         ; not page 1: the FCB form, 33 bytes
                ; Into page 1 the CF-3300 writes the raw directory entry at DTA+1 -- +0 untouched, the
                ; attribute at +12, +13..+22 zero, no record count (scratchpad/srchfcb_ref.out). From the
                ; FCB form: the attribute down one byte, +13 and +15 cleared, 32 bytes from +1.
                push    hl
                ld      c, 13               ; (B = 0 from the `ld bc, 33` above)
                add     hl, bc
                ld      a, (hl)             ; the attribute (+13)
                ld      (hl), b
                dec     hl
                ld      (hl), a             ; -> +12
                inc     hl
                inc     hl
                inc     hl
                ld      (hl), b             ; +15: no record count in the raw form
                pop     hl
                inc     hl                  ; from +1
                inc     de                  ; to DTA+1
                ld      c, 32
                jp      P1_BLIT



; --- MSX-DOS-1 kernel console entries: $543C/$5445/$544E ---------------
; The relocated kernel CALLs these page-1 disk-ROM entries while processing BDOS CONST ($0B) /
; CONIN ($01) / INNOE ($08) (tier2-m22-cpmver-spec.md §4.5). Bodies: const_body / conin_body /
; innoe_body, using the same CHSNS/CHGET inter-slot primitives as conin_line_body / conout_body.
; CLEAN-ROOM: published CONST/CONIN/INNOE contracts (map.grauw.nl) + our own
; pg0_mainrom_in/out inter-slot path; no stock routine internals decoded.
bb_gtime:
                ld      hl, 0               ; no clock: 00:00:00.00 (gtime_body's zeros)
; --- gtime_body - the $55DB GTIME canonical entry (M22a) -------------------------
; A := B := C := D := E := 0 — the oracle's pinned constant 00:00:00
; (clockless-MSX1 default; deliberately NOT fed by STIME's stored value, which
; would diverge from the observed oracle, §5.1 r3).
gtime_body:
                xor     a
                ld      b, a
                ld      c, a
                ld      d, a
                ld      e, a
                ret
; --- innoe_body / dirin_body - the $544E INNOE / $5462 DIRIN canonical entries
; -- blocking read, no echo (the published BDOS $08/$07 contract, as distinct from $01 CONIN's echo).
; Pinned identical at this probe's granularity (tier2-m22-cpmver-spec.md §6.3): dirin_body
; tail-jumps into innoe_body. B/C/D/E preserved; A := char.
; CLEAN-ROOM: published INNOE/DIRIN contracts (map.grauw.nl) + CHGET; no oracle bytes.
innoe_body:
                push    bc
                push    de
                push    hl
                di
                call    br_mainin_tmpl
                jp      dirio_chget         ; CHGET + the shared exit (runtime.asm)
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
                ds      $53A7 - $, $00  ; pinned: CONOUT-worker entry
k_53A7:
                jp      conout_body     ; $53A7: BDOS $02 CONOUT canonical entry
; --- console / info functions at $F37D (oracle; MSX2 TH BDOS) ---
; Both references answer these from a BASIC program (scratchpad/bdosset_run.out). Most bodies serve
; the same functions under MSX-DOS (the k_ entries); the DOS kernel finishes their registers there, so
; where the measured BASIC-side answer needs more, a small bb_ body here gives it: CONOUT leaves the
; character in A, VERSION HL = $0022, GTIME zeroes HL too, and DSKRST is not the DOS-side one (that
; marks MSX-DOS as booted).
bdos_tab:
                ; The rows bdos_entry (disk/driver.asm) scans: the block and sequential reads first
                ; (BLOAD and the boot loaders call them most).
                db      $00                 ; TERMINATE
                dw      bb_term
                db      BDOS_F_RDBLK
                dw      k47b2_body          ; RR-positioned, as the CF-3300
                db      BDOS_F_SEQRD
                dw      wrseq_rd            ; CR / EX in the caller's FCB
                db      BDOS_F_SEQWR
                dw      wrseq_body          ; CR / the size in the FCB
                db      BDOS_F_OPEN
                dw      bdos_open
                db      BDOS_F_CLOSE
                dw      bdos_close
                db      BDOS_F_CREATE
                dw      bdos_create_body
                db      BDOS_F_SETDTA
                dw      bdos_setdta_body    ; + the $F23D cell
                db      BDOS_F_SFIRST
                dw      sfirst_body
                db      BDOS_F_SNEXT
                dw      snext_body
                db      BDOS_F_STROUT
                dw      RES_PRINT           ; '$'-terminated string at DE
                db      $01                 ; console input: both references take the key
                dw      conin_body          ; (CONIN.md R-BC-RAW, R-BC-ECHO, R-BC-BUFIN):
                db      $07                 ; MSX-DOS's bodies
                dw      innoe_body
                db      $08
                dw      innoe_body
                db      $0A
                dw      conin_line_body
                db      $02
                dw      bb_conout
                db      $06
                dw      bb_dirio
                db      $0B
                dw      const_body
                db      $0C
                dw      bb_version
                db      $0D
                dw      bb_dskrst
                db      $0E
                dw      seldsk_set
                db      $13                 ; the kernel's, every match
                dw      fdel_body
                db      $17
                dw      fren_wild
                db      $21                 ; the kernel's random and block bodies,
                dw      rdrnd_body          ; on the FCB the $F37D FOPEN / FMAKE fill
                db      $22
                dw      wrrnd_body
                db      $23
                dw      fsize_body
                db      $24
                dw      bb_setrnd           ; A = L = $12 from $F37D
                db      $26
                dw      wrblk_body
                db      $28
                dw      wrz_ent             ; $28 WRZER: the record-size wrapper
                db      $18
                dw      login_body
                db      $19
                dw      curdrv_body
                db      $1B
                dw      getalloc_body
                db      $2A
                dw      gdate_body
                db      $2B                 ; both references take a valid date / time
                dw      sdate_body          ; from $F37D, A 0 (SYSTEM.md R-BS-DATE)
                db      $2C
                dw      bb_gtime
                db      $2D
                dw      stime_body
                db      $2E
                dw      verify_body
                db      $2F                 ; RDABS / WRABS for a boot loader (f1sp3d-1 reads 8 sectors
                dw      rdabs_body          ; into the DTA before MSX-DOS exists, as the CF-3300
                db      $30                 ; does; scratchpad/f1sp3d_slotcalls.out)
                dw      wrabs_body
bdos_more2:                                 ; A = C = the function
; The scan counts the rows (djnz) instead of stopping on a `db 0` terminator. The handler sees what
; it did: B = the function, the flags of an equal compare (`cp (hl)` and `cp b` with the same value set
; the same flags). The table ends where this code starts.
BDOS_TAB_ROWS   equ     (bdos_more2 - bdos_tab) / 3
    IF (bdos_more2 - bdos_tab) - BDOS_TAB_ROWS * 3
                db      BDOS_TAB_ROW_IS_NOT_3_BYTES
    ENDIF
    IF BDOS_TAB_ROWS > 255
                db      BDOS_TAB_HAS_MORE_ROWS_THAN_DJNZ_COUNTS
    ENDIF
                push    hl                  ; the caller's HL rides through
                ld      hl, bdos_tab        ; to the handler (RDABS / WRABS take the sector count in H: scratchpad/f1sp3d_rdabs.out)
                ld      b, BDOS_TAB_ROWS
bm_loop:
                cp      (hl)
                inc     hl
                jr      z, bm_hit
                inc     hl
                inc     hl
                djnz    bm_loop             ; past the last row: B = 0
bm_none:
                pop     hl                  ; the caller's HL back
                xor     a                   ; a function with no row answers A = 0
                ret                         ; (Z / P set, F $44) as the CF-3300: $31, $40, $5F,
                                            ; $6F (DOS 2's _DOSVER), $7F, $FF all measured (scratchpad/AE_f37d_high.out)
bm_hit:
                ld      b, a                ; B = the function, as `ld b,(hl)` left it
                ld      a, (hl)
                inc     hl
                ld      h, (hl)
                ld      l, a
                ex      (sp), hl            ; restores HL, leaves the handler's address
                ret                         ; -> the handler
cinl_bs:        db      8, " ", 8, 0        ; BackSpace's un-echo (conin_line_body, disk/runtime.asm)
                ds      $543C - $, $00  ; pinned: CONST entry
k_543C:
                jp      const_body      ; $543C: BDOS $0B CONST canonical entry
; fmt_tail: the fill after the ninth sector, to the index and past it (768 x $4E).
fmt_tail:
                db      0, $4E, 0, $4E, 0, $4E
                ds      $5445 - $, $00  ; pinned: CONIN entry
k_5445:
                jp      conin_body      ; $5445: BDOS $01 CONIN canonical entry
; fat_total_clusters: DE = total clusters, Cy = 0 (fat_mount's).
fat_total_clusters:
                ; fat_mount computed it; no boot-sector read, so no failure either (Cy = 0, which every
                ; caller's `ret c` expects).
                ld      de, (FAT_TOTCLUS)
                or      a
                ret
                ds      $544E - $, $00  ; pinned: INNOE entry
k_544E:
                jp      innoe_body      ; $544E: BDOS $08 INNOE canonical entry

; --- MSX-DOS-1 kernel CONOUT entry: $5454 ($4000 + $1454; a3 §8.38) ---------
; The relocated kernel CALLs $5454 to emit its sign-on banner one character at a time (the boot's
; first divergence point, disk_probe_dosboot_pctrace.py). It is the disk ROM's CONOUT: output the char
; in A via the BIOS CHPUT path ($00A2, through a genuine inter-slot call), preserving BC/DE/HL/IX/IY.
; $5454 is reached by a fixed immediate call in MSXDOS.SYS (the call target is $5454 in the pristine
; just-loaded image). Body = conout_body; `conout` just jumps to it.
; CLEAN-ROOM: $5454 is a cross-vendor de-facto-standard entry,
; byte-identical across seven vendors' disk ROMs in the shared ASCII-kernel block
; ($4768-$576F) -- the same ABI class as $4010 DSKIO / $4016 GETDPB, never a byte
; copy (oracle-artifacts.md "Cross-vendor disk-ROM set"; spec-diskrom-kernel.md
; §1.3).
                ds      $5454 - $, $00  ; pinned: the kernel's $5454 CONOUT target
conout:
                jp      conout_body     ; inter-slot CHPUT call

; --- MSX-DOS-1 kernel DIRIN entry: $5462 (tier2-m22-cpmver-spec.md) ------
; The relocated kernel CALLs this page-1 disk-ROM entry while processing BDOS DIRIN ($07); the entry
; jumps to innoe_body (§4.6).
; rrnd_sector: recover the absolute logical sector number rrnd_position's seek loop last landed on
; (FAT_CLUSSEC - 1, FAT_CURCLUS as-is).
;   out: DE = absolute logical sector number; trashes AF, BC, HL
rrnd_sector:
                ld      a, (FAT_CLUSSEC)
                dec     a                   ; the seek loop's sector: FAT_CLUSSEC - 1
                ld      hl, (FAT_CURCLUS)
                jp      clus_sec            ; DE = the absolute sector
                ds      $5462 - $, $00  ; pinned: DIRIN entry
k_5462:
                jp      innoe_body      ; $5462: BDOS $07 DIRIN canonical entry
k_5465:
                jp      lstout_body     ; $5465: BDOS $05 LSTOUT canonical entry (k_5462 + 3)

; --- lstout_body - the $5465 LSTOUT (BDOS $05) -----
; Output the char (in E) to the list device via the main-ROM LPTOUT ($00A5), preserving BC/DE/HL.
; Entry E=char is the $5465 LSTOUT contract (= the $5454 CONOUT contract; black box: kernel func-5
; worker entry has E=char, A=$00, ret=$D88A -- disk/docs/tier2-lstout-characterisation.md §3.3).
; Pages the main BIOS ROM into page 0 (pg0_mainrom_in), calls LPTOUT, restores (pg0_mainrom_out); DI
; spans the half-mapped window; EI on exit -- the same structure conout_body uses for CHPUT.
;   in:  E = char ; out: BC/DE/HL preserved (IX/IY untouched)
; BIOS-delegating by design: LSTOUT does not poke the printer ports ($90/$91) itself -- it calls the
; main BIOS's LPTOUT and inherits whatever the host BIOS does. On real CF-3300 hardware this drives
; the printer (and blocks if none is attached, as the CF-3300, which tight-polls status port $90).
; C-BIOS's own $00A5 is a stub, so LSTOUT no-ops there (no port poll, no hang); once C-BIOS grows a
; real $00A5, LSTOUT works with no change to this ROM (tier2-lstout-characterisation.md §4). The DI
; window means a real-hardware no-printer poll would block with interrupts off (no Ctrl-STOP escape):
; not reachable on our targets.
; CLEAN-ROOM: E=char is the BDOS LSTOUT ($05) ABI; $00A5 LPTOUT is the published BIOS
; entry (same documented class as CHPUT $00A2 already called by conout_body); no oracle
; bytes decoded.
                ds      $546E - $, $00
; $546E is BDOS $03 AUXIN's canonical entry. MSX-DOS's kernel CALLs it (disk_probe_diff.py callwatch
; --in-func 0x03; scratchpad/auxin_callwatch.out). No AUX device on either target; the CF-3300 answers
; A = $1A, CP/M's end of file (probes/disk/auxinx.asm, scratchpad/auxinx_both1.out).
k_546E:
auxin_body:
                ld      a, $1A
                ret
                ds      $5474 - $, $00
; $5474 is BDOS $04 AUXOUT's canonical entry. MSX-DOS's kernel CALLs it (disk_probe_diff.py
; callwatch --in-func 0x04; scratchpad/auxout_callwatch.out). No AUX device exists on either target;
; the CF-3300 answers E = 'A' with A = $41 (scratchpad/bdosx9_stock.out record 10): the char comes
; back in A.
k_5474:
auxout_body:
                ld      a, e
                ret
lstout_body:
                ld      a, e                ; char arrives in E ($5465 LSTOUT contract)
                ld      (CONOUT_CHAR), a    ; stash across the slot work (A needed for paging)
                push    bc
                push    de
                push    hl
                di                          ; no interrupt while the BIOS is half-mapped
                call    br_mainin_tmpl
                ld      a, (CONOUT_CHAR)
                call    $00A5               ; LPTOUT - output A to the list device
                call    pg0_mainrom_out     ; restore page 0
                ei
                pop     hl
                pop     de
                pop     bc
                ret

