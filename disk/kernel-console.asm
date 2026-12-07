; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm in layout order (build with `pasmo -I disk`).
; BSAVE / BLOAD to disk, LSET / RSET, DSKI$ / DSKO$, the console kernel entries and BDOS console functions.
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- hk_dpbsave: BSAVE to disk, in the disk ROM (D-ROMSIZE step 1, 2026-10-19) ---
; Reached through H_FOPEN's dispatcher (hk_dpload) with FOPEN_SEL = FOPEN_SEL_BSAVE.
; The CF-3300's BSAVE enters $FE5D exactly once, never $FE71, and no claimed cell
; per byte; a bad drive is 62 BEFORE it, no disk 70 after it; trailing junk is a
; Syntax error with no file written (scratchpad/bsave_hook_probe.py ->
; bsave_hook_run.out). Main does the 62 (parse_disk_fcb) and the junk (do_bsave's
; mxf_require_end) before it crosses; the 70 is this ROM's mount, as for SAVE.
; Until this date the engine ran in the SUB-ROM save tenant over that ROM's second
; FAT engine (sub/save.asm, SV_OP_BSV_DISK) and reached no hook at all.
; Clean-room: own code (the engine moved verbatim from our sub-ROM tenant) over
; our own FAT12 engine; the hook contract is a black-box measurement of entry
; counts and registers -- no reference ROM byte read.
; SITED HERE, IN THE $50E3 HOLE (708 B the day it moved; `make basic-reloc`
; reads it), because hk_dpsave's region before $75A5 had 45 B: only the 5 B
; dispatch arm and hk_dpsave's 1 B `ld hl` / `jp (hl)` rework went there.
;   in   FOPEN_SEL = FOPEN_SEL_BSAVE; DISK_FCB_NAME = the 8.3 name; CURPTR =
;        start, DSV_END = end (inclusive), EXECPTR = exec, VRAM_FLAG = 1 for `,S`
;   out  CF = 1 claimed; DISKOP_STATUS = 0 written / 3 mount, create, disk full
;        or I-O (DISKOP_ERR carries the mapped code: 70, 66, 68, ...)
hk_dpbsave:
                ld      hl,bsv_open         ; the engine, for hkds_run's `jp (hl)`
                jp      hkds_go             ; hk_dpsave's prologue, unwind and tail
                include "basic/sv-bsvdisk.inc"       ; disk_putword, bsv_open .. bsv_full

; --- hk_dpbload: BLOAD from disk, in the disk ROM (D-ROMSIZE step 1, 2026-10-19) ---
; Reached through H_FOPEN's dispatcher (hk_dpload) with FOPEN_SEL = FOPEN_SEL_BLOAD.
; MEASURED on the CF-3300 (disk/docs/spec-diskcode-eviction.md §6.6ab / §6.6v /
; §8.2): BLOAD enters $FE5D once with DE = $0001 (INPUT) and HL = the program-verb
; buffer, as LOAD and MERGE do; it never enters $FE76 (tokenised LOAD's) and no
; claimed cell per byte -- so the whole load is one crossing, and this is it.
; Main parses the tail first (pcr_bload: `,R` / `,S` / `,offset` -- the CF-3300
; parses it before the lookup, D-BLOADOFS); the sub-ROM BLOAD tenant decides the
; device and builds DISK_FCB_NAME (62 / 56 for a bad drive / name, before this
; hook), then main crosses. Main keeps the `,R` hand-off (basic/bload.asm
; load_handoff / lh_back, the $6CF3 pin's continuation, D-BLOADRTAIL,
; D-VARTABADOPT / D-HFOXOOM): it reads EXECPTR after this returns.
; UNTIL THIS DATE the tenant read the file itself (basic/bload-body.inc's
; do_disk_bload, over the sub-ROM's copy of basic/fat-prim-body.inc's read half and
; of basic/fatio-body.inc) -- the last disk verb on that ROM's FAT engine, which is
; gone with it. This is that loop, over THIS ROM's fat_mount / fat_io_find /
; fat_io_getbyte, with the same exits in the same order.
; Clean-room: our own code (moved) over our own FAT12 engine; the BSAVE binary
; layout is the public one (basic/PROVENANCE.md); the hook contract is a black-box
; measurement of entry counts and registers -- no reference ROM byte read.
;   in   FOPEN_SEL = FOPEN_SEL_BLOAD; DISK_FCB_NAME = the 8.3 name; BL_OFS = the
;        `,offset` (0 = none); VRAM_FLAG = 1 for `,S`
;   out  CF = 1 claimed; DISKOP_STATUS = 0 loaded / 1 no volume, I-O, or a file
;        that ends early (DISKOP_ERR carries a DSKIO failure's code, 70 for an
;        empty drive; with none main PRINTS `load error`) / 53 not found (D-BLNF) /
;        61 not a BSAVE file (D-BLMODE) -- BL_STAT's code, which main decodes;
;        CURPTR = ENDPTR, EXECPTR = the header's + the offset
hk_dpbload:
                ei                          ; D-LOADDI: the hook arrives DI (CALSLT); the
                                            ; tenant ran this load with interrupts ON, and
                                            ; the driver keeps the caller's state per sector
                call    dc_ok               ; D-DISKERR: no DSKIO failure pending yet
                call    fat_mount
                jr      c,hbl_err           ; no volume / I-O: 1 (70 pending if empty)
                call    fat_io_find
                ld      a,53                ; mounted, and the 8.3 name is not there
                jr      c,hbl_answer
                call    f0_fill             ; FCB #0, as the CF-3300 (S6b)
                call    fat_io_getbyte      ; header byte 0: the BSAVE disk marker
                jr      c,hbl_err           ; an empty file: the safe default, as before
                cp      BSAVE_DISK_ID
                ld      a,61                ; the file EXISTS and is not a BSAVE binary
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
                ld      de,(BL_OFS)         ; D-BLOADOFS: + the `,offset` to start, end
                ld      hl,CURPTR           ; AND exec, wrapping at 16 bits, as the
                ld      b,3                 ; CF-3300 does (the tenant's bl_apply_ofs)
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
                ; 🔴 PAGE 1 IS THIS ROM NOW. The tenant stored with the sub-ROM in
                ; page 1 (and main's ROM before it), so a byte aimed at $4000-$7FFF
                ; went nowhere. Here it would reach disk.rom's slot -- its FDC
                ; window included -- so it is dropped, exactly as a ROM dropped it.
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
hbl_answer:                                 ;    else a PRINTED `load error`
                jp      hdl_answer          ; DISKOP_STATUS := A, FOPEN_SEL disarmed, CF = 1

; --- MSX-DOS-1 kernel CONOUT-worker entry: $53A7 (M22b; tier2-m22b-conout53a7-spec.md) --
; The relocated kernel CALLs this page-1 disk-ROM entry for EVERY BDOS CONOUT
; ($02) character (ret=$D88A, B=$A7 fingerprint, C=$02, char in E — the same
; dispatcher class as the M22a eleven). It was un-wired $00 pad; pre-M22a the
; CALL NOP-slid 173 bytes into the $5454 CONOUT veneer below, which happens to
; implement the exact right observable contract (emit E via CHPUT, A:=E) — the
; accident every M8-M21 console-parity probe rode. M22a's new $543C CONST
; veneer (below) now sits earlier in that same slide and intercepts it instead,
; silently dropping every func-2 char (date/A>/echo/DIR listing). This veneer
; restores the pre-M22a behavior explicitly instead of by accident; net-zero,
; 3 bytes carved from the existing pad before $543C. CLEAN-ROOM: $53A7 is a
; de-facto page-1 kernel-ABI address (class of $4010/$5454), pinned by
; call-target + register observation only (400/400 region-entry samples);
; body = conout_body, the proven $5454 implementation (M8/M10).
; --- hk_lrset: LSET/RSET's body, RUNNING IN THE DISK ROM --------------------
; docs/spec-basic-nodisk.md §9 for the hook; disk/docs/spec-diskcode-eviction.md
; §7.3-§7.5 for the first slice. D-LRSETMOVE, Joost 2026-09-17: *"cut it anyway,
; it is the correct place for it"*. HISTORY, condensed from the header that
; stood with the old handler: at D-LRSETMOVE only the field-entry walk (~25 B of
; a 122 B body) moved here and the PARSE stayed in main behind three bundled
; call-backs; D-FLDDESC (2026-10-17) removed the walk, leaving only the decision
; to run; D-DISKREST slice 1 (below) moved the parse.
; hk_lrset -- LSET / RSET v$ = s$, PARSED HERE (D-DISKREST slice 1, 2026-10-20).
; 📌 SITED IN FRONT OF THE PINNED $53A7 ENTRY: the largest hole in this ROM; the
; region it used to sit in (up to $75A5) had no room for the parse.
; Until then this handler only called three main-side BUNDLES (lrset_tgt,
; lrset_rhs, lrset_finish), so all of LSET ran in main page 1 -- ~49 B of it --
; while Joost had ruled on 2026-09-17 that disk.rom is "the correct place for
; it". The parse now runs here and calls back one HELPER at a time, as a disk
; ROM reaches BASIC through CALBAS; main keeps the gate (a diskless machine's
; ERR 5 comes before any of this) and lrset_finish, whose store dispatches a
; sub-ROM tenant -- a disk -> sub nesting this tree has never made.
; 💰 The price is crossings: 8 where there were 3 (~0.17 ms each, D-XSLOTPRICE).
; A / HL / DE / BC and CF cross both ways (D-XSLOTABI); Z does NOT, so every test
; here re-derives its flag from A or CF after the call-back. Each helper may
; RAISE, which is safe from a call-back (main page 1 is mapped; the unwind resets
; SP and discards this frame) -- the precedent is hk_dget's record call-backs.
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
                jr      hklr_raise          ; D-DISKREREAD (2026-11-26): one jp calbak; 1 B
hklr_syn:
                ld      ix,stmt_error
hklr_raise:
                jp      calbak              ; raises; never returns

; --- hk_dski / hk_dsko: DSKI$ / DSKO$ on MS-BASIC's hooks (H.DSKI / H.DSKO), one handler set for both BASICs ---
; CLEAN-ROOM: the hook cells, CHRGTR / FRMEVL / NEWSTT / ERROR and DSKBUF_PTR are the MSX2 TH's published interface;
; the references are black-box oracles (registers, RAM >= $8000 and screens only).
; 🏗️ D-FOREIGNBASIC slice B (2026-12-04). Measured on the VG-8020 (scratchpad/AE_sliceB_hooks.out, _hooks2.out):
; H.DSKO is a STATEMENT hook -- HL / A are CHRGTR's state past DSKO$ (HL = $46E6 after a number constant: only
; BASIC's own CHRGTR / FRMEVL go on from there, so the arguments are read through FRMEVL, never by hand) -- and it
; leaves by NEWSTT (fb_stmt_end). H.DSKI fires AT the DSKI$ token, before BASIC reads anything (HL = the token,
; whatever the arguments): the handler reads `(d,s)` itself and leaves as a function with HL past `)`, the value ""
; (DAC+2 -> a length-0 descriptor in DAC itself, VALTYP 3). zerobas's main calls both the same way
; (basic/str-engine.asm ex_dsko, basic/strvar.asm str_dski). The sector moves between (DSKBUF_PTR) and the disk with
; this ROM's own DSKIO; a failure raises the mapped code (DISKOP_ERR). Errors as measured on the VG-8020 + NMS 1200,
; the CF-3300 and zerobas (scratchpad/AE_step2_basic.out): `DSKI$(0)` / `DSKO$ 0,700,1` Syntax error, `DSKO$` Missing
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
                jp      hk_fn_exit
hk_dsko:
                call    hkd_ds              ; DE = the sector, HL at the statement's end (NEWSTT checks it)
                push    hl
                ld      hl, (DSKBUF_PTR)    ; HL = the buffer, DE = the sector
                call    img_inval           ; D-COPYSLOW step 3 S2: DSKO$ may write the FAT (A, F only)
                call    fatprim_write_sector
                call    hkd_chk
                pop     hl
                jp      fb_stmt_end

; hk_field -- FIELD #f, w AS v$ [, ...]. 🔁 D-DISKREST slice 4 (2026-10-20): THE
; PROLOGUE IS HERE -- it was main's call-back 1, field_prologue. `#` and the comma
; are read locally (hkp_sp is main's skip_spaces); the channel expression,
; fch_check (5 / 59 / 52) and fch_mode_class (59 if not open; CF = disk) are
; call-backs; the record's address comes from this ROM's own RANDOM row (dout_row
; + rnd_rec: block+9, where FIELD has pointed descriptors since D-FLDDESC) where
; main asked the sub ROM (fch_ctx_addr). Then the item loop, as before.
; 📌 SITED IN FRONT OF THE PINNED $53A7 ENTRY: its old region had no room.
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
                call    dout_ix             ; HL = IX = the channel's row (2026-12-03, 3 B)
                call    rnd_rec             ; HL = its record, block+9
                ld      (FLD_CUROFF),hl     ; where the first field starts
                pop     bc
                add     hl,bc
                ld      (FLD_END),hl        ; field_item's ERR 50 bound
                pop     hl
                call    hkp_sp
                cp      ','                 ; FIELD #f , w AS v$
                jp      nz,hklr_syn         ; ERR 2, as req_comma raised it --
                                            ; D-DISKREREAD (2026-11-26): its copy
                                            ; hkf_syn went; 6 B
                inc     hl
hkf_next:                                   ; D-DISKREREAD (2026-11-26): the item loop
                ld      (FN_RESUME),hl      ; re-enters HERE -- one store, not two; 3 B
hkf_item:
                ; 🔁 D-DISKREST slice 5 (2026-10-20): field_item only PARSES now
                ; (`w AS v$`: DE = w, BC = the variable's key, TGT_ADDR, HL past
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
                ld      a,50                ; FIELD overflow -- BEFORE the store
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
                jp      hdg_raise           ; raises; never returns (the same two instructions; 2026-12-03, 4 B)

; dsm_p1_pre / dsm_p1_post -- D-P1SRCH (2026-10-22): SFIRST / SNEXT's 33-byte entry
; reaches a DTA in page 1. The fill (disk/kernel-dirsearch.asm dsm_found) stores byte by byte
; and with an overlapping LDIR into (DOS_DTAPTR) -- into this ROM when the DTA is in
; page 1: the CF-3300 had the entry at $4200, zerobas $FF (scratchpad/
; p1dta_run4.out). So the fill goes to a scratch and one P1_BLIT carries it. The
; scratch is the HALF OF SECTOR_BUF the matched entry is not in -- the directory
; sector is not needed after the match (SNEXT reads it again), so no new RAM. The
; real DTA waits in P1_DEST (dskio's bounce word; no dskio runs during the fill).
; Sited in front of $53A7: the driver fill at $4465 was full (an EMPTY disk.rom).
;   pre:  in HL = the matched entry (kept)     post: clobbers A, BC, DE, HL
dsm_p1_pre:
                ld      de, (DOS_DTAPTR)
                ld      (P1_DEST), de       ; the real DTA
                ld      de, FAT_MBUF + 256  ; D-WPFILE (a) S1: the directory buffer's other half
                or      a
                sbc     hl, de              ; CF: the entry is in the first half
                add     hl, de              ; HL back (the carry is the sbc's; 2026-12-03, 5 B)
                jr      c, dpp_set
                dec     d                   ; FAT_MBUF (+256 - 256)
setdta_cache_body:                          ; $F23D := DE (runtime DTA pointer; the $5058 pin's body -- 💰 FB-ROOM (2026-12-03))
dpp_set:
                ld      (DOS_DTAPTR), de    ; the fill goes to the scratch
                ret
dsm_p1_post:
                ld      hl, (DOS_DTAPTR)    ; the scratch
                ld      de, (P1_DEST)       ; the real DTA
                ld      (DOS_DTAPTR), de
                call    dsm_rc              ; D-SRCHFCB: +15 = the record count
                ld      a, d
                and     $C0
                cp      $40
                ld      bc, 33
                jp      nz, P1_BLIT         ; not page 1: the FCB form, 33 bytes
                ; 🔴 D-SRCHFCB: into PAGE 1 the CF-3300 writes the RAW directory entry
                ; at DTA+1 -- +0 untouched, the attribute at +12, +13..+22 zero, no
                ; record count (scratchpad/srchfcb_ref.out). From the FCB form: the
                ; attribute down one byte, +13 and +15 cleared, 32 bytes from +1.
                push    hl
                ld      c, 13               ; (B = 0 from the `ld bc, 33` above; 2026-12-03, 4 B)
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



; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
; --- MSX-DOS-1 kernel console entries: $543C/$5445/$544E (M22a) ---------------
; While processing BDOS CONST ($0B) / CONIN ($01) / INNOE ($08) the relocated
; kernel CALLs these page-1 disk-ROM entries. All three were un-wired $00 pad,
; NOP-sliding into the $5454 CONOUT veneer below — each would have emitted a
; garbage char via CONOUT (E's leftover value) instead of polling/reading the
; keyboard, without ever consuming a queued key (tier2-m22-cpmver-spec.md §4.5).
; Bodies (const_body/conin_body/innoe_body, free tail) use the same CHSNS/CHGET
; inter-slot primitives conin_line_body/conout_body already use.
; CLEAN-ROOM: published CONST/CONIN/INNOE contracts (map.grauw.nl) + our own
; pg0_mainrom_in/out inter-slot path; no stock routine internals decoded.
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
bb_gtime:
                ld      hl, 0               ; no clock: 00:00:00.00 (2026-12-03: gtime_body's zeros, 2 B)
                jp      gtime_body
; (moved here from kernel.asm by the D-DSKFMT defrag)
; 📍 D-LOADRUN (2026-11-06): MOVED HERE from the $782B..$7F7C region, which LOAD's
; hdl_run outgrew by 48 B; entered only by call / jp, so it can live in any hole.
; --- innoe_body / dirin_body - the $544E INNOE / $5462 DIRIN canonical entries
; (M22a) -- blocking read, NO echo (the published BDOS $08/$07 contract, as
; distinct from $01 CONIN's echo). Pinned identical at this probe's granularity
; (tier2-m22-cpmver-spec.md §6.3): dirin_body tail-jumps into innoe_body.
; B/C/D/E preserved; A := char.
; CLEAN-ROOM: published INNOE/DIRIN contracts (map.grauw.nl) + CHGET; no oracle bytes.
innoe_body:
                push    bc
                push    de
                push    hl
                di
                call    br_mainin_tmpl
                jp      dirio_chget         ; 💰 carve 15: CHGET + the shared exit (runtime.asm)
; rr_at_size -- Z = an FCB row's random record (+33..35) has reached its size (+16..18): 24 bits, a floppy
; file never reaches +19. din_fill's "the end" and din_fetch's last-record test (D-COPYSLOW step 1a slice 4).
; IX = the row. Clobbers A.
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
; wrz_ent -- the $47D1 WRZER entry. 🔨 D-WRZERHL (2026-12-03): WRZER writes 128-byte records whatever the FCB's record size,
; and keeps +15 (+14 ends 0) -- the references' (docs/bdos/BLOCKS.md R-BK-ROUND2 / ROUND4; separated on the CF-3300:
; scratchpad/AE_wzhl_v1.out, v2.out). wrzer_body's zero fill writes through wrblk_body, whose record size is +14 / +15:
; 384 B records for $0180. +15 := 0 for the call (wrrnd_body clears +14; size 0 is 128), restored after; A, F, HL kept.
wrz_ent:
                call    fcb_ix
                ld      a, (ix+15)
                push    af
                ld      (ix+15), 0
                call    wrzer_body
                pop     bc
                ld      (ix+15), b
                ret
; 📍 FB-ROOM (2026-12-03): moved here from disk/kernel.asm (the $75A5 pad's region), for the room in front of $75A5.
; wh_pre -- D-BLKIOPERCALL (2026-12-03): WRBLK's whole-sector chunk, before its copy: a held sector that IS the
; target is dropped (the write covers it -- BDOSXW: WRSEQ's record 0 held in sector 0, then a WRBLK of sector 0
; whole; the CF-3300 writes it once), any other held sector is written first (nothing read the buffer in, so it
; would be overwritten). Keeps HL, BC. Cy = 0 for the sbc: rrnd_sector's clus_sec ends in an `add` that does not
; carry for a data sector, and `ld` keeps it. A failed flush is dropped, as dbuf_chk's.
wh_pre:
                push    hl
                push    bc
                call    rrnd_sector         ; DE = the target
                ld      hl, (DBUF_DIRTY)
                sbc     hl, de
                call    z, dbuf_drop        ; the target itself: dropped (then dbuf_flush finds nothing)
                call    dbuf_flush          ; another one: written (keeps BC, DE, HL)
                pop     bc
                pop     hl
                ret
                ds      $53A7 - $, $00  ; pad up to the pinned $53A7 CONOUT-worker entry (M22b)
k_53A7:
                jp      conout_body     ; $53A7: BDOS $02 CONOUT canonical entry (M22b slice 1)
; --- D-BDOSBASIC slice 3a: console / info functions at $F37D (oracle; MSX2 TH BDOS) ---
; Both references answer these from a BASIC program; zerobas returned $FF
; (scratchpad/bdosset_run.out). Most bodies already serve the same functions under
; MSX-DOS (the k_ entries); the DOS kernel finishes their registers there, so where
; the measured BASIC-side answer needs more, a small bb_ body here gives it: CONOUT
; leaves the character in A, VERSION HL = $0022, GTIME zeroes HL too, and DSKRST is
; NOT the DOS-side one (that marks MSX-DOS as booted, D-BOOTDATE).
bdos_tab:
                ; 💰 D-DSKFMT carve 19 (2026-11-10): the rows bdos_entry (disk/driver.asm)
                ; and bdos_more tested by `cp` / `jp`, the block and sequential reads first
                ; (BLOAD and the boot loaders call them most).
                db      $00                 ; D-F37DTERM (2026-11-26): TERMINATE
                dw      bb_term
                db      BDOS_F_RDBLK
                dw      k47b2_body          ; RR-positioned, as the CF-3300 (D-BDOSFCB)
                db      BDOS_F_SEQRD
                dw      wrseq_rd            ; CR / EX in the caller's FCB (D-BDOSFCB)
                db      BDOS_F_SEQWR
                dw      wrseq_body          ; CR / the size in the FCB (D-BDOSFCB)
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
                db      $01                 ; D-F37DCONIN (2026-11-22): the console input
                dw      conin_body          ; functions answered $FF from $F37D; both
                db      $07                 ; references take the key (CONIN.md R-BC-RAW,
                dw      innoe_body          ; R-BC-ECHO, R-BC-BUFIN) -- MSX-DOS's bodies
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
                db      $13                 ; D-BDOSFCB C: the kernel's, every match
                dw      fdel_body
                db      $17
                dw      fren_wild
                db      $21                 ; D-BDOSFCB (2026-11-10): the kernel's random
                dw      rdrnd_body          ; and block bodies, on the FCB the $F37D
                db      $22                 ; FOPEN / FMAKE fill (they answered $FF)
                dw      wrrnd_body
                db      $23
                dw      fsize_body
                db      $24
                dw      bb_setrnd           ; A = L = $12 from $F37D (D-BDOSFCB residual 2)
                db      $26
                dw      wrblk_body
                db      $28
                dw      wrz_ent             ; ($28 WRZER: the record-size wrapper, D-WRZERHL)
                db      $18
                dw      login_body
                db      $19
                dw      curdrv_body
                db      $1B
                dw      getalloc_body
                db      $2A
                dw      gdate_body
                db      $2B                 ; D-F37DSETDATE (2026-11-22): both references
                dw      sdate_body          ; take a valid date / time from $F37D (A 0);
                db      $2C
                dw      bb_gtime
                db      $2D                 ; this answered $FF to both (SYSTEM.md R-BS-DATE)
                dw      stime_body
                db      $2E
                dw      verify_body
                db      $2F                 ; D-BDOSABS (2026-10-22): RDABS / WRABS for a
                dw      rdabs_body          ; boot loader -- f1sp3d-1's reads 8 sectors
                db      $30                 ; into the DTA before MSX-DOS exists; the
                dw      wrabs_body          ; CF-3300 does, this answered $FF
                                            ; (scratchpad/f1sp3d_slotcalls.out)
bdos_more2:                                 ; A = C = the function
; D-DISKREREAD (2026-11-26): the scan COUNTS the rows (djnz) instead of stopping on a
; `db 0` terminator; 3 B. The handler sees what it did: B = the function, the flags of
; an equal compare (`cp (hl)` and `cp b` with the same value set the same flags).
; The table ends where this code starts (no `bdos_tab_end` label: only an equ read it,
; and check_dead_code saw an empty span no instruction reaches).
BDOS_TAB_ROWS   equ     (bdos_more2 - bdos_tab) / 3
    IF (bdos_more2 - bdos_tab) - BDOS_TAB_ROWS * 3
                db      BDOS_TAB_ROW_IS_NOT_3_BYTES
    ENDIF
    IF BDOS_TAB_ROWS > 255
                db      BDOS_TAB_HAS_MORE_ROWS_THAN_DJNZ_COUNTS
    ENDIF
                push    hl                  ; 🔴 D-BDOSABS: the CALLER'S HL rides through
                ld      hl, bdos_tab        ; to the handler -- RDABS / WRABS take the
                ld      b, BDOS_TAB_ROWS
bm_loop:
                cp      (hl)
                inc     hl
                jr      z, bm_hit
                inc     hl
                inc     hl
                djnz    bm_loop             ; past the last row: B = 0, as before
bm_none:
                pop     hl                  ; the caller's HL back
                xor     a                   ; 🔴 D-F37DHIGH (2026-11-26, D-DISKCONTRACT gap 6): a function with no
                ret                         ; row answers A = 0 (Z / P set, F $44) on the CF-3300 -- $31, $40,
                                            ; $5F, $6F (DOS 2's _DOSVER), $7F, $FF all measured; this was $FF
                                            ; (bdosf37d-acceptance's high rows, scratchpad/AE_f37d_high.out)
bm_hit:
                ld      b, a                ; B = the function, as `ld b,(hl)` left it
                ld      a, (hl)
                inc     hl
                ld      h, (hl)
                ld      l, a
                ex      (sp), hl            ; sector count in H; `jp (hl)` handed them
                ret                         ; the handler's address (77 sectors for
                                            ; f1sp3d-1's 8: scratchpad/f1sp3d_rdabs.out)
; (bb_dirio, bb_conout and bb_dskrst moved to the pads in front of $47BE, $4E4B and
; $461D by D-F37DCONIN: bdos_tab's $01 / $07 / $08 / $0A rows needed these bytes)
; (moved here from init.asm by the D-DSKFMT defrag)
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
; (rh_init moved to the hole in front of $75A5 by D-F37DSETDATE: bdos_tab's $2B / $2D rows)
cinl_bs:        db      8, " ", 8, 0        ; D-BUFINECHO: BackSpace's un-echo (conin_line_body,
                                            ; disk/runtime.asm; moved here by D-F37DCONIN)
                ds      $543C - $, $00  ; pad up to the pinned $543C CONST entry (M22a)
k_543C:
                jp      const_body      ; $543C: BDOS $0B CONST canonical entry (M22a)
; D-DSKFMT: the fill after the ninth sector, to the index and past it (768 x $4E).
fmt_tail:
                db      0, $4E, 0, $4E, 0, $4E
                ds      $5445 - $, $00  ; pad up to the pinned $5445 CONIN entry (M22a)
k_5445:
                jp      conin_body      ; $5445: BDOS $01 CONIN canonical entry (M22a)
; fat_total_clusters -- DE = total clusters, Cy = 0 (fat_mount's, D-WCACHE W1; MOVED here by D-DISKCARVE6 step 4 (2026-11-17)).
fat_total_clusters:
                ; D-WCACHE W1: fat_mount computed it; no boot-sector read, so no
                ; failure either (Cy = 0, which every caller's `ret c` expects).
                ld      de, (FAT_TOTCLUS)
                or      a
                ret
                ds      $544E - $, $00  ; pad up to the pinned $544E INNOE entry (M22a)
k_544E:
                jp      innoe_body      ; $544E: BDOS $08 INNOE canonical entry (M22a)

; --- MSX-DOS-1 kernel CONOUT entry: $5454 ($4000 + $1454; a3 §8.38) ---------
; The relocated kernel CALLs $5454 to emit its sign-on banner one character at a
; time (the boot's first divergence point, disk_probe_dosboot_pctrace.py). It is
; the disk ROM's CONOUT: output the char in A via the BIOS CHPUT path, preserving
; BC/DE/HL/IX/IY. Black-box call-chain on the stock: $5454 -> $408F -> $001C
; (CALSLT) -> resident kernel -> $F398 -> $00A2 (CHPUT); first call A=$0D (the
; banner's leading CR). $5454 is reached by a fixed immediate call in MSXDOS.SYS
; (the call TARGET is $5454 in the pristine just-loaded image, unchanged at call
; time -- observed via the call landing at $5454, not a relocated vector).
; CLEAN-ROOM: $5454 is a cross-vendor de-facto-standard entry,
; byte-identical across seven vendors' disk ROMs in the shared ASCII-kernel block
; ($4768-$576F) -- the same ABI class as $4010 DSKIO / $4016 GETDPB, never a byte
; copy (oracle-artifacts.md "Cross-vendor disk-ROM set"; spec-diskrom-kernel.md
; §1.3). Our code ends far below $5454, so the entry is positioned with a `ds`
; fill (like $4030/$50A9), consuming otherwise-$00 page padding -- nothing shifts.
; M8/§8.67: the first-cut no-op was PROVEN to be the COMPLETE COMMAND.COM-load
; blocker (aligned pctrace from $0100 diverges at exactly $5454; ours spins in the
; banner loop forever, 56 distinct PCs, while stock proceeds, 482). So CONOUT now
; does the real thing: emit A via the main-ROM CHPUT ($00A2) through a genuine
; inter-slot call. The body lives in the free tail (conout_body); $5454 just diverts
; to it (the 2 extra bytes shift the $5456 bodies gap, absorbed by `ds $5FE5 - $`).
                ds      $5454 - $, $00  ; pad up to the kernel's $5454 CONOUT target
conout:
                jp      conout_body     ; -> free-tail inter-slot CHPUT call (M8)

; --- MSX-DOS-1 kernel DIRIN entry: $5462 (M22a; tier2-m22-cpmver-spec.md) ------
; While processing BDOS DIRIN ($07) the relocated kernel CALLs this page-1
; disk-ROM entry. Was inside fat_find_body's span (relocated to the free tail
; below, §4.6) — fat_find_body never had a canonical-address requirement of its
; own (only reached by label from fat.asm's `fat_find` veneer), so moving it
; frees this slot outright. Body = dirin_body (free tail).
; (moved here from kernel.asm by the D-DSKFMT defrag, 2026-11-09)
; rrnd_sector — recover the absolute logical sector number rrnd_position's
; seek loop last landed on (see the placement note above for why this is
; safe: FAT_CLUSSEC - 1, FAT_CURCLUS as-is).
;   out: DE = absolute logical sector number; trashes AF, BC, HL
rrnd_sector:
                ld      a, (FAT_CLUSSEC)
                dec     a                   ; the seek loop's sector: FAT_CLUSSEC - 1
                ld      hl, (FAT_CURCLUS)
                jp      clus_sec            ; DE = the absolute sector -- clus_sec's
                ds      $5462 - $, $00  ; pad up to the pinned $5462 DIRIN entry (M22a)
k_5462:
                jp      innoe_body      ; $5462: BDOS $07 DIRIN canonical entry (M22a; was via
                                        ; the dirin_body veneer -- D-DISKCARVE)
k_5465:
                jp      lstout_body     ; $5465: BDOS $05 LSTOUT canonical entry
                                        ; (lands naturally at $5465 = k_5462 + 3 bytes;
                                        ;  was squatted by callf_body_body, M27 §4)

; --- lstout_body - the real $5465 LSTOUT (BDOS $05); characterised 2026-07-04 -----
; Output the char (in E) to the list device via the main-ROM LPTOUT ($00A5),
; preserving BC/DE/HL. Entry E=char is the $5465 LSTOUT contract (= the $5454 CONOUT
; contract; black-box confirmed: kernel func-5 worker entry has E=char, A=$00,
; ret=$D88A -- disk/docs/tier2-lstout-characterisation.md §3.3). Pages the main BIOS
; ROM into page 0 (pg0_mainrom_in), calls LPTOUT, restores (pg0_mainrom_out); DI spans
; the half-mapped window; EI on exit -- the same structure conout_body uses for CHPUT.
;   in:  E = char ; out: BC/DE/HL preserved (IX/IY untouched)
; BIOS-DELEGATING by design (two-interface rule, [[cbios-target-cf3300-oracle]]):
; LSTOUT does NOT poke the printer ports ($90/$91) itself -- it calls the main BIOS's
; LPTOUT and inherits whatever the host BIOS does. On real CF-3300 hardware this drives
; the printer (and, faithfully, blocks if none is attached -- matching stock, which
; tight-polls status port $90). On C-BIOS it inherits C-BIOS's own $00A5, TODAY A STUB
; -> LSTOUT safely no-ops (no port poll, no hang). *** C-BIOS LPTOUT is a LATER FIX ***
; (tier2-lstout-characterisation.md §4): once C-BIOS grows a real $00A5, LSTOUT here
; starts working with no change to this ROM. NB: the DI window means a real-hardware
; no-printer poll would block with interrupts off (no Ctrl-STOP escape) -- an authentic-
; hang edge case, not reachable on our targets (C-BIOS no-op / real-hw-with-printer).
; CLEAN-ROOM: E=char is the BDOS LSTOUT ($05) ABI; $00A5 LPTOUT is the published BIOS
; entry (same documented class as CHPUT $00A2 already called by conout_body); no oracle
; bytes decoded. Lives in the $5456-$5FE4 gap section (net-zero: absorbed by the
; `ds $5FE5 - $` pad below, so nothing downstream shifts / the FDC-window guard holds).
; (moved here from kernel.asm by the D-DSKFMT defrag)
; 📍 D-FOREIGNBASIC step 1a (2026-12-04): moved here from disk/driver.asm (the $461D..$46BA region), for the room in front of $75A5.
; bdos_close -- FCLOSE's body (its comment stays at disk/driver.asm's old site).
bdos_close:
                call    fcb_drv             ; D-DOSDRVBX (2026-12-02): the FCB's drive
                jp      close_read
                ds      $546E - $, $00
; 🔴 D-AUXIN (2026-11-08): $546E IS BDOS $03 AUXIN's CANONICAL ENTRY. MSX-DOS's kernel
; CALLs it (disk_probe_diff.py callwatch --in-func 0x03, our ROM's PCs:
; scratchpad/auxin_callwatch.out) -- and it landed 6 bytes into cr_copy1 (D-AUXOUT had
; moved it into this span), which ran cr_copy2 and fat_dir_update: AUXIN went to the
; directory-entry writer. (Before that it landed in lstout_body.) No AUX device on
; either target; the CF-3300 answers A = $1A, CP/M's end of file
; (probes/disk/auxinx.asm, scratchpad/auxinx_both1.out).
k_546E:
auxin_body:
                ld      a, $1A
                ret
                ds      $5474 - $, $00
; 🔴 D-AUXOUT (2026-11-08): $5474 IS BDOS $04 AUXOUT's CANONICAL ENTRY. MSX-DOS's
; kernel CALLs it (disk_probe_diff.py callwatch --in-func 0x04, our ROM's PCs:
; scratchpad/auxout_callwatch.out), and it fell 12 bytes into lstout_body -- which
; then ran into our page-3 bridge and the program never came back (the D-WRZER
; class). No AUX device exists on either target; the CF-3300 answered E = 'A' with
; A = $41 (scratchpad/bdosx9_stock.out record 10): the char comes back in A.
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

